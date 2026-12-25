"""Cohort-consistent 7-stage recruitment funnel analysis (FR-05)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text

from database.connection import get_engine
from preprocessing.cleaning import RECRUITMENT_STAGES
from preprocessing.transformations import build_filter_clauses, safe_rate


def get_funnel_analysis(filters: dict[str, Any]) -> dict[str, Any]:
    where_sql, params = build_filter_clauses(filters)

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
        raw_stages = {r["stage_name"]: dict(r) for r in conn.execute(stage_query, params).mappings().all()}
        job_rows = conn.execute(by_job_query, params).mappings().all()

    stages: list[dict[str, Any]] = []
    cohort_total = raw_stages.get("Applied", {}).get("reached", 0)
    prev_reached = cohort_total
    largest_dropoff: dict[str, Any] | None = None

    for idx, st_name in enumerate(RECRUITMENT_STAGES):
        r = raw_stages.get(st_name, {})
        reached = int(r.get("reached", 0))
        dropped = int(r.get("dropped", 0))
        passed = int(r.get("passed", 0))
        active = int(r.get("active_in_stage", 0))

        conversion_from_prev = 100.0 if idx == 0 else safe_rate(reached, prev_reached)
        dropoff_from_prev = 0.0 if idx == 0 else round(max(0.0, 100.0 - conversion_from_prev), 1)
        conversion_from_top = safe_rate(reached, cohort_total)
        dropped_count_step = max(0, prev_reached - reached) if idx > 0 else 0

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
                    "from_stage": RECRUITMENT_STAGES[idx - 1],
                    "to_stage": st_name,
                    "dropoff_pct": dropoff_from_prev,
                    "candidates_lost": dropped_count_step,
                }
        prev_reached = reached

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

    return {
        "cohort_definition": "Applications entering 'Applied' stage within selected filter criteria and reporting window; stage counts represent distinct applications reaching each stage.",
        "cohort_total": cohort_total,
        "overall_hire_rate_pct": safe_rate(stages[-1]["reached"] if stages else 0, cohort_total),
        "largest_dropoff": largest_dropoff,
        "stages": stages,
        "by_job": job_comparison,
    }

