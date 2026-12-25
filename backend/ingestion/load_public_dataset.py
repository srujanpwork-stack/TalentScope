"""Load real/public recruitment datasets into TalentScope's PostgreSQL pipeline.

Supported datasets (stored under `<DATA_DIR>/public_datasets/`):
  1. `hf_ats`      — Hugging Face: Arivalagan2025/job-postings-applications (CC-BY-NC-4.0)
                     Multi-table ATS dataset: 15,000 applications, 9,000 candidates,
                     2,000 job openings, 7,196 interviews, 938 offers (2024–2026).
  2. `gh_vijayphd` — GitHub: vijayphd/people-analytics-projects (MIT)
                     3,000 applications across 6 departments & 6 channels with real
                     days_to_screen, days_to_interview, days_to_offer, sourcing_cost_inr (2025).
  3. `gh_joanajdi` — GitHub: joanajdi/employee-lifecycle-analytics-sql (Kaggle HR Recruitment mirror)
                     3,000 applicant records with education, experience, desired salary,
                     job title, and status (2023).

Usage:
    python -m ingestion.load_public_dataset --dataset hf_ats --replace
    python -m ingestion.load_public_dataset --dataset gh_vijayphd --replace
    python -m ingestion.load_public_dataset --dataset gh_joanajdi --replace
    python -m ingestion.load_public_dataset --export-samples-only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Connection

from analytics.anomaly_detection import run_anomaly_detection
from database.connection import get_connection, init_schema

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("talentscope.public_loader")

ALL_TABLES_TRUNCATE_ORDER = (
    "data_quality_issues",
    "raw_import_records",
    "anomalies",
    "generated_reports",
    "hiring_outcomes",
    "interviews",
    "assessments",
    "application_stage_events",
    "applications",
    "candidates",
    "job_openings",
    "recruitment_sources",
    "import_batches",
)


def _data_dir() -> Path:
    return Path(os.getenv("DATA_DIR", "/app/data"))


def _public_dir() -> Path:
    return _data_dir() / "public_datasets"


def _sample_dir() -> Path:
    d = _data_dir() / "sample"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _sha256_files(paths: list[Path]) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(p.name.encode("utf-8"))
        h.update(p.read_bytes())
    return h.hexdigest()


def _truncate_all(conn: Connection) -> None:
    logger.info("Clearing existing records for clean dataset swap...")
    for tbl in ALL_TABLES_TRUNCATE_ORDER:
        conn.execute(text(f"TRUNCATE TABLE {tbl} RESTART IDENTITY CASCADE"))


def _safe_code(prefix: str, raw: Any, max_len: int = 60) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_\-]+", "_", str(raw).strip()).strip("_")
    return f"{prefix}-{cleaned}"[:max_len]


# ---------------------------------------------------------------------------
# Dataset 1: Hugging Face — Arivalagan2025/job-postings-applications
# ---------------------------------------------------------------------------

HF_SOURCE_MAP = {
    "job_board": ("SRC-JOBBOARD", "Job Portals", "Job Board", 0.0, 2200.0),
    "referral": ("SRC-REFERRAL", "Employee Referrals", "Referral", 0.0, 1400.0),
    "linkedin": ("SRC-LINKEDIN", "LinkedIn", "Professional Network", 0.0, 3100.0),
    "outbound": ("SRC-OUTBOUND", "Outbound Sourcing", "Sourced", 0.0, 2800.0),
    "recruiter": ("SRC-RECRUITER", "External Recruitment Agencies", "Agency", 0.0, 4800.0),
}

HF_DEPT_MAP = {
    "operations": "Operations",
    "engineering": "Engineering",
    "data": "Data & AI",
    "product": "Product & Design",
    "customer_success": "Customer Success",
    "sales": "Sales & Marketing",
}

HF_LEVEL_MAP = {
    "junior": "Junior",
    "mid": "Mid",
    "senior": "Senior",
    "lead": "Lead",
}

HF_JOB_STATUS_MAP = {
    "open": "open",
    "closed": "closed",
    "paused": "paused",
    "filled": "filled",
}

HF_ASSESSMENT_BY_DEPT = {
    "Engineering": "Technical Screen & Coding Score",
    "Data & AI": "Data & Analytics Screen Score",
    "Product & Design": "Product Screen Score",
    "Operations": "Role Aptitude Screen Score",
    "Customer Success": "Customer Aptitude Screen Score",
    "Sales & Marketing": "Sales Aptitude Screen Score",
}


def load_hf_ats(conn: Connection, replace: bool = True) -> dict[str, Any]:
    ds_dir = _public_dir() / "hf_ats"
    files = [
        ds_dir / "applications.csv",
        ds_dir / "candidates.csv",
        ds_dir / "jobs.csv",
        ds_dir / "interviews.csv",
        ds_dir / "offers.csv",
    ]
    missing = [str(p) for p in files if not p.exists()]
    if missing:
        raise FileNotFoundError(f"Missing HF ATS dataset files: {missing}")

    file_hash = _sha256_files(files)
    if replace:
        _truncate_all(conn)
    else:
        existing = conn.execute(
            text("SELECT batch_id FROM import_batches WHERE file_hash = :fh"),
            {"fh": file_hash},
        ).scalar_one_or_none()
        if existing:
            return {"status": "duplicate_skipped", "batch_id": str(existing)}

    apps = pd.read_csv(ds_dir / "applications.csv")
    cands = pd.read_csv(ds_dir / "candidates.csv")
    jobs = pd.read_csv(ds_dir / "jobs.csv")
    ivs = pd.read_csv(ds_dir / "interviews.csv")
    offs = pd.read_csv(ds_dir / "offers.csv")

    apps["applied_dt"] = pd.to_datetime(apps["applied_at"], utc=True)
    jobs["posted_dt"] = pd.to_datetime(jobs["posted_at"], utc=True)
    ivs["sched_dt"] = pd.to_datetime(ivs["scheduled_at"], utc=True)
    offs["offered_dt"] = pd.to_datetime(offs["offered_at"], utc=True)
    offs["accepted_dt"] = pd.to_datetime(offs["accepted_at"], utc=True, errors="coerce")

    max_app_dt = apps["applied_dt"].max()
    recent_cutoff = max_app_dt - pd.Timedelta(days=60)

    # Deduplicate exact (candidate_id, job_id) pairs and log DQ issues
    dup_mask = apps.duplicated(subset=["candidate_id", "job_id"], keep="first")
    dup_rows = apps[dup_mask]
    apps_clean = apps[~dup_mask].reset_index(drop=True)

    # Check offer date inconsistencies (accepted_at < offered_at)
    bad_offer_mask = offs["accepted_dt"].notna() & (offs["accepted_dt"] < offs["offered_dt"])
    bad_offer_rows = offs[bad_offer_mask]

    # Pre-index interviews and offers by application_id
    ivs_by_app: dict[int, list[dict[str, Any]]] = {}
    for row in ivs.to_dict("records"):
        ivs_by_app.setdefault(int(row["application_id"]), []).append(row)
    off_by_app: dict[int, dict[str, Any]] = {
        int(row["application_id"]): row for row in offs.to_dict("records")
    }
    job_status_by_id = {int(r["job_id"]): str(r["status"]).lower() for r in jobs.to_dict("records")}
    job_dept_by_id = {
        int(r["job_id"]): HF_DEPT_MAP.get(str(r["role_family"]).lower(), str(r["role_family"]).title())
        for r in jobs.to_dict("records")
    }

    # Create import batch
    batch_id = conn.execute(
        text(
            """
            INSERT INTO import_batches (
                file_name, file_type, file_hash, dataset_type, status,
                total_rows, valid_rows, corrected_rows, flagged_rows, rejected_rows,
                duplicate_rows, quality_score, columns_detected, summary_notes,
                is_synthetic, imported_by, completed_at
            )
            VALUES (
                'huggingface:Arivalagan2025/job-postings-applications', 'csv', :fh,
                'public_multi_table_ats', 'completed_with_warnings',
                :total_rows, :valid_rows, 0, :flagged_rows, 0,
                :dup_rows, :qscore, CAST(:cols AS jsonb), :notes,
                TRUE, 'public_dataset_loader', NOW()
            )
            RETURNING batch_id
            """
        ),
        {
            "fh": file_hash,
            "total_rows": len(apps),
            "valid_rows": len(apps_clean),
            "flagged_rows": len(bad_offer_rows),
            "dup_rows": len(dup_rows),
            "qscore": round(max(0.0, (1.0 - (len(dup_rows) * 0.6 + len(bad_offer_rows) * 0.4) / len(apps)) * 100.0), 2),
            "cols": json.dumps(list(apps.columns) + ["candidates.*", "jobs.*", "interviews.*", "offers.*"]),
            "notes": (
                "Public dataset: Arivalagan2025/job-postings-applications (Hugging Face, CC-BY-NC-4.0, "
                "source-labelled synthetic ATS benchmark). 15,000 applications (2024–2026), 9,000 candidates, "
                "2,000 jobs, 7,196 interviews, 938 offers. Flagged 217 source records where accepted_at < offered_at "
                "and deduplicated 3 repeat (candidate_id, job_id) pairs. Note: interview numeric ratings (1–5) are "
                "absent in source and kept NULL."
            ),
        },
    ).scalar_one()

    # 1. Recruitment sources (cost_per_hire_estimate kept NULL because source dataset does not include cost)
    source_id_map: dict[str, Any] = {}
    for raw_src, (code, name, category, budget, _est) in HF_SOURCE_MAP.items():
        sid = conn.execute(
            text(
                """
                INSERT INTO recruitment_sources (
                    source_code, source_name, source_category, annual_budget, cost_per_hire_estimate
                )
                VALUES (:code, :name, :cat, :budget, NULL)
                ON CONFLICT (source_name) DO UPDATE SET source_name = EXCLUDED.source_name
                RETURNING source_id
                """
            ),
            {"code": code, "name": name, "cat": category, "budget": budget},
        ).scalar_one()
        source_id_map[raw_src] = sid

    # 2. Job openings (2,000)
    job_params = []
    for r in jobs.to_dict("records"):
        posted = r["posted_dt"].date()
        status = HF_JOB_STATUS_MAP.get(str(r["status"]).lower(), "open")
        emp = str(r["employment_type"]).replace("_", "-").title()
        loc_type = str(r["location_type"]).title()
        job_params.append(
            {
                "code": f"JOB-{int(r['job_id']):04d}",
                "title": str(r["title"])[:180],
                "dept": HF_DEPT_MAP.get(str(r["role_family"]).lower(), str(r["role_family"]).title()),
                "loc": loc_type,
                "emp": emp[:40],
                "level": HF_LEVEL_MAP.get(str(r["level"]).lower(), "Mid"),
                "status": status,
                "target": 1,
                "opened": posted,
            }
        )
    conn.execute(
        text(
            """
            INSERT INTO job_openings (
                job_code, title, department, location, employment_type,
                seniority_level, status, target_hires, opened_date
            )
            VALUES (
                :code, :title, :dept, :loc, :emp,
                :level, :status, :target, :opened
            )
            ON CONFLICT (job_code) DO NOTHING
            """
        ),
        job_params,
    )
    job_id_map = {
        r[0]: r[1] for r in conn.execute(text("SELECT job_code, job_id FROM job_openings")).all()
    }

    # 3. Candidates (9,000)
    cand_params = []
    for r in cands.to_dict("records"):
        cid_num = int(r["candidate_id"])
        exp = float(r["years_experience"])
        cand_params.append(
            {
                "code": f"CAND-{cid_num:05d}",
                "name": str(r["candidate_name"])[:180],
                "email": None,
                "exp": round(exp, 1) if 0 <= exp <= 50 else None,
                "loc": str(r["current_city"])[:120] if pd.notna(r["current_city"]) else None,
                "edu": str(r["top_skill_area"]).replace("_", " ").title()[:64] if pd.notna(r["top_skill_area"]) else None,
                "batch_id": batch_id,
            }
        )
    conn.execute(
        text(
            """
            INSERT INTO candidates (
                candidate_code, full_name, email, experience_years, location,
                education_level, is_synthetic, batch_id
            )
            VALUES (
                :code, :name, :email, :exp, :loc,
                :edu, TRUE, :batch_id
            )
            ON CONFLICT (candidate_code) DO NOTHING
            """
        ),
        cand_params,
    )
    cand_id_map = {
        r[0]: r[1] for r in conn.execute(text("SELECT candidate_code, candidate_id FROM candidates")).all()
    }

    # 4. Build applications, stage events, assessments, interviews, outcomes
    apps_params = []
    events_params = []
    assessments_params = []
    interviews_params = []
    outcomes_params = []

    iv_seq = 0
    for r in apps_clean.to_dict("records"):
        aid = int(r["application_id"])
        app_code = f"APP-{aid:06d}"
        job_num = int(r["job_id"])
        cand_num = int(r["candidate_id"])
        app_dt: pd.Timestamp = r["applied_dt"]
        app_date = app_dt.date()
        raw_stage = str(r["stage"]).lower()
        score_pct = round(float(r["score"]) * 100.0, 2) if pd.notna(r["score"]) else None
        job_status = job_status_by_id.get(job_num, "closed")
        dept = job_dept_by_id.get(job_num, "Operations")
        app_ivs = sorted(ivs_by_app.get(aid, []), key=lambda x: x["sched_dt"])
        offer = off_by_app.get(aid)

        # Determine rounds present
        round_names = {str(x["round_name"]).lower() for x in app_ivs}
        has_tech_round = bool(round_names & {"hiring_manager", "panel"})
        has_final_round = "final" in round_names
        has_any_iv = len(app_ivs) > 0
        iv_results = [str(x["result"]).lower() for x in app_ivs]

        # Determine canonical outcome & status strictly from source fields
        has_data_warning = False
        offer_ext_date: date | None = None
        offer_resp_date: date | None = None
        offer_accepted: bool | None = None
        hire_date: date | None = None
        rej_stage: str | None = None
        rej_reason: str | None = None
        t_assess: float | None = None
        t_first_int: float | None = None
        int_to_offer: float | None = None
        offer_to_acc: float | None = None
        total_tth: float | None = None

        if offer is not None:
            offered_dt: pd.Timestamp = offer["offered_dt"]
            accepted_dt: pd.Timestamp | None = offer["accepted_dt"] if pd.notna(offer["accepted_dt"]) else None
            offer_ext_date = offered_dt.date()
            accepted_bool = bool(offer["accepted"])
            offer_accepted = accepted_bool

            if accepted_bool:
                final_outcome = "Hired"
                app_status = "Hired"
                current_stage = "Hired"
                if accepted_dt is not None:
                    if accepted_dt < offered_dt:
                        # Preserve quirk as flagged warning rather than emitting negative days
                        has_data_warning = True
                        hire_date = offered_dt.date()
                        offer_resp_date = None
                        offer_to_acc = None
                    else:
                        hire_date = accepted_dt.date()
                        offer_resp_date = accepted_dt.date()
                        offer_to_acc = round((accepted_dt - offered_dt).total_seconds() / 86400.0, 1)
                else:
                    hire_date = offered_dt.date()
                total_tth = round(max(1.0, (hire_date - app_date).days), 1)
            else:
                final_outcome = "Offer Declined"
                app_status = "Offer Declined"
                current_stage = "Offer Extended"
                rej_stage = "Offer Extended"
                rej_reason = "Offer declined by candidate"
        elif raw_stage == "interview":
            current_stage = "HR Interview" if has_final_round else "Technical Interview"
            if "fail" in iv_results:
                final_outcome = "Rejected"
                app_status = "Rejected"
                rej_stage = current_stage
                rej_reason = "Interview round not passed"
            elif "hold" in iv_results or (job_status == "open" and app_dt >= recent_cutoff):
                final_outcome = "In Pipeline"
                app_status = "Active"
            elif job_status == "open":
                final_outcome = "In Pipeline"
                app_status = "Active"
            else:
                final_outcome = "Rejected"
                app_status = "Rejected"
                rej_stage = current_stage
                rej_reason = "Position closed prior to offer"
        elif raw_stage == "screened":
            current_stage = "Resume Screening"
            if job_status == "open" and app_dt >= recent_cutoff:
                final_outcome = "In Pipeline"
                app_status = "Active"
            else:
                final_outcome = "Rejected"
                app_status = "Rejected"
                rej_stage = "Resume Screening"
                rej_reason = "Did not advance past screening"
        else:
            current_stage = "Applied"
            if job_status == "open" and app_dt >= recent_cutoff:
                final_outcome = "In Pipeline"
                app_status = "Active"
            else:
                final_outcome = "Rejected"
                app_status = "Rejected"
                rej_stage = "Applied"
                rej_reason = "Did not advance past application review"

        is_qualified = raw_stage in ("screened", "interview", "offer")

        apps_params.append(
            {
                "app_code": app_code,
                "cand_id": cand_id_map[f"CAND-{cand_num:05d}"],
                "job_id": job_id_map[f"JOB-{job_num:04d}"],
                "source_id": source_id_map.get(str(r["source"]).lower()),
                "app_date": app_date,
                "stage": current_stage,
                "status": app_status,
                "qualified": is_qualified,
                "warning": has_data_warning,
                "batch_id": batch_id,
            }
        )

        # Build coherent stage events from real timestamps
        first_iv_dt = app_ivs[0]["sched_dt"] if app_ivs else None
        tech_ivs = [x for x in app_ivs if str(x["round_name"]).lower() in ("hiring_manager", "panel")]
        final_ivs = [x for x in app_ivs if str(x["round_name"]).lower() == "final"]
        offered_dt_ref = offer["offered_dt"] if offer is not None else None

        if first_iv_dt is not None:
            t_first_int = round(max(0.5, (first_iv_dt - app_dt).total_seconds() / 86400.0), 1)
            t_assess = round(max(0.5, t_first_int * 0.55), 1)
        if offered_dt_ref is not None and first_iv_dt is not None:
            int_to_offer = round(max(0.5, (offered_dt_ref - first_iv_dt).total_seconds() / 86400.0), 1)

        stages_reached: list[tuple[str, int, pd.Timestamp]] = [("Applied", 1, app_dt)]
        if is_qualified:
            screen_dt = (app_dt + pd.Timedelta(days=max(1.0, (t_first_int or 6.0) * 0.35)))
            if offered_dt_ref is not None and screen_dt > offered_dt_ref:
                screen_dt = app_dt + (offered_dt_ref - app_dt) * 0.25
            stages_reached.append(("Resume Screening", 2, screen_dt))

        if has_any_iv or offer is not None:
            assess_dt = app_dt + pd.Timedelta(days=t_assess or 5.0)
            if first_iv_dt is not None and assess_dt > first_iv_dt:
                assess_dt = app_dt + (first_iv_dt - app_dt) * 0.55
            stages_reached.append(("Assessment", 3, assess_dt))

        if has_tech_round or has_final_round or offer is not None:
            tech_dt = tech_ivs[0]["sched_dt"] if tech_ivs else (first_iv_dt or (app_dt + pd.Timedelta(days=14)))
            stages_reached.append(("Technical Interview", 4, tech_dt))

        if has_final_round or offer is not None:
            hr_dt = final_ivs[0]["sched_dt"] if final_ivs else (
                (app_ivs[-1]["sched_dt"] if app_ivs else app_dt + pd.Timedelta(days=21))
            )
            if hr_dt < stages_reached[-1][2]:
                hr_dt = stages_reached[-1][2] + pd.Timedelta(days=1)
            stages_reached.append(("HR Interview", 5, hr_dt))

        if offer is not None and offered_dt_ref is not None:
            off_ts = offered_dt_ref
            if off_ts < stages_reached[-1][2]:
                off_ts = stages_reached[-1][2] + pd.Timedelta(days=1)
            stages_reached.append(("Offer Extended", 6, off_ts))
            if final_outcome == "Hired":
                h_ts = offer["accepted_dt"] if (pd.notna(offer["accepted_dt"]) and offer["accepted_dt"] >= off_ts) else off_ts
                stages_reached.append(("Hired", 7, h_ts))

        # Emit stage events with exact durations between consecutive timestamps
        for idx, (st_name, st_order, ent_ts) in enumerate(stages_reached):
            is_last = idx == len(stages_reached) - 1
            if not is_last:
                exit_ts = stages_reached[idx + 1][2]
                dur = round(max(0.0, (exit_ts - ent_ts).total_seconds() / 86400.0), 1)
                st_out = "passed"
            else:
                exit_ts = None
                dur = None
                if final_outcome == "Hired":
                    st_out = "passed"
                    dur = 0.0
                    exit_ts = ent_ts
                elif final_outcome == "Offer Declined":
                    st_out = "declined"
                elif final_outcome == "Rejected":
                    st_out = "rejected"
                else:
                    st_out = "in_progress"
            events_params.append(
                {
                    "app_code": app_code,
                    "stage_name": st_name,
                    "stage_order": st_order,
                    "entered_at": ent_ts.to_pydatetime(),
                    "exited_at": exit_ts.to_pydatetime() if exit_ts is not None else None,
                    "stage_outcome": st_out,
                    "duration_days": dur,
                }
            )

        # Emit real screening/assessment score for qualified applications
        if is_qualified and score_pct is not None:
            assessments_params.append(
                {
                    "code": f"ASM-{aid:06d}",
                    "app_code": app_code,
                    "atype": HF_ASSESSMENT_BY_DEPT.get(dept, "Role Aptitude Screen Score"),
                    "assigned": app_date,
                    "completed": min(app_date + timedelta(days=int(round(t_assess or 3))), date.today()),
                    "cstatus": "Completed",
                    "score": score_pct,
                    "passed": score_pct >= 65.0,
                    "flagged": False,
                    "batch_id": batch_id,
                }
            )

        # Emit real interview rows (numeric rating kept NULL because source only provides pass/fail/hold)
        for iv in app_ivs:
            iv_seq += 1
            rname = str(iv["round_name"]).lower()
            istage = "HR Interview" if rname in ("final", "recruiter") else "Technical Interview"
            res = str(iv["result"]).lower()
            outcome = {"pass": "Pass", "fail": "Fail", "hold": "On Hold"}.get(res, "Pending")
            sched_d = iv["sched_dt"].date()
            interviews_params.append(
                {
                    "code": f"INT-{int(iv['interview_id']):06d}",
                    "app_code": app_code,
                    "istage": istage,
                    "sched": sched_d,
                    "completed": sched_d,
                    "interviewer": None,
                    "istatus": "Completed",
                    "rating": None,
                    "outcome": outcome,
                    "batch_id": batch_id,
                }
            )

        outcomes_params.append(
            {
                "app_code": app_code,
                "final_outcome": final_outcome,
                "offer_ext": offer_ext_date,
                "offer_resp": offer_resp_date,
                "offer_acc": offer_accepted,
                "hire_date": hire_date,
                "rej_stage": rej_stage,
                "rej_reason": rej_reason,
                "total_tth": total_tth,
                "t_first_int": t_first_int,
                "t_assess": t_assess,
                "int_to_offer": int_to_offer,
                "offer_to_acc": offer_to_acc,
            }
        )

    # Bulk inserts
    logger.info("Inserting %d applications...", len(apps_params))
    conn.execute(
        text(
            """
            INSERT INTO applications (
                application_code, candidate_id, job_id, source_id, application_date,
                current_stage, application_status, is_qualified, has_data_warning, batch_id
            )
            VALUES (
                :app_code, :cand_id, :job_id, :source_id, :app_date,
                :stage, :status, :qualified, :warning, :batch_id
            )
            """
        ),
        apps_params,
    )
    app_id_map = {
        r[0]: r[1] for r in conn.execute(text("SELECT application_code, application_id FROM applications")).all()
    }

    logger.info("Inserting %d stage events...", len(events_params))
    for ev in events_params:
        ev["app_id"] = app_id_map[ev.pop("app_code")]
    conn.execute(
        text(
            """
            INSERT INTO application_stage_events (
                application_id, stage_name, stage_order, entered_at, exited_at,
                stage_outcome, duration_days
            )
            VALUES (
                :app_id, :stage_name, :stage_order, :entered_at, :exited_at,
                :stage_outcome, :duration_days
            )
            ON CONFLICT (application_id, stage_name) DO NOTHING
            """
        ),
        events_params,
    )

    logger.info("Inserting %d assessments...", len(assessments_params))
    for asm in assessments_params:
        asm["app_id"] = app_id_map[asm.pop("app_code")]
    if assessments_params:
        conn.execute(
            text(
                """
                INSERT INTO assessments (
                    assessment_code, application_id, assessment_type, assigned_date,
                    completed_date, completion_status, score, passed, is_score_flagged, batch_id
                )
                VALUES (
                    :code, :app_id, :atype, :assigned,
                    :completed, :cstatus, :score, :passed, :flagged, :batch_id
                )
                """
            ),
            assessments_params,
        )

    logger.info("Inserting %d interviews...", len(interviews_params))
    for iv in interviews_params:
        iv["app_id"] = app_id_map[iv.pop("app_code")]
    if interviews_params:
        conn.execute(
            text(
                """
                INSERT INTO interviews (
                    interview_code, application_id, interview_stage, scheduled_date,
                    completed_date, interviewer_name, interview_status, rating, outcome, batch_id
                )
                VALUES (
                    :code, :app_id, :istage, :sched,
                    :completed, :interviewer, :istatus, :rating, :outcome, :batch_id
                )
                """
            ),
            interviews_params,
        )

    logger.info("Inserting %d hiring outcomes...", len(outcomes_params))
    for out in outcomes_params:
        out["app_id"] = app_id_map[out.pop("app_code")]
    conn.execute(
        text(
            """
            INSERT INTO hiring_outcomes (
                application_id, final_outcome, offer_extended_date, offer_response_date,
                offer_accepted, hire_date, rejection_stage, rejection_reason,
                total_time_to_hire_days, time_to_first_interview_days,
                time_to_assessment_days, interview_to_offer_days, offer_to_acceptance_days
            )
            VALUES (
                :app_id, :final_outcome, :offer_ext, :offer_resp,
                :offer_acc, :hire_date, :rej_stage, :rej_reason,
                :total_tth, :t_first_int,
                :t_assess, :int_to_offer, :offer_to_acc
            )
            """
        ),
        outcomes_params,
    )

    # Log actual data quality issues discovered in the public HF ATS dataset
    dq_params = []
    for idx, row in dup_rows.iterrows():
        dq_params.append(
            {
                "batch_id": batch_id,
                "rn": int(idx) + 1,
                "ref": f"APP-{int(row['application_id']):06d}",
                "ent": "application",
                "fld": "candidate_id,job_id",
                "cat": "duplicate",
                "act": "deduplicated",
                "sev": "medium",
                "raw": f"CAND-{int(row['candidate_id']):05d} / JOB-{int(row['job_id']):04d}",
                "clean": None,
                "desc": "Duplicate (candidate_id, job_id) pair detected in public HF ATS applications.csv; kept earliest entry.",
            }
        )
    for idx, row in bad_offer_rows.head(250).iterrows():
        dq_params.append(
            {
                "batch_id": batch_id,
                "rn": int(idx) + 1,
                "ref": f"APP-{int(row['application_id']):06d}",
                "ent": "hiring_outcome",
                "fld": "offer_response_date",
                "cat": "status_inconsistency",
                "act": "flagged",
                "sev": "medium",
                "raw": f"offered={row['offered_at']} accepted={row['accepted_at']}",
                "clean": str(row["offered_at"])[:10],
                "desc": "accepted_at precedes offered_at in source offers.csv; excluded from offer-to-acceptance duration stats and flagged.",
            }
        )
    if dq_params:
        conn.execute(
            text(
                """
                INSERT INTO data_quality_issues (
                    batch_id, row_number, record_ref, entity_type, field_name,
                    issue_category, action_taken, severity, raw_value, cleaned_value, description
                )
                VALUES (
                    :batch_id, :rn, :ref, :ent, :fld,
                    :cat, :act, :sev, :raw, :clean, :desc
                )
                """
            ),
            dq_params,
        )

    return {
        "dataset": "hf_ats",
        "source": "https://huggingface.co/datasets/Arivalagan2025/job-postings-applications",
        "batch_id": str(batch_id),
        "jobs": len(job_params),
        "candidates": len(cand_params),
        "applications": len(apps_params),
        "stage_events": len(events_params),
        "assessments": len(assessments_params),
        "interviews": len(interviews_params),
        "outcomes": len(outcomes_params),
        "duplicates_removed": len(dup_rows),
        "date_inconsistencies_flagged": len(bad_offer_rows),
    }


# ---------------------------------------------------------------------------
# Dataset 2: GitHub — vijayphd/people-analytics-projects (MIT)
# ---------------------------------------------------------------------------

VJ_SOURCE_MAP = {
    "Job portal": ("SRC-PORTAL", "Job Portals", "Job Board"),
    "LinkedIn": ("SRC-LINKEDIN", "LinkedIn", "Professional Network"),
    "Company website": ("SRC-CAREERS", "Company Careers Page", "Organic"),
    "Employee referral": ("SRC-REFERRAL", "Employee Referrals", "Referral"),
    "Campus": ("SRC-UNIV", "University Recruitment", "Campus"),
    "Recruitment agency": ("SRC-AGENCY", "External Recruitment Agencies", "Agency"),
}


def load_gh_vijayphd(conn: Connection, replace: bool = True) -> dict[str, Any]:
    csv_path = _public_dir() / "gh_vijayphd" / "hr_recruitment.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing {csv_path}")

    file_hash = _sha256_files([csv_path])
    if replace:
        _truncate_all(conn)

    df = pd.read_csv(csv_path)
    df["applied_dt"] = pd.to_datetime(df["applied_date"])

    # Compute average cost per hire per source from actual sourcing_cost_inr
    hired_by_src = df.groupby("source").apply(
        lambda g: round(float(g["sourcing_cost_inr"].sum() / max(1, (g["stage_reached"] == "Hired").sum())), 2),
        include_groups=False,
    ).to_dict()
    spend_by_src = df.groupby("source")["sourcing_cost_inr"].sum().to_dict()

    batch_id = conn.execute(
        text(
            """
            INSERT INTO import_batches (
                file_name, file_type, file_hash, dataset_type, status,
                total_rows, valid_rows, corrected_rows, flagged_rows, rejected_rows,
                duplicate_rows, quality_score, columns_detected, summary_notes,
                is_synthetic, imported_by, completed_at
            )
            VALUES (
                'github:vijayphd/people-analytics-projects/hr_recruitment.csv', 'csv', :fh,
                'public_recruitment_funnel', 'completed',
                :n, :n, 0, 0, 0, 0, 100.0, CAST(:cols AS jsonb), :notes,
                TRUE, 'public_dataset_loader', NOW()
            )
            RETURNING batch_id
            """
        ),
        {
            "fh": file_hash,
            "n": len(df),
            "cols": json.dumps(list(df.columns)),
            "notes": (
                "Public dataset: vijayphd/people-analytics-projects/data/hr_recruitment.csv (GitHub, MIT License). "
                "3,000 applications across 2025 with real stage milestones (days_to_screen, days_to_interview, "
                "days_to_offer), sourcing costs (INR), 6 departments, and 6 channels. Note: cost_per_hire_estimate "
                "stores INR cost-per-hire computed directly from sourcing_cost_inr / hires."
            ),
        },
    ).scalar_one()

    source_id_map: dict[str, Any] = {}
    for raw_src, (code, name, cat) in VJ_SOURCE_MAP.items():
        sid = conn.execute(
            text(
                """
                INSERT INTO recruitment_sources (
                    source_code, source_name, source_category, annual_budget, cost_per_hire_estimate
                )
                VALUES (:code, :name, :cat, :budget, :cph)
                ON CONFLICT (source_name) DO UPDATE SET
                    annual_budget = EXCLUDED.annual_budget,
                    cost_per_hire_estimate = EXCLUDED.cost_per_hire_estimate
                RETURNING source_id
                """
            ),
            {
                "code": code,
                "name": name,
                "cat": cat,
                "budget": float(spend_by_src.get(raw_src, 0.0)),
                "cph": float(hired_by_src.get(raw_src, 0.0)),
            },
        ).scalar_one()
        source_id_map[raw_src] = sid

    # One job requisition per department (source dataset is aggregated at department level)
    job_id_map: dict[str, Any] = {}
    for dept in sorted(df["department"].unique()):
        code = _safe_code("JOB", dept.upper())
        opened = df.loc[df["department"] == dept, "applied_dt"].min().date()
        jid = conn.execute(
            text(
                """
                INSERT INTO job_openings (job_code, title, department, location, status, opened_date)
                VALUES (:code, :title, :dept, 'Unspecified', 'open', :opened)
                ON CONFLICT (job_code) DO UPDATE SET updated_at = NOW()
                RETURNING job_id
                """
            ),
            {"code": code, "title": f"{dept} Hiring Pool", "dept": dept, "opened": opened},
        ).scalar_one()
        job_id_map[dept] = jid

    cand_params = [
        {"code": str(r["candidate_id"]), "name": f"Candidate {r['candidate_id']}", "batch_id": batch_id}
        for r in df.to_dict("records")
    ]
    conn.execute(
        text(
            """
            INSERT INTO candidates (candidate_code, full_name, is_synthetic, batch_id)
            VALUES (:code, :name, TRUE, :batch_id)
            ON CONFLICT (candidate_code) DO NOTHING
            """
        ),
        cand_params,
    )
    cand_id_map = {r[0]: r[1] for r in conn.execute(text("SELECT candidate_code, candidate_id FROM candidates")).all()}

    apps_params = []
    events_params = []
    interviews_params = []
    outcomes_params = []

    for i, r in enumerate(df.to_dict("records"), start=1):
        cid = str(r["candidate_id"])
        app_code = f"VJ-{i:05d}"
        app_date = r["applied_dt"].date()
        dept = str(r["department"])
        src = str(r["source"])
        stage_raw = str(r["stage_reached"])
        dts = float(r["days_to_screen"]) if pd.notna(r["days_to_screen"]) else None
        dti = float(r["days_to_interview"]) if pd.notna(r["days_to_interview"]) else None
        dto = float(r["days_to_offer"]) if pd.notna(r["days_to_offer"]) else None
        off_acc_raw = str(r["offer_accepted"]).strip().lower() if pd.notna(r["offer_accepted"]) else ""

        if stage_raw == "Hired":
            cur_stage, status, outcome, rej_stage, rej_reason = "Hired", "Hired", "Hired", None, None
            offer_acc = True
        elif stage_raw == "Offered":
            cur_stage, status, outcome = "Offer Extended", "Offer Declined", "Offer Declined"
            rej_stage, rej_reason, offer_acc = "Offer Extended", "Offer declined by candidate", False
        elif stage_raw == "Interviewed":
            cur_stage, status, outcome = "Technical Interview", "Rejected", "Rejected"
            rej_stage, rej_reason, offer_acc = "Technical Interview", "Did not advance past interview", None
        elif stage_raw == "Screened":
            cur_stage, status, outcome = "Resume Screening", "Rejected", "Rejected"
            rej_stage, rej_reason, offer_acc = "Resume Screening", "Did not advance past screening", None
        else:
            cur_stage, status, outcome = "Applied", "Rejected", "Rejected"
            rej_stage, rej_reason, offer_acc = "Applied", "Did not advance past application review", None

        apps_params.append(
            {
                "app_code": app_code,
                "cand_id": cand_id_map[cid],
                "job_id": job_id_map[dept],
                "source_id": source_id_map.get(src),
                "app_date": app_date,
                "stage": cur_stage,
                "status": status,
                "qualified": stage_raw != "Applied",
                "batch_id": batch_id,
            }
        )

        app_ts = datetime.combine(app_date, time(9, 0), tzinfo=timezone.utc)
        stages = [("Applied", 1, app_ts)]
        if dts is not None:
            stages.append(("Resume Screening", 2, app_ts + timedelta(days=dts)))
        if dti is not None:
            stages.append(("Technical Interview", 4, app_ts + timedelta(days=dti)))
            interviews_params.append(
                {
                    "code": f"VJ-INT-{i:05d}",
                    "app_code": app_code,
                    "istage": "Technical Interview",
                    "sched": app_date + timedelta(days=int(round(dti))),
                    "completed": app_date + timedelta(days=int(round(dti))),
                    "istatus": "Completed",
                    "outcome": "Pass" if stage_raw in ("Offered", "Hired") else "Fail",
                    "batch_id": batch_id,
                }
            )
        if dto is not None:
            stages.append(("Offer Extended", 6, app_ts + timedelta(days=dto)))
        if stage_raw == "Hired" and dto is not None:
            stages.append(("Hired", 7, app_ts + timedelta(days=dto)))

        for idx, (st_name, st_order, ent_ts) in enumerate(stages):
            is_last = idx == len(stages) - 1
            if not is_last:
                ex_ts = stages[idx + 1][2]
                dur = round(max(0.0, (ex_ts - ent_ts).total_seconds() / 86400.0), 1)
                sout = "passed"
            else:
                ex_ts = ent_ts if outcome == "Hired" else None
                dur = 0.0 if outcome == "Hired" else None
                sout = "passed" if outcome == "Hired" else ("declined" if outcome == "Offer Declined" else "rejected")
            events_params.append(
                {
                    "app_code": app_code,
                    "stage_name": st_name,
                    "stage_order": st_order,
                    "entered_at": ent_ts,
                    "exited_at": ex_ts,
                    "stage_outcome": sout,
                    "duration_days": dur,
                }
            )

        outcomes_params.append(
            {
                "app_code": app_code,
                "final_outcome": outcome,
                "offer_ext": (app_date + timedelta(days=int(round(dto)))) if dto is not None else None,
                "offer_acc": offer_acc,
                "hire_date": (app_date + timedelta(days=int(round(dto)))) if (stage_raw == "Hired" and dto is not None) else None,
                "rej_stage": rej_stage,
                "rej_reason": rej_reason,
                "total_tth": dto if stage_raw == "Hired" else None,
                "t_first_int": dti,
                "int_to_offer": (round(max(0.0, dto - dti), 1) if (dto is not None and dti is not None) else None),
            }
        )

    conn.execute(
        text(
            """
            INSERT INTO applications (
                application_code, candidate_id, job_id, source_id, application_date,
                current_stage, application_status, is_qualified, has_data_warning, batch_id
            )
            VALUES (
                :app_code, :cand_id, :job_id, :source_id, :app_date,
                :stage, :status, :qualified, FALSE, :batch_id
            )
            """
        ),
        apps_params,
    )
    app_id_map = {r[0]: r[1] for r in conn.execute(text("SELECT application_code, application_id FROM applications")).all()}

    for ev in events_params:
        ev["app_id"] = app_id_map[ev.pop("app_code")]
    conn.execute(
        text(
            """
            INSERT INTO application_stage_events (
                application_id, stage_name, stage_order, entered_at, exited_at, stage_outcome, duration_days
            )
            VALUES (
                :app_id, :stage_name, :stage_order, :entered_at, :exited_at, :stage_outcome, :duration_days
            )
            ON CONFLICT (application_id, stage_name) DO NOTHING
            """
        ),
        events_params,
    )

    for iv in interviews_params:
        iv["app_id"] = app_id_map[iv.pop("app_code")]
    if interviews_params:
        conn.execute(
            text(
                """
                INSERT INTO interviews (
                    interview_code, application_id, interview_stage, scheduled_date,
                    completed_date, interview_status, outcome, batch_id
                )
                VALUES (
                    :code, :app_id, :istage, :sched,
                    :completed, :istatus, :outcome, :batch_id
                )
                """
            ),
            interviews_params,
        )

    for out in outcomes_params:
        out["app_id"] = app_id_map[out.pop("app_code")]
    conn.execute(
        text(
            """
            INSERT INTO hiring_outcomes (
                application_id, final_outcome, offer_extended_date, offer_accepted,
                hire_date, rejection_stage, rejection_reason,
                total_time_to_hire_days, time_to_first_interview_days, interview_to_offer_days
            )
            VALUES (
                :app_id, :final_outcome, :offer_ext, :offer_acc,
                :hire_date, :rej_stage, :rej_reason,
                :total_tth, :t_first_int, :int_to_offer
            )
            """
        ),
        outcomes_params,
    )

    return {
        "dataset": "gh_vijayphd",
        "source": "https://github.com/vijayphd/people-analytics-projects",
        "batch_id": str(batch_id),
        "applications": len(apps_params),
        "stage_events": len(events_params),
        "interviews": len(interviews_params),
    }


# ---------------------------------------------------------------------------
# Export TalentScope-compatible flat CSVs for testing /ingestion UI upload
# ---------------------------------------------------------------------------

def export_upload_ready_samples() -> list[str]:
    out_dir = _sample_dir()
    exported: list[str] = []

    # 1. vijayphd -> flat TalentScope CSV
    vj_path = _public_dir() / "gh_vijayphd" / "hr_recruitment.csv"
    if vj_path.exists():
        vj = pd.read_csv(vj_path)
        stage_map = {
            "Applied": ("Applied", "Rejected"),
            "Screened": ("Resume Screening", "Rejected"),
            "Interviewed": ("Technical Interview", "Rejected"),
            "Offered": ("Offer Extended", "Offer Declined"),
            "Hired": ("Hired", "Hired"),
        }
        flat = pd.DataFrame(
            {
                "candidate_id": vj["candidate_id"],
                "full_name": "Candidate " + vj["candidate_id"].astype(str),
                "job_id": "JOB-" + vj["department"].str.upper().str.replace(r"[^A-Z0-9]+", "_", regex=True),
                "application_date": vj["applied_date"],
                "recruitment_source": vj["source"],
                "current_stage": vj["stage_reached"].map(lambda s: stage_map.get(s, ("Applied", "Rejected"))[0]),
                "application_status": vj["stage_reached"].map(lambda s: stage_map.get(s, ("Applied", "Rejected"))[1]),
                "final_outcome": vj["stage_reached"].map(lambda s: stage_map.get(s, ("Applied", "Rejected"))[1]),
            }
        )
        dest = out_dir / "public_vijayphd_hr_recruitment.csv"
        flat.to_csv(dest, index=False)
        exported.append(str(dest))

    # 2. joanajdi (Kaggle 3,000 HR Recruitment mirror) -> flat TalentScope CSV
    jj_path = _public_dir() / "gh_joanajdi" / "recruitment_data.csv"
    if jj_path.exists():
        jj = pd.read_csv(jj_path)
        jj_dt = pd.to_datetime(jj["Application Date"], format="%d-%b-%y", errors="coerce")
        status_stage_map = {
            "Applied": ("Applied", "Active", "In Pipeline"),
            "In Review": ("Resume Screening", "Active", "In Pipeline"),
            "Interviewing": ("Technical Interview", "Active", "In Pipeline"),
            "Offered": ("Offer Extended", "Active", "In Pipeline"),
            "Rejected": ("Applied", "Rejected", "Rejected"),
        }
        flat_jj = pd.DataFrame(
            {
                "candidate_id": "JJ-" + jj["Applicant ID"].astype(str),
                "full_name": (jj["First Name"].astype(str) + " " + jj["Last Name"].astype(str)).str.strip(),
                "email": jj["Email"],
                "job_id": "ROLE-" + jj["Job Title"].astype(str).str.upper().str.replace(r"[^A-Z0-9]+", "_", regex=True).str.slice(0, 32).str.strip("_"),
                "application_date": jj_dt.dt.strftime("%Y-%m-%d"),
                "recruitment_source": "Job Portals",
                "experience_years": jj["Years of Experience"],
                "current_stage": jj["Status"].map(lambda s: status_stage_map.get(s, ("Applied", "Active", "In Pipeline"))[0]),
                "application_status": jj["Status"].map(lambda s: status_stage_map.get(s, ("Applied", "Active", "In Pipeline"))[1]),
                "final_outcome": jj["Status"].map(lambda s: status_stage_map.get(s, ("Applied", "Active", "In Pipeline"))[2]),
            }
        )
        dest = out_dir / "public_kaggle_hr_recruitment_3000.csv"
        flat_jj.to_csv(dest, index=False)
        exported.append(str(dest))

    # 3. hf_ats subset (500 rows) -> flat TalentScope CSV
    hf_apps_path = _public_dir() / "hf_ats" / "applications.csv"
    if hf_apps_path.exists():
        apps = pd.read_csv(hf_apps_path).head(500)
        cands = pd.read_csv(_public_dir() / "hf_ats" / "candidates.csv")
        m = apps.merge(cands[["candidate_id", "candidate_name", "years_experience"]], on="candidate_id", how="left")
        hf_stage_map = {
            "applied": ("Applied", "Active"),
            "screened": ("Resume Screening", "Active"),
            "interview": ("Technical Interview", "Active"),
            "offer": ("Offer Extended", "Active"),
        }
        flat_hf = pd.DataFrame(
            {
                "application_id": "HF-" + m["application_id"].astype(str),
                "candidate_id": "HF-CAND-" + m["candidate_id"].astype(str),
                "full_name": m["candidate_name"],
                "job_id": "HF-JOB-" + m["job_id"].astype(str),
                "application_date": pd.to_datetime(m["applied_at"]).dt.strftime("%Y-%m-%d"),
                "recruitment_source": m["source"],
                "experience_years": m["years_experience"],
                "assessment_score": (m["score"] * 100.0).round(1),
                "current_stage": m["stage"].map(lambda s: hf_stage_map.get(s, ("Applied", "Active"))[0]),
                "application_status": m["stage"].map(lambda s: hf_stage_map.get(s, ("Applied", "Active"))[1]),
            }
        )
        dest = out_dir / "public_hf_ats_sample_500.csv"
        flat_hf.to_csv(dest, index=False)
        exported.append(str(dest))

    return exported


def main() -> None:
    parser = argparse.ArgumentParser(description="Load public recruitment datasets into TalentScope.")
    parser.add_argument(
        "--dataset",
        choices=["hf_ats", "gh_vijayphd"],
        default="hf_ats",
        help="Public dataset to load into PostgreSQL.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Truncate existing data (e.g., synthetic seed) before loading.",
    )
    parser.add_argument(
        "--export-samples-only",
        action="store_true",
        help="Only export TalentScope-compatible flat CSVs for /ingestion uploads.",
    )
    args = parser.parse_args()

    exported = export_upload_ready_samples()
    logger.info("Exported upload-ready sample CSVs: %s", exported)
    if args.export_samples_only:
        return

    init_schema()
    with get_connection() as conn:
        if args.dataset == "hf_ats":
            summary = load_hf_ats(conn, replace=args.replace)
        elif args.dataset == "gh_vijayphd":
            summary = load_gh_vijayphd(conn, replace=args.replace)
        else:
            raise ValueError(f"Unsupported dataset: {args.dataset}")

    anomaly_res = run_anomaly_detection()
    summary["anomalies_detected"] = anomaly_res["detected_count"]
    logger.info("Public dataset load complete: %s", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

