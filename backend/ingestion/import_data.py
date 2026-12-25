"""Data ingestion orchestrator (FR-01, FR-02, FR-11).

Preserves raw uploads separately, enforces SHA-256 duplicate batch prevention,
executes cleaning & validation with full audit logging, and updates PostgreSQL atomically.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from database.connection import get_connection
from ingestion.file_validator import FileValidationError, validate_and_load_file
from preprocessing.cleaning import RECRUITMENT_STAGES, clean_applications_dataframe
from preprocessing.transformations import STAGE_ORDER
from preprocessing.validation import (
    compute_quality_score,
    serialize_value,
    validate_cleaned_records,
)


def _get_raw_dir() -> Path:
    base = Path(os.getenv("DATA_DIR", "/app/data"))
    raw_dir = base / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    return raw_dir


def _safe_filename(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._\-]", "_", name)


def _ingest_with_conn(
    conn: Connection,
    file_name: str,
    content: bytes,
    dataset_type: str = "applications",
    imported_by: str = "analyst",
    allow_duplicate_hash: bool = False,
) -> dict[str, Any]:
    validated = validate_and_load_file(file_name, content)

    # Check duplicate ingestion using SHA-256 file hash (FR-11)
    if not allow_duplicate_hash:
        existing = conn.execute(
            text("SELECT batch_id, file_name, created_at FROM import_batches WHERE file_hash = :fh"),
            {"fh": validated.file_hash},
        ).mappings().first()
        if existing:
            return {
                "batch_id": str(existing["batch_id"]),
                "status": "duplicate_skipped",
                "file_name": validated.file_name,
                "message": (
                    f"Identical file hash already imported in batch {existing['batch_id']} "
                    f"({existing['file_name']}). Duplicate ingestion prevented."
                ),
                "total_rows": 0,
                "valid_rows": 0,
                "corrected_rows": 0,
                "flagged_rows": 0,
                "rejected_rows": 0,
                "duplicate_rows": len(validated.dataframe),
                "quality_score": None,
                "columns_detected": validated.columns,
            }

    # Save raw file artifact separately from processed data
    raw_dir = _get_raw_dir()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    raw_path = raw_dir / f"{stamp}_{validated.file_hash[:8]}_{_safe_filename(validated.file_name)}"
    raw_path.write_bytes(content)

    # Create import batch record
    batch_id = conn.execute(
        text(
            """
            INSERT INTO import_batches (
                file_name, file_type, file_hash, dataset_type, status,
                total_rows, raw_file_path, columns_detected, imported_by
            )
            VALUES (
                :file_name, :file_type, :file_hash, :dataset_type, 'processing',
                :total_rows, :raw_file_path, CAST(:columns_detected AS jsonb), :imported_by
            )
            RETURNING batch_id
            """
        ),
        {
            "file_name": validated.file_name,
            "file_type": validated.file_type,
            "file_hash": validated.file_hash,
            "dataset_type": dataset_type,
            "total_rows": len(validated.dataframe),
            "raw_file_path": str(raw_path),
            "columns_detected": json.dumps(validated.columns),
            "imported_by": imported_by,
        },
    ).scalar_one()

    # Run cleaning & validation
    clean_result = clean_applications_dataframe(validated.dataframe)
    known_jobs = {
        r[0] for r in conn.execute(text("SELECT job_code FROM job_openings")).all()
    }
    final_df, extra_issues = validate_cleaned_records(clean_result.cleaned_df, known_jobs)
    all_issues = clean_result.issues + extra_issues

    # Persist raw rows separately in raw_import_records
    raw_payloads = []
    for idx, row in validated.dataframe.iterrows():
        row_num = int(idx) + 1
        payload = {str(k): serialize_value(v) for k, v in row.items()}
        raw_payloads.append(
            {
                "batch_id": batch_id,
                "row_number": row_num,
                "raw_payload": json.dumps(payload),
                "processing_status": clean_result.row_statuses.get(row_num, "accepted"),
            }
        )
    if raw_payloads:
        conn.execute(
            text(
                """
                INSERT INTO raw_import_records (batch_id, row_number, raw_payload, processing_status)
                VALUES (:batch_id, :row_number, CAST(:raw_payload AS jsonb), :processing_status)
                """
            ),
            raw_payloads,
        )

    # Persist data quality issues
    if all_issues:
        conn.execute(
            text(
                """
                INSERT INTO data_quality_issues (
                    batch_id, row_number, record_ref, entity_type, field_name,
                    issue_category, action_taken, severity, raw_value, cleaned_value, description
                )
                VALUES (
                    :batch_id, :row_number, :record_ref, :entity_type, :field_name,
                    :issue_category, :action_taken, :severity, :raw_value, :cleaned_value, :description
                )
                """
            ),
            [
                {
                    "batch_id": batch_id,
                    "row_number": issue.row_number,
                    "record_ref": issue.record_ref,
                    "entity_type": issue.entity_type,
                    "field_name": issue.field_name,
                    "issue_category": issue.issue_category,
                    "action_taken": issue.action_taken,
                    "severity": issue.severity,
                    "raw_value": issue.raw_value,
                    "cleaned_value": issue.cleaned_value,
                    "description": issue.description,
                }
                for issue in all_issues
            ],
        )

    # Preload sources and jobs maps
    source_map = {
        r[1]: r[0] for r in conn.execute(text("SELECT source_id, source_name FROM recruitment_sources")).all()
    }
    job_map = {
        r[1]: r[0] for r in conn.execute(text("SELECT job_id, job_code FROM job_openings")).all()
    }

    inserted_apps = 0
    for _, row in final_df.iterrows():
        job_code = str(row["job_code"])
        if job_code not in job_map:
            new_job_id = conn.execute(
                text(
                    """
                    INSERT INTO job_openings (job_code, title, department, location, status, opened_date)
                    VALUES (:code, :title, 'General', 'Remote', 'open', :opened)
                    ON CONFLICT (job_code) DO UPDATE SET updated_at = NOW()
                    RETURNING job_id
                    """
                ),
                {
                    "code": job_code,
                    "title": f"Imported Role ({job_code})",
                    "opened": row["application_date"],
                },
            ).scalar_one()
            job_map[job_code] = new_job_id

        source_name = row.get("recruitment_source")
        source_id = None
        if source_name:
            if source_name not in source_map:
                src_code = re.sub(r"[^A-Z0-9]+", "_", source_name.upper()).strip("_")[:32]
                new_src_id = conn.execute(
                    text(
                        """
                        INSERT INTO recruitment_sources (source_code, source_name, source_category)
                        VALUES (:code, :name, 'Imported')
                        ON CONFLICT (source_name) DO UPDATE SET source_name = EXCLUDED.source_name
                        RETURNING source_id
                        """
                    ),
                    {"code": src_code, "name": source_name},
                ).scalar_one()
                source_map[source_name] = new_src_id
            source_id = source_map[source_name]

        candidate_id = conn.execute(
            text(
                """
                INSERT INTO candidates (
                    candidate_code, full_name, email, experience_years, is_synthetic, batch_id
                )
                VALUES (:code, :name, :email, :exp, FALSE, :batch_id)
                ON CONFLICT (candidate_code) DO UPDATE SET
                    full_name = COALESCE(EXCLUDED.full_name, candidates.full_name),
                    email = COALESCE(EXCLUDED.email, candidates.email),
                    experience_years = COALESCE(EXCLUDED.experience_years, candidates.experience_years),
                    updated_at = NOW()
                RETURNING candidate_id
                """
            ),
            {
                "code": row["candidate_code"],
                "name": row["full_name"],
                "email": row.get("email"),
                "exp": row.get("experience_years"),
                "batch_id": batch_id,
            },
        ).scalar_one()

        app_status = str(row["application_status"])
        stage = str(row["current_stage"])
        is_qualified = STAGE_ORDER.get(stage, 1) >= 2

        app_id = conn.execute(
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
                ON CONFLICT (application_code) DO NOTHING
                RETURNING application_id
                """
            ),
            {
                "app_code": row["application_code"],
                "cand_id": candidate_id,
                "job_id": job_map[job_code],
                "source_id": source_id,
                "app_date": row["application_date"],
                "stage": stage,
                "status": app_status,
                "qualified": is_qualified,
                "warning": bool(row.get("has_data_warning", False)),
                "batch_id": batch_id,
            },
        ).scalar_one_or_none()

        if app_id is None:
            continue

        inserted_apps += 1

        # Create stage events up to current stage
        target_order = STAGE_ORDER.get(stage, 1)
        for st_name in RECRUITMENT_STAGES[:target_order]:
            st_order = STAGE_ORDER[st_name]
            if st_order < target_order:
                st_outcome = "passed"
            elif app_status == "Hired":
                st_outcome = "passed"
            elif app_status == "Rejected":
                st_outcome = "rejected"
            elif app_status == "Withdrawn":
                st_outcome = "withdrawn"
            elif app_status == "Offer Declined":
                st_outcome = "declined"
            else:
                st_outcome = "in_progress"
            conn.execute(
                text(
                    """
                    INSERT INTO application_stage_events (
                        application_id, stage_name, stage_order, entered_at, stage_outcome
                    )
                    VALUES (:app_id, :stage_name, :stage_order, :entered_at, :stage_outcome)
                    ON CONFLICT (application_id, stage_name) DO NOTHING
                    """
                ),
                {
                    "app_id": app_id,
                    "stage_name": st_name,
                    "stage_order": st_order,
                    "entered_at": datetime.combine(row["application_date"], datetime.min.time(), tzinfo=timezone.utc),
                    "stage_outcome": st_outcome,
                },
            )

        # Insert assessment if provided (preserving flagged out-of-range scores clearly)
        if row.get("assessment_score") is not None or row.get("score_flagged"):
            score_val = row.get("raw_assessment_score") if row.get("score_flagged") else row.get("assessment_score")
            conn.execute(
                text(
                    """
                    INSERT INTO assessments (
                        assessment_code, application_id, assessment_type, assigned_date,
                        completed_date, completion_status, score, passed, is_score_flagged, batch_id
                    )
                    VALUES (
                        :code, :app_id, 'General Aptitude & Role Test', :assigned,
                        :completed, 'Completed', :score, :passed, :flagged, :batch_id
                    )
                    ON CONFLICT (assessment_code) DO NOTHING
                    """
                ),
                {
                    "code": f"ASM-{row['application_code']}",
                    "app_id": app_id,
                    "assigned": row["application_date"],
                    "completed": row["application_date"],
                    "score": score_val,
                    "passed": (score_val >= 65) if (score_val is not None and not row.get("score_flagged")) else None,
                    "flagged": bool(row.get("score_flagged")),
                    "batch_id": batch_id,
                },
            )

        final_outcome = str(row.get("final_outcome") or ("In Pipeline" if app_status == "Active" else app_status))
        if final_outcome not in {"Hired", "Rejected", "Withdrawn", "Offer Declined", "In Pipeline"}:
            final_outcome = "In Pipeline"
        conn.execute(
            text(
                """
                INSERT INTO hiring_outcomes (application_id, final_outcome, offer_accepted)
                VALUES (:app_id, :outcome, :accepted)
                ON CONFLICT (application_id) DO NOTHING
                """
            ),
            {
                "app_id": app_id,
                "outcome": final_outcome,
                "accepted": True if final_outcome == "Hired" else (False if final_outcome == "Offer Declined" else None),
            },
        )

    total_rows = len(validated.dataframe)
    extra_rejected = sum(1 for i in extra_issues if i.action_taken == "rejected")
    rejected_total = clean_result.rejected_count + extra_rejected
    quality_score = compute_quality_score(
        total_rows=total_rows,
        duplicate_rows=clean_result.duplicate_count,
        rejected_rows=rejected_total,
        flagged_rows=clean_result.flagged_count,
        corrected_rows=clean_result.corrected_count,
    )
    batch_status = "completed_with_warnings" if (all_issues) else "completed"
    summary_notes = (
        f"Processed {total_rows} rows: {inserted_apps} inserted, "
        f"{clean_result.corrected_count} corrected, {clean_result.flagged_count} flagged, "
        f"{clean_result.duplicate_count} deduplicated, {rejected_total} rejected."
    )

    conn.execute(
        text(
            """
            UPDATE import_batches
            SET status = :status,
                valid_rows = :valid_rows,
                corrected_rows = :corrected_rows,
                flagged_rows = :flagged_rows,
                rejected_rows = :rejected_rows,
                duplicate_rows = :duplicate_rows,
                quality_score = :quality_score,
                summary_notes = :summary_notes,
                completed_at = NOW()
            WHERE batch_id = :batch_id
            """
        ),
        {
            "status": batch_status,
            "valid_rows": inserted_apps,
            "corrected_rows": clean_result.corrected_count,
            "flagged_rows": clean_result.flagged_count,
            "rejected_rows": rejected_total,
            "duplicate_rows": clean_result.duplicate_count,
            "quality_score": quality_score,
            "summary_notes": summary_notes,
            "batch_id": batch_id,
        },
    )

    return {
        "batch_id": str(batch_id),
        "status": batch_status,
        "file_name": validated.file_name,
        "message": summary_notes,
        "total_rows": total_rows,
        "valid_rows": inserted_apps,
        "corrected_rows": clean_result.corrected_count,
        "flagged_rows": clean_result.flagged_count,
        "rejected_rows": rejected_total,
        "duplicate_rows": clean_result.duplicate_count,
        "quality_score": quality_score,
        "columns_detected": validated.columns,
        "issues_logged": len(all_issues),
    }


def ingest_file_bytes(
    file_name: str,
    content: bytes,
    dataset_type: str = "applications",
    imported_by: str = "analyst",
) -> dict[str, Any]:
    with get_connection() as conn:
        return _ingest_with_conn(conn, file_name, content, dataset_type, imported_by)


__all__ = ["ingest_file_bytes", "FileValidationError"]

