"""Cohort-consistent 7-stage recruitment funnel analysis (FR-05)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text

from database.connection import get_engine
from preprocessing.cleaning import RECRUITMENT_STAGES
from preprocessing.transformations import build_filter_clauses, safe_rate


def get_funnel_analysis(filters: dict[str, Any]) -> dict[str, Any]:
    where_sql, params = build_filter_clauses(filters)

    # Determine which canonical stages actually exist in the active dataset (independent of narrow UI filters)
    # so datasets that omit stages like Assessment or HR Interview never produce bogus 100% drop-offs.
    dataset_stages_query = text(
        """
        SELECT DISTINCT stage_name
        FROM application_stage_events
        """
    )

    stage_query = text(
        f"""
        WITH cohort AS (
            SELECT a.application_id
            FROM applications a
            JOIN job_openings j ON j.job_id = a.job_id
            LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
            LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
            WHERE {where_sql}
        )
        SELECT
            e.stage_order,
            e.stage_name,
            COUNT(DISTINCT e.application_id)::int AS reached,
            COUNT(DISTINCT e.application_id) FILTER (WHERE e.stage_outcome = 'passed')::int AS passed,
            COUNT(DISTINCT e.application_id) FILTER (WHERE e.stage_outcome IN ('rejected', 'withdrawn', 'declined'))::int AS dropped,
            COUNT(DISTINCT e.application_id) FILTER (WHERE e.stage_outcome = 'in_progress')::int AS active_in_stage,
            COALESCE(ROUND(AVG(e.duration_days)::numeric, 1), 0)::float AS avg_duration_days,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY e.duration_days))::numeric, 1), 0)::float AS median_duration_days
        FROM application_stage_events e
        JOIN cohort c ON c.application_id = e.application_id
        GROUP BY e.stage_order, e.stage_name
        ORDER BY e.stage_order
        """
    )

    by_job_query = text(
        f"""
        WITH cohort AS (
            SELECT a.application_id, j.job_code, j.title, j.department
            FROM applications a
            JOIN job_openings j ON j.job_id = a.job_id
            LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
            LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
            WHERE {where_sql}
        )
        SELECT
            c.job_code,
            c.title,
            c.department,
            COUNT(DISTINCT c.application_id)::int AS applied,
            COUNT(DISTINCT e.application_id) FILTER (WHERE e.stage_name = 'Resume Screening')::int AS screened,
            COUNT(DISTINCT e.application_id) FILTER (WHERE e.stage_name = 'Assessment')::int AS assessed,
            COUNT(DISTINCT e.application_id) FILTER (WHERE e.stage_name = 'Technical Interview')::int AS interviewed,
            COUNT(DISTINCT e.application_id) FILTER (WHERE e.stage_name = 'Offer Extended')::int AS offered,
            COUNT(DISTINCT e.application_id) FILTER (WHERE e.stage_name = 'Hired')::int AS hired
        FROM cohort c
        LEFT JOIN application_stage_events e ON e.application_id = c.application_id
        GROUP BY c.job_code, c.title, c.department
        HAVING COUNT(DISTINCT c.application_id) > 0
        ORDER BY applied DESC
        LIMIT 12
        """
    )

    with get_engine().connect() as conn:
        present_stage_set = {r[0] for r in conn.execute(dataset_stages_query).all()}
        raw_stages = {r["stage_name"]: dict(r) for r in conn.execute(stage_query, params).mappings().all()}
        job_rows = conn.execute(by_job_query, params).mappings().all()

    active_stage_names = [s for s in RECRUITMENT_STAGES if s in present_stage_set]
    if not active_stage_names:
        active_stage_names = list(RECRUITMENT_STAGES)
    skipped_stages = [s for s in RECRUITMENT_STAGES if s not in active_stage_names]
    has_hired_stage = "Hired" in active_stage_names

    stages: list[dict[str, Any]] = []
    first_stage_name = active_stage_names[0]
    cohort_total = raw_stages.get(first_stage_name, {}).get("reached", 0)
    prev_reached = cohort_total
    prev_stage_name = first_stage_name
    largest_dropoff: dict[str, Any] | None = None

    for idx, st_name in enumerate(active_stage_names):
        r = raw_stages.get(st_name, {})
        reached = int(r.get("reached", 0))
        dropped = int(r.get("dropped", 0))
        passed = int(r.get("passed", 0))
        active = int(r.get("active_in_stage", 0))

        if idx == 0:
            conversion_from_prev = 100.0
            dropoff_from_prev = 0.0
            dropped_count_step = 0
        elif prev_reached <= 0:
            conversion_from_prev = 0.0
            dropoff_from_prev = 0.0
            dropped_count_step = 0
        else:
            conversion_from_prev = safe_rate(reached, prev_reached)
            dropoff_from_prev = round(max(0.0, 100.0 - conversion_from_prev), 1)
            dropped_count_step = max(0, prev_reached - reached)

        conversion_from_top = safe_rate(reached, cohort_total)

        stage_item = {
            "stage_order": idx + 1,
            "stage_name": st_name,
            "reached": reached,
            "passed": passed,
            "dropped": dropped,
            "active_in_stage": active,
            "conversion_from_prev_pct": conversion_from_prev,
            "dropoff_from_prev_pct": dropoff_from_prev,
            "conversion_from_top_pct": conversion_from_top,
            "dropped_entering_stage": dropped_count_step,
            "avg_duration_days": float(r.get("avg_duration_days", 0.0)),
            "median_duration_days": float(r.get("median_duration_days", 0.0)),
        }
        stages.append(stage_item)

        if idx > 0 and prev_reached > 0:
            if largest_dropoff is None or dropoff_from_prev > largest_dropoff["dropoff_pct"]:
                largest_dropoff = {
                    "from_stage": prev_stage_name,
                    "to_stage": st_name,
                    "dropoff_pct": dropoff_from_prev,
                    "candidates_lost": dropped_count_step,
                }
        prev_reached = reached
        prev_stage_name = st_name

    job_comparison = [
        {
            "job_code": r["job_code"],
            "title": r["title"],
            "department": r["department"],
            "applied": r["applied"],
            "screened": r["screened"],
            "assessed": r["assessed"],
            "interviewed": r["interviewed"],
            "offered": r["offered"],
            "hired": r["hired"],
            "hire_rate_pct": safe_rate(r["hired"], r["applied"]),
            "interview_rate_pct": safe_rate(r["interviewed"], r["applied"]),
        }
        for r in job_rows
    ]

    overall_hire_rate = safe_rate(raw_stages.get("Hired", {}).get("reached", 0), cohort_total) if has_hired_stage else None

    skipped_note = (
        f" Stages not tracked in this dataset were excluded from conversion math: {', '.join(skipped_stages)}."
        if skipped_stages
        else ""
    )

    return {
        "cohort_definition": (
            f"Applications entering '{first_stage_name}' within selected filter criteria and reporting window; "
            f"computed across {len(active_stage_names)} tracked stage(s).{skipped_note}"
        ),
        "stage_count": len(active_stage_names),
        "active_stage_names": active_stage_names,
        "skipped_stages": skipped_stages,
        "has_hired_stage": has_hired_stage,
        "cohort_total": cohort_total,
        "overall_hire_rate_pct": overall_hire_rate if overall_hire_rate is not None else 0.0,
        "largest_dropoff": largest_dropoff,
        "stages": stages,
        "by_job": job_comparison,
    }

