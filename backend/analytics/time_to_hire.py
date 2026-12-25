"""Time-to-hire & stage delay bottleneck analysis (FR-08)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text

from database.connection import get_engine
from preprocessing.transformations import build_filter_clauses


def get_time_to_hire_analysis(filters: dict[str, Any]) -> dict[str, Any]:
    where_sql, params = build_filter_clauses(filters)

    milestones_q = text(
        f"""
        SELECT
            COALESCE(ROUND(AVG(o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired')::numeric, 1), 0)::float AS total_avg,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired'))::numeric, 1), 0)::float AS total_median,
            COALESCE(ROUND(AVG(o.time_to_assessment_days)::numeric, 1), 0)::float AS assess_avg,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY o.time_to_assessment_days))::numeric, 1), 0)::float AS assess_median,
            COALESCE(ROUND(AVG(o.time_to_first_interview_days)::numeric, 1), 0)::float AS first_int_avg,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY o.time_to_first_interview_days))::numeric, 1), 0)::float AS first_int_median,
            COALESCE(ROUND(AVG(o.interview_to_offer_days)::numeric, 1), 0)::float AS int_offer_avg,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY o.interview_to_offer_days))::numeric, 1), 0)::float AS int_offer_median,
            COALESCE(ROUND(AVG(o.offer_to_acceptance_days) FILTER (WHERE o.offer_accepted = TRUE)::numeric, 1), 0)::float AS offer_acc_avg,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY o.offer_to_acceptance_days) FILTER (WHERE o.offer_accepted = TRUE))::numeric, 1), 0)::float AS offer_acc_median,
            COUNT(*) FILTER (WHERE o.final_outcome = 'Hired')::int AS hired_sample
        FROM applications a
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
        """
    )

    stage_delays_q = text(
        f"""
        SELECT
            e.stage_order,
            e.stage_name,
            COUNT(*)::int AS sample_size,
            COALESCE(ROUND(AVG(e.duration_days)::numeric, 1), 0)::float AS avg_days,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY e.duration_days))::numeric, 1), 0)::float AS median_days,
            COALESCE(ROUND((PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY e.duration_days))::numeric, 1), 0)::float AS p90_days
        FROM application_stage_events e
        JOIN applications a ON a.application_id = e.application_id
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
          AND e.stage_name <> 'Hired'
          AND e.duration_days IS NOT NULL
        GROUP BY e.stage_order, e.stage_name
        ORDER BY e.stage_order
        """
    )

    by_job_q = text(
        f"""
        SELECT
            j.job_code,
            j.title,
            j.department,
            COUNT(*) FILTER (WHERE o.final_outcome = 'Hired')::int AS hired_count,
            COALESCE(ROUND(AVG(o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired')::numeric, 1), 0)::float AS avg_days,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired'))::numeric, 1), 0)::float AS median_days
        FROM applications a
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
        GROUP BY j.job_code, j.title, j.department
        HAVING COUNT(*) FILTER (WHERE o.final_outcome = 'Hired') >= 3
        ORDER BY avg_days DESC
        LIMIT 12
        """
    )

    by_channel_q = text(
        f"""
        SELECT
            COALESCE(rs.source_name, 'Unattributed') AS source_name,
            COUNT(*) FILTER (WHERE o.final_outcome = 'Hired')::int AS hired_count,
            COALESCE(ROUND(AVG(o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired')::numeric, 1), 0)::float AS avg_days,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired'))::numeric, 1), 0)::float AS median_days
        FROM applications a
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
        GROUP BY 1
        HAVING COUNT(*) FILTER (WHERE o.final_outcome = 'Hired') >= 2
        ORDER BY avg_days ASC
        """
    )

    trend_q = text(
        f"""
        SELECT
            DATE_TRUNC('month', a.application_date)::date AS period_date,
            COALESCE(ROUND(AVG(o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired')::numeric, 1), 0)::float AS avg_days,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired'))::numeric, 1), 0)::float AS median_days
        FROM applications a
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
          AND o.final_outcome = 'Hired'
        GROUP BY 1
        ORDER BY 1
        """
    )

    with get_engine().connect() as conn:
        m = dict(conn.execute(milestones_q, params).mappings().one())
        stage_rows = conn.execute(stage_delays_q, params).mappings().all()
        job_rows = conn.execute(by_job_q, params).mappings().all()
        ch_rows = conn.execute(by_channel_q, params).mappings().all()
        trend_rows = conn.execute(trend_q, params).mappings().all()

    milestones = [
        {"label": "Application → Assessment", "avg_days": float(m["assess_avg"]), "median_days": float(m["assess_median"])},
        {"label": "Application → 1st Interview", "avg_days": float(m["first_int_avg"]), "median_days": float(m["first_int_median"])},
        {"label": "Interview → Offer", "avg_days": float(m["int_offer_avg"]), "median_days": float(m["int_offer_median"])},
        {"label": "Offer → Acceptance", "avg_days": float(m["offer_acc_avg"]), "median_days": float(m["offer_acc_median"])},
        {"label": "Total Time to Hire", "avg_days": float(m["total_avg"]), "median_days": float(m["total_median"])},
    ]

    slowest_stage = max(stage_rows, key=lambda r: float(r["median_days"]), default=None)

    return {
        "hired_sample": m["hired_sample"],
        "avg_total_days": float(m["total_avg"]),
        "median_total_days": float(m["total_median"]),
        "slowest_stage": slowest_stage["stage_name"] if slowest_stage else None,
        "milestones": milestones,
        "stage_delays": [dict(r) for r in stage_rows],
        "by_job": [dict(r) for r in job_rows],
        "by_channel": [dict(r) for r in ch_rows],
        "trend": [
            {
                "period": r["period_date"].isoformat(),
                "label": r["period_date"].strftime("%b %Y"),
                "avg_days": float(r["avg_days"]),
                "median_days": float(r["median_days"]),
            }
            for r in trend_rows
        ],
    }

