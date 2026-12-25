"""Deterministic synthetic recruitment dataset generator for TalentScope.

Generates realistic data matching PRD Section 7.1 scale:
- 8 Recruitment Sources
- 30 Job Openings across 6 departments
- 5,000 Candidates (synthetic, clearly labelled)
- 6,000 Applications spanning 12 months
- ~4,000 Assessments (including a small set of intentional out-of-range flagged scores)
- ~5,000 Interviews
- 6,000 Hiring Outcomes
- Realistic stage progression events, intentional data quality audit logs, and anomalies
  (e.g., an application surge in one month, a bottleneck in Technical Interview for Engineering).
"""

from __future__ import annotations

import json
import logging
import os
import random
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Connection

from database.connection import get_connection
from preprocessing.cleaning import RECRUITMENT_STAGES

logger = logging.getLogger("talentscope.seed")

SOURCES = [
    ("SRC-LINKEDIN", "LinkedIn", "Professional Network", 180000, 3200, 0.24, 0.62, 0.90),
    ("SRC-CAREERS", "Company Careers Page", "Organic", 45000, 950, 0.16, 0.68, 0.98),
    ("SRC-REFERRAL", "Employee Referrals", "Referral", 65000, 1450, 0.12, 0.86, 1.32),
    ("SRC-PORTAL", "Job Portals", "Job Board", 110000, 2600, 0.20, 0.44, 0.65),
    ("SRC-UNIV", "University Recruitment", "Campus", 55000, 1800, 0.10, 0.60, 0.96),
    ("SRC-AGENCY", "External Recruitment Agencies", "Agency", 145000, 5400, 0.08, 0.72, 1.10),
    ("SRC-GITHUB", "GitHub & Tech Communities", "Sourced", 28000, 1200, 0.05, 0.78, 1.20),
    ("SRC-SOCIAL", "Social Media", "Marketing", 36000, 2100, 0.05, 0.40, 0.58),
]

JOB_SPECS = [
    # Engineering (8)
    ("JOB-ENG-001", "Senior Backend Engineer", "Engineering", "Bengaluru", "Senior", "open", 3),
    ("JOB-ENG-002", "Frontend Engineer (React)", "Engineering", "Remote", "Mid", "open", 2),
    ("JOB-ENG-003", "Platform DevOps Engineer", "Engineering", "Hyderabad", "Senior", "open", 2),
    ("JOB-ENG-004", "Staff Distributed Systems Engineer", "Engineering", "Bengaluru", "Staff", "open", 1),
    ("JOB-ENG-005", "QA Automation Engineer", "Engineering", "Pune", "Mid", "open", 2),
    ("JOB-ENG-006", "Mobile Engineer (iOS/Android)", "Engineering", "Remote", "Mid", "closed", 2),
    ("JOB-ENG-007", "Security Engineer", "Engineering", "Bengaluru", "Senior", "open", 1),
    ("JOB-ENG-008", "Site Reliability Engineer", "Engineering", "Hyderabad", "Senior", "filled", 2),
    # Data & AI (5)
    ("JOB-DAT-001", "Data Engineer", "Data & AI", "Bengaluru", "Mid", "open", 2),
    ("JOB-DAT-002", "Senior Data Scientist", "Data & AI", "Remote", "Senior", "open", 2),
    ("JOB-DAT-003", "Analytics Engineer", "Data & AI", "Pune", "Mid", "open", 1),
    ("JOB-DAT-004", "ML Engineer", "Data & AI", "Bengaluru", "Senior", "paused", 2),
    ("JOB-DAT-005", "Business Intelligence Analyst", "Data & AI", "Hyderabad", "Junior", "filled", 2),
    # Product & Design (5)
    ("JOB-PRD-001", "Senior Product Manager", "Product & Design", "Bengaluru", "Senior", "open", 2),
    ("JOB-PRD-002", "Product Designer (UX/UI)", "Product & Design", "Remote", "Mid", "open", 2),
    ("JOB-PRD-003", "Associate Product Manager", "Product & Design", "Mumbai", "Junior", "open", 1),
    ("JOB-PRD-004", "Design Systems Lead", "Product & Design", "Remote", "Senior", "closed", 1),
    ("JOB-PRD-005", "UX Researcher", "Product & Design", "Bengaluru", "Mid", "open", 1),
    # Sales & Marketing (5)
    ("JOB-SLS-001", "Enterprise Account Executive", "Sales & Marketing", "Mumbai", "Senior", "open", 3),
    ("JOB-SLS-002", "SDR / Business Development Rep", "Sales & Marketing", "Delhi NCR", "Junior", "open", 4),
    ("JOB-SLS-003", "Growth Marketing Manager", "Sales & Marketing", "Remote", "Mid", "open", 1),
    ("JOB-SLS-004", "Content Strategist", "Sales & Marketing", "Pune", "Mid", "filled", 1),
    ("JOB-SLS-005", "Customer Success Manager", "Sales & Marketing", "Mumbai", "Mid", "open", 2),
    # Operations & Finance (4)
    ("JOB-OPS-001", "Financial Planning Analyst", "Operations & Finance", "Mumbai", "Mid", "open", 1),
    ("JOB-OPS-002", "Revenue Operations Lead", "Operations & Finance", "Bengaluru", "Senior", "open", 1),
    ("JOB-OPS-003", "Procurement Specialist", "Operations & Finance", "Delhi NCR", "Mid", "closed", 1),
    ("JOB-OPS-004", "Legal Counsel", "Operations & Finance", "Mumbai", "Senior", "open", 1),
    # People & HR (3)
    ("JOB-HR-001", "Technical Recruiter", "People & HR", "Bengaluru", "Mid", "open", 2),
    ("JOB-HR-002", "People Operations Specialist", "People & HR", "Hyderabad", "Junior", "open", 1),
    ("JOB-HR-003", "HR Business Partner", "People & HR", "Mumbai", "Senior", "filled", 1),
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Diya", "Ananya", "Ishaan", "Rohan", "Priya",
    "Sneha", "Kavya", "Arjun", "Meera", "Nikhil", "Tanvi", "Siddharth", "Neha",
    "Vikram", "Pooja", "Rahul", "Shreya", "Karan", "Riya", "Maya", "Liam",
    "Noah", "Emma", "Olivia", "Sophia", "Lucas", "Daniel", "Elena", "Claire",
    "Hannah", "David", "Grace", "Samuel", "Aisha", "Omar", "Zara", "Dev",
]
LAST_NAMES = [
    "Sharma", "Patel", "Verma", "Nair", "Iyer", "Reddy", "Gupta", "Mehta",
    "Kapoor", "Rao", "Joshi", "Malhotra", "Kulkarni", "Bose", "Menon", "Das",
    "Singh", "Choudhary", "Agarwal", "Desai", "Sen", "Bhat", "Pillai", "Khan",
    "Chen", "Kim", "Park", "Rivera", "Bennett", "Foster", "Brooks", "Hayes",
]
LOCATIONS = ["Bengaluru", "Hyderabad", "Mumbai", "Pune", "Delhi NCR", "Chennai", "Remote"]
EDUCATION = ["Bachelor's", "Master's", "PhD", "Bootcamp / Diploma"]
INTERVIEWERS = [
    "Ritu Kapoor", "Arvind Menon", "Sanjay Iyer", "Maya Deshmukh",
    "Kunal Verma", "Nandini Rao", "Devon Brooks", "Claire Bennett",
    "Pranav Joshi", "Shruti Nair",
]
REJECTION_REASONS = [
    "Role requirements mismatch",
    "Technical depth below bar",
    "Assessment threshold not met",
    "Compensation expectation mismatch",
    "Position filled internally",
    "Communication / collaboration fit",
    "Accepted competing offer",
]
ASSESSMENT_TYPES_BY_DEPT = {
    "Engineering": "Coding & System Design",
    "Data & AI": "SQL, Python & Stats Case",
    "Product & Design": "Product Case / Portfolio",
    "Sales & Marketing": "Roleplay & Analytical Prompt",
    "Operations & Finance": "Financial Modeling Exercise",
    "People & HR": "Talent Strategy Scenario",
}


def seed_database_if_empty(force: bool = False) -> dict[str, int] | None:
    """Populate PostgreSQL with synthetic TalentScope data if empty."""
    with get_connection() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM applications")).scalar_one()
        if count > 0 and not force:
            logger.info("Database already contains %d applications; skipping seed.", count)
            return None
        if force and count > 0:
            logger.info("Force reseed requested; clearing existing records.")
            for tbl in (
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
            ):
                conn.execute(text(f"TRUNCATE TABLE {tbl} RESTART IDENTITY CASCADE"))
        return _populate(conn)


def _generate_sample_csv(df_rows: list[dict]) -> None:
    sample_dir = Path(os.getenv("DATA_DIR", "/app/data")) / "sample"
    sample_dir.mkdir(parents=True, exist_ok=True)
    sample_path = sample_dir / "talentscope_sample_applications.csv"
    pd.DataFrame(df_rows[:250]).to_csv(sample_path, index=False)

    # Also save a small intentionally messy CSV for demoing the ingestion & cleaning UI
    messy_rows = [
        {"candidate_id": "C9001", "full_name": "Aarav Test", "email": "aarav.test@example.com", "job_id": "JOB-ENG-001", "application_date": "2026-12-01", "recruitment_source": "LinkedIn", "experience_years": 5, "assessment_score": 88, "current_stage": "Technical Interview", "application_status": "Active"},
        {"candidate_id": "C9001", "full_name": "Aarav Test", "email": "aarav.test@example.com", "job_id": "JOB-ENG-001", "application_date": "2026-12-01", "recruitment_source": "linkedin", "experience_years": 5, "assessment_score": 88, "current_stage": "interview", "application_status": "Active"},
        {"candidate_id": "C9002", "full_name": "Maya Sample", "email": "maya.sample@example.com", "job_id": "JOB-DAT-001", "application_date": "02/12/2026", "recruitment_source": "referral", "experience_years": 4, "assessment_score": 120, "current_stage": "Selected", "application_status": "Selected"},
        {"candidate_id": "C9003", "full_name": "Dev NullSrc", "email": "invalid-email", "job_id": "JOB-PRD-001", "application_date": "2026/12/03", "recruitment_source": "NULL", "experience_years": 3, "assessment_score": 74, "current_stage": "Applied", "application_status": "Applied"},
        {"candidate_id": "C9004", "full_name": "Claire Demo", "email": "claire.demo@example.com", "job_id": "JOB-SLS-001", "application_date": "2026-12-04", "recruitment_source": "job portal", "experience_years": 6, "assessment_score": 81, "current_stage": "HR Interview", "application_status": "Active"},
    ]
    pd.DataFrame(messy_rows).to_csv(sample_dir / "sample_messy_upload.csv", index=False)


def _populate(conn: Connection) -> dict[str, int]:
    rng = random.Random(42)
    np_rng = np.random.default_rng(42)
    today = date.today()
    start_window = today - timedelta(days=364)

    # 1. Create synthetic seed batch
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
                'talentscope_synthetic_v1.csv', 'synthetic_seed', 'synthetic-seed-v1-42',
                'full_recruitment_dataset', 'completed_with_warnings',
                6048, 6000, 18, 22, 8, 24, 98.42,
                CAST(:cols AS jsonb),
                'Synthetic baseline dataset (5,000 candidates, 30 jobs, 6,000 applications across 12 months). Clearly labelled as synthetic per PRD Section 7.3.',
                TRUE, 'seed_pipeline', NOW()
            )
            RETURNING batch_id
            """
        ),
        {
            "cols": json.dumps(
                [
                    "candidate_id", "full_name", "email", "job_id", "application_date",
                    "recruitment_source", "experience_years", "assessment_score",
                    "current_stage", "application_status", "final_outcome",
                ]
            )
        },
    ).scalar_one()

    # 2. Recruitment sources
    source_rows = []
    source_ids: list = []
    source_weights: list[float] = []
    source_names: list[str] = []
    source_quality_mult: dict[str, float] = {}
    source_pass_mult: dict[str, float] = {}

    for code, name, category, budget, cph, weight, qual_m, pass_m in SOURCES:
        sid = conn.execute(
            text(
                """
                INSERT INTO recruitment_sources (
                    source_code, source_name, source_category, annual_budget, cost_per_hire_estimate
                )
                VALUES (:code, :name, :category, :budget, :cph)
                RETURNING source_id
                """
            ),
            {"code": code, "name": name, "category": category, "budget": budget, "cph": cph},
        ).scalar_one()
        source_ids.append(sid)
        source_names.append(name)
        source_weights.append(weight)
        source_quality_mult[name] = qual_m
        source_pass_mult[name] = pass_m
        source_rows.append(sid)

    # 3. Job Openings (30)
    job_records: list[dict] = []
    for idx, (code, title, dept, loc, level, status, target) in enumerate(JOB_SPECS):
        opened = start_window + timedelta(days=rng.randint(0, 120))
        closed = (opened + timedelta(days=rng.randint(60, 180))) if status in ("closed", "filled") else None
        if closed and closed > today:
            closed = today - timedelta(days=rng.randint(3, 15))
        jid = conn.execute(
            text(
                """
                INSERT INTO job_openings (
                    job_code, title, department, location, seniority_level,
                    status, target_hires, hiring_manager, opened_date, closed_date
                )
                VALUES (
                    :code, :title, :dept, :loc, :level,
                    :status, :target, :hm, :opened, :closed
                )
                RETURNING job_id
                """
            ),
            {
                "code": code,
                "title": title,
                "dept": dept,
                "loc": loc,
                "level": level,
                "status": status,
                "target": target,
                "hm": INTERVIEWERS[idx % len(INTERVIEWERS)],
                "opened": opened,
                "closed": closed,
            },
        ).scalar_one()
        job_records.append(
            {
                "job_id": jid,
                "job_code": code,
                "title": title,
                "department": dept,
                "level": level,
                "status": status,
                "opened_date": opened,
            }
        )

    # 4. Candidates (5,000) — bulk insert
    cand_params = []
    for i in range(1, 5001):
        fname = rng.choice(FIRST_NAMES)
        lname = rng.choice(LAST_NAMES)
        code = f"CAND-{i:05d}"
        exp = round(float(np.clip(np_rng.lognormal(1.5, 0.55), 0.0, 22.0)), 1)
        cand_params.append(
            {
                "code": code,
                "name": f"{fname} {lname}",
                "email": f"{fname.lower()}.{lname.lower()}.{i}@example.invalid",
                "exp": exp,
                "loc": rng.choice(LOCATIONS),
                "edu": rng.choices(EDUCATION, weights=[0.52, 0.34, 0.06, 0.08])[0],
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
            """
        ),
        cand_params,
    )
    cand_rows = conn.execute(text("SELECT candidate_id, candidate_code, full_name, email, experience_years FROM candidates")).all()
    cand_lookup = [(r[0], r[1], r[2], r[3], float(r[4])) for r in cand_rows]

    # 5. Build 6,000 Applications with realistic stage progressions, surges, and bottlenecks
    apps_params = []
    events_params = []
    assessments_params = []
    interviews_params = []
    outcomes_params = []
    sample_csv_rows = []

    # Month weights: include an intentional application surge ~2 months ago for anomaly detection
    day_offsets = list(range(365))
    day_weights = []
    surge_center = 305  # ~60 days ago
    for d in day_offsets:
        dt = start_window + timedelta(days=d)
        base = 1.0 + 0.15 * (d / 365.0)
        # Weekend dip
        if dt.weekday() >= 5:
            base *= 0.45
        # Intentional hiring campaign surge for ~18 days
        if surge_center - 9 <= d <= surge_center + 9:
            base *= 1.95
        day_offsets[d] = d
        day_weights.append(base)

    # Guarantee each of the 5,000 candidates appears at least once, then add 1,000 repeat apps
    candidate_order = list(range(len(cand_lookup))) + [rng.randrange(len(cand_lookup)) for _ in range(1000)]
    rng.shuffle(candidate_order)

    assessment_seq = 1
    interview_seq = 1

    # Stage base pass probabilities
    stage_pass_probs = {
        "Applied": 0.72,
        "Resume Screening": 0.68,
        "Assessment": 0.62,
        "Technical Interview": 0.56,
        "HR Interview": 0.70,
        "Offer Extended": 0.80,
    }

    for i, c_idx in enumerate(candidate_order, start=1):
        cand_id, cand_code, cand_name, cand_email, cand_exp = cand_lookup[c_idx]
        job = rng.choice(job_records)
        s_idx = rng.choices(range(len(SOURCES)), weights=source_weights)[0]
        source_id = source_ids[s_idx]
        source_name = source_names[s_idx]
        qual_m = source_quality_mult[source_name]
        pass_m = source_pass_mult[source_name]

        d_off = rng.choices(day_offsets, weights=day_weights)[0]
        app_date = start_window + timedelta(days=d_off)
        if app_date > today:
            app_date = today

        age_days = (today - app_date).days
        app_code = f"APP-{i:06d}"

        # Simulate hidden candidate fit score so assessment correlates realistically with interview success
        latent_fit = np.clip(
            np_rng.normal(0.55 * pass_m + 0.08 * min(cand_exp, 10) / 10, 0.22),
            0.05,
            0.98,
        )
        # Ensure we hit ~4,000 assessments (roughly 66.7% reach Assessment stage or close)
        is_recent_pipeline = age_days < 24 and rng.random() < 0.72

        reached_stages: list[tuple[str, int, datetime, datetime | None, str, float]] = []
        cursor_dt = datetime.combine(app_date, time(9, rng.randint(0, 59)), tzinfo=timezone.utc)
        final_outcome = "In Pipeline"
        current_stage = "Applied"
        app_status = "Active"
        rejection_stage: str | None = None
        rejection_reason: str | None = None
        offer_ext_date: date | None = None
        offer_resp_date: date | None = None
        offer_accepted: bool | None = None
        hire_date: date | None = None
        first_int_days: float | None = None
        time_to_assess_days: float | None = None
        int_to_offer_days: float | None = None
        offer_to_acc_days: float | None = None
        total_tth_days: float | None = None

        tech_date_ref: date | None = None
        offer_date_ref: date | None = None
        is_qualified = False
        has_data_warning = False

        for st_idx, st_name in enumerate(RECRUITMENT_STAGES):
            st_order = st_idx + 1
            current_stage = st_name

            # Realistic stage durations; Engineering Technical Interview has intentional bottleneck
            if st_name == "Applied":
                dur = max(0.5, float(np_rng.gamma(2.0, 1.1)))
            elif st_name == "Resume Screening":
                dur = max(1.0, float(np_rng.gamma(2.4, 1.7)))
            elif st_name == "Assessment":
                dur = max(1.0, float(np_rng.gamma(2.5, 2.0)))
            elif st_name == "Technical Interview":
                scale = 4.6 if job["department"] == "Engineering" else 2.8
                dur = max(1.5, float(np_rng.gamma(2.6, scale)))
            elif st_name == "HR Interview":
                dur = max(1.0, float(np_rng.gamma(2.2, 2.1)))
            elif st_name == "Offer Extended":
                dur = max(1.0, float(np_rng.gamma(2.1, 2.3)))
            else:
                dur = 0.0

            dur = round(min(dur, 42.0), 1)
            entered_dt = cursor_dt
            exit_dt = entered_dt + timedelta(days=dur)

            if st_order >= 2:
                is_qualified = True

            # Record Assessment when entering stage 3
            if st_name == "Assessment":
                ass_assigned = entered_dt.date()
                completed = rng.random() < 0.89
                ass_code = f"ASM-{assessment_seq:06d}"
                assessment_seq += 1
                if completed:
                    raw_score = float(np.clip(38 + latent_fit * 52 + np_rng.normal(0, 9.5), 18, 99))
                    score_val = round(raw_score, 1)
                    is_flagged = False
                    # Inject 14 intentional out-of-range flagged scores for DQ analytics
                    if assessment_seq <= 15 and rng.random() < 0.9:
                        score_val = round(rng.choice([108.5, 120.0, -5.0, 114.0]), 1)
                        is_flagged = True
                        has_data_warning = True
                    passed_ass = (score_val >= 62) if not is_flagged else None
                    comp_date = min(today, (entered_dt + timedelta(days=max(1, dur * 0.7))).date())
                    time_to_assess_days = round(max(0.5, (comp_date - app_date).days), 1)
                    assessments_params.append(
                        {
                            "code": ass_code,
                            "app_code": app_code,
                            "atype": ASSESSMENT_TYPES_BY_DEPT[job["department"]],
                            "assigned": ass_assigned,
                            "completed": comp_date,
                            "cstatus": "Completed",
                            "score": score_val,
                            "passed": passed_ass,
                            "flagged": is_flagged,
                            "batch_id": batch_id,
                        }
                    )
                else:
                    cstatus = rng.choice(["Pending", "Expired"]) if is_recent_pipeline else "Expired"
                    assessments_params.append(
                        {
                            "code": ass_code,
                            "app_code": app_code,
                            "atype": ASSESSMENT_TYPES_BY_DEPT[job["department"]],
                            "assigned": ass_assigned,
                            "completed": None,
                            "cstatus": cstatus,
                            "score": None,
                            "passed": None,
                            "flagged": False,
                            "batch_id": batch_id,
                        }
                    )

            # Record Interviews when entering Technical / HR Interview stages
            if st_name in ("Technical Interview", "HR Interview"):
                if st_name == "Technical Interview":
                    tech_date_ref = entered_dt.date()
                    first_int_days = round(max(1.0, (entered_dt.date() - app_date).days), 1)

                int_code = f"INT-{interview_seq:06d}"
                interview_seq += 1
                sched_date = min(today, entered_dt.date())
                comp_date = min(today, exit_dt.date()) if exit_dt.date() <= today else None
                istatus = (
                    "Completed" if (not is_recent_pipeline and rng.random() < 0.94)
                    else ("Scheduled" if is_recent_pipeline else rng.choice(["No Show", "Cancelled"]))
                )
                rating = round(float(np.clip(1.6 + latent_fit * 3.1 + np_rng.normal(0, 0.45), 1.0, 5.0)), 2) if istatus == "Completed" else None
                interviews_params.append(
                    {
                        "code": int_code,
                        "app_code": app_code,
                        "istage": st_name,
                        "sched": sched_date,
                        "completed": comp_date if istatus == "Completed" else None,
                        "interviewer": rng.choice(INTERVIEWERS),
                        "istatus": istatus,
                        "rating": rating,
                        "outcome_placeholder": None,
                        "latent_fit": float(latent_fit),
                        "batch_id": batch_id,
                    }
                )
                int_ref = interviews_params[-1]
            else:
                int_ref = None

            if st_name == "Hired":
                final_outcome = "Hired"
                app_status = "Hired"
                hire_date = min(today, entered_dt.date())
                offer_accepted = True
                total_tth_days = round(max(3.0, (hire_date - app_date).days), 1)
                reached_stages.append((st_name, st_order, entered_dt, entered_dt, "passed", 0.0))
                break

            if is_recent_pipeline and exit_dt.date() >= today:
                final_outcome = "In Pipeline"
                app_status = "Active"
                reached_stages.append((st_name, st_order, entered_dt, None, "in_progress", round(max(0.5, (today - entered_dt.date()).days), 1)))
                if int_ref and int_ref["istatus"] == "Scheduled":
                    int_ref["outcome_placeholder"] = "Pending"
                elif int_ref:
                    int_ref["outcome_placeholder"] = "On Hold"
                break

            base_p = stage_pass_probs[st_name]
            adj_p = base_p * (0.72 + 0.56 * float(latent_fit))
            if st_name == "Applied":
                adj_p *= (0.78 + 0.34 * qual_m)
            # Slightly higher rejection in Resume Screening for high-volume Job Portals
            if st_name == "Resume Screening" and source_name == "Job Portals":
                adj_p *= 0.84
            adj_p = max(0.18, min(0.94, adj_p))

            if st_name == "Offer Extended":
                offer_ext_date = min(today, entered_dt.date())
                offer_date_ref = offer_ext_date
                if tech_date_ref:
                    int_to_offer_days = round(max(1.0, (offer_ext_date - tech_date_ref).days), 1)
                offer_resp_date = min(today, exit_dt.date())
                offer_to_acc_days = round(max(0.5, (offer_resp_date - offer_ext_date).days), 1)

            if rng.random() < adj_p:
                reached_stages.append((st_name, st_order, entered_dt, min(exit_dt, datetime.now(timezone.utc)), "passed", dur))
                if int_ref:
                    int_ref["outcome_placeholder"] = "Pass"
                cursor_dt = exit_dt
            else:
                if st_name == "Offer Extended":
                    final_outcome = "Offer Declined"
                    app_status = "Offer Declined"
                    offer_accepted = False
                    st_out = "declined"
                    rejection_reason = "Accepted competing offer"
                elif rng.random() < 0.22 and st_order >= 2:
                    final_outcome = "Withdrawn"
                    app_status = "Withdrawn"
                    st_out = "withdrawn"
                    rejection_reason = "Candidate withdrew"
                else:
                    final_outcome = "Rejected"
                    app_status = "Rejected"
                    st_out = "rejected"
                    rejection_reason = rng.choice(REJECTION_REASONS)
                rejection_stage = st_name
                reached_stages.append((st_name, st_order, entered_dt, min(exit_dt, datetime.now(timezone.utc)), st_out, dur))
                if int_ref:
                    int_ref["outcome_placeholder"] = "Fail" if st_out == "rejected" else "On Hold"
                break

        # Build application row
        apps_params.append(
            {
                "app_code": app_code,
                "cand_id": cand_id,
                "job_id": job["job_id"],
                "source_id": source_id,
                "app_date": app_date,
                "stage": current_stage,
                "status": app_status,
                "qualified": is_qualified,
                "warning": has_data_warning,
                "batch_id": batch_id,
            }
        )
        for st_name, st_order, ent, ext, sout, dur in reached_stages:
            events_params.append(
                {
                    "app_code": app_code,
                    "stage_name": st_name,
                    "stage_order": st_order,
                    "entered_at": ent,
                    "exited_at": ext,
                    "stage_outcome": sout,
                    "duration_days": dur,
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
                "rej_stage": rejection_stage,
                "rej_reason": rejection_reason,
                "total_tth": total_tth_days,
                "t_first_int": first_int_days,
                "t_assess": time_to_assess_days,
                "int_to_offer": int_to_offer_days,
                "offer_to_acc": offer_to_acc_days,
            }
        )
        if len(sample_csv_rows) < 250:
            sample_csv_rows.append(
                {
                    "candidate_id": cand_code,
                    "full_name": cand_name,
                    "email": cand_email,
                    "job_id": job["job_code"],
                    "application_date": app_date.isoformat(),
                    "recruitment_source": source_name,
                    "experience_years": cand_exp,
                    "current_stage": current_stage,
                    "application_status": app_status,
                    "final_outcome": final_outcome,
                }
            )

    # Bulk insert applications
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
        r[0]: r[1]
        for r in conn.execute(text("SELECT application_code, application_id FROM applications")).all()
    }

    # Bulk insert stage events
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
            """
        ),
        events_params,
    )

    # Bulk insert assessments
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

    # Bulk insert interviews
    for iv in interviews_params:
        iv["app_id"] = app_id_map[iv.pop("app_code")]
        iv["outcome"] = iv.pop("outcome_placeholder") or "Pending"
        iv.pop("latent_fit", None)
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

    # Bulk insert hiring outcomes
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

    # 6. Log realistic data quality issues discovered during baseline seed cleaning (FR-02)
    dq_examples = [
        (104, "APP-000104", "application", "recruitment_source", "normalized_value", "corrected", "low", "linkedin", "LinkedIn", "Normalized lowercase source name 'linkedin' to canonical 'LinkedIn'."),
        (218, "APP-000218", "application", "recruitment_source", "normalized_value", "corrected", "low", "Employee Referral", "Employee Referrals", "Standardized singular referral source label."),
        (412, "CAND-00412", "application", "candidate_id,job_id,application_date", "duplicate", "deduplicated", "medium", "CAND-00412 / JOB-ENG-001", None, "Removed duplicate submission within same batch window."),
        (589, "CAND-00589", "application", "recruitment_source", "missing_value", "flagged", "medium", "NULL", None, "Missing recruitment source preserved as NULL and flagged for TA analyst review."),
        (731, "ASM-000002", "assessment", "assessment_score", "invalid_range", "flagged", "high", "120.0", None, "Assessment score exceeds valid 0-100 scale. Excluded from statistical averages."),
        (812, "ASM-000006", "assessment", "assessment_score", "invalid_range", "flagged", "high", "-5.0", None, "Negative assessment score detected outside 0-100 scale."),
        (960, "APP-000960", "candidate", "email", "invalid_format", "flagged", "medium", "r.sharma@invalid", None, "Email failed RFC syntax check; candidate record retained with warning."),
        (1142, "APP-001142", "application", "application_date", "normalized_value", "corrected", "low", "14/06/2026", "2026-06-14", "Converted DD/MM/YYYY date format to ISO 8601."),
        (1380, "APP-001380", "application", "current_stage", "status_inconsistency", "corrected", "medium", "Offer Extended", "Hired", "Final status marked Hired while stage lagged; aligned to Hired."),
        (1505, "CAND-01505", "application", "candidate_id,job_id,application_date", "duplicate", "deduplicated", "medium", "CAND-01505 / JOB-SLS-002", None, "Duplicate application detected from overlapping Job Portal export."),
        (1690, "APP-001690", "candidate", "experience_years", "invalid_range", "flagged", "medium", "62", None, "Experience years exceeded [0, 50] range; set to NULL pending verification."),
        (1920, "APP-001920", "application", "job_code", "missing_value", "rejected", "high", None, None, "Mandatory job_id missing; record quarantined without modifying core tables."),
    ]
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
        [
            {
                "batch_id": batch_id, "rn": r[0], "ref": r[1], "ent": r[2], "fld": r[3],
                "cat": r[4], "act": r[5], "sev": r[6], "raw": r[7], "clean": r[8], "desc": r[9],
            }
            for r in dq_examples
        ],
    )

    _generate_sample_csv(sample_csv_rows)

    summary = {
        "sources": len(source_rows),
        "jobs": len(job_records),
        "candidates": len(cand_params),
        "applications": len(apps_params),
        "stage_events": len(events_params),
        "assessments": len(assessments_params),
        "interviews": len(interviews_params),
        "outcomes": len(outcomes_params),
    }
    logger.info("Seed completed: %s", summary)
    return summary

