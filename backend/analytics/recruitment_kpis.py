"""Primary Recruitment KPI computations with period comparisons (FR-04)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import text

from database.connection import get_engine
from preprocessing.transformations import build_filter_clauses, pct_change, safe_rate

KPI_DEFINITIONS: dict[str, str] = {
    "total_applications": "Total valid applications received matching active filters and reporting period.",
    "active_job_openings": "Number of job openings currently in 'open' status.",
    "candidates_in_pipeline": "Applications currently in 'Active' status progressing through hiring stages.",
    "interview_conversion_rate": "(Applications reaching Technical or HR Interview) / (Total Applications) × 100.",
    "selection_rate": "(Applications with final outcome 'Hired') / (Total Applications) × 100.",
    "offer_acceptance_rate": "(Accepted offers) / (Offers extended) × 100.",
    "avg_time_to_hire": "Mean calendar days from application date to hire date for hired candidates.",
    "candidate_dropoff_rate": "(Rejected + Withdrawn + Offer Declined) / (Total Applications) × 100.",
}


def _fetch_kpi_snapshot(filters: dict[str, Any]) -> dict[str, Any]:
    where_sql, params = build_filter_clauses(filters)
    query = text(
        f"""
        WITH filtered AS (
            SELECT
                a.application_id,
                a.application_status,
                o.final_outcome,
                o.offer_extended_date,
                o.offer_accepted,
                o.total_time_to_hire_days,
                EXISTS (
                    SELECT 1 FROM application_stage_events e
                    WHERE e.application_id = a.application_id
                      AND e.stage_name IN ('Technical Interview', 'HR Interview')
                ) AS was_interviewed
            FROM applications a
            JOIN job_openings j ON j.job_id = a.job_id
            LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
            LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
            WHERE {where_sql}
        )
        SELECT
            COUNT(*)::int AS total_applications,
            COUNT(*) FILTER (WHERE application_status = 'Active')::int AS candidates_in_pipeline,
            COUNT(*) FILTER (WHERE was_interviewed)::int AS interviewed_count,
            COUNT(*) FILTER (WHERE final_outcome = 'Hired')::int AS hired_count,
            COUNT(*) FILTER (WHERE offer_extended_date IS NOT NULL)::int AS offers_extended,
            COUNT(*) FILTER (WHERE offer_accepted = TRUE)::int AS offers_accepted,
            COUNT(*) FILTER (WHERE final_outcome IN ('Rejected', 'Withdrawn', 'Offer Declined'))::int AS dropped_count,
            COALESCE(ROUND(AVG(total_time_to_hire_days) FILTER (WHERE final_outcome = 'Hired')::numeric, 1), 0)::float AS avg_tth,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_time_to_hire_days) FILTER (WHERE final_outcome = 'Hired'))::numeric, 1), 0)::float AS median_tth
        FROM filtered
        """
    )
    with get_engine().connect() as conn:
        row = conn.execute(query, params).mappings().one()
        active_jobs_sql = "SELECT COUNT(*)::int FROM job_openings WHERE status = 'open'"
        active_jobs_params: dict[str, Any] = {}
        if filters.get("department") and filters["department"] != "all":
            active_jobs_sql += " AND department = :dept"
            active_jobs_params["dept"] = filters["department"]
        active_jobs = conn.execute(text(active_jobs_sql), active_jobs_params).scalar_one()

    total = row["total_applications"]
    return {
        "total_applications": total,
        "active_job_openings": active_jobs,
        "candidates_in_pipeline": row["candidates_in_pipeline"],
        "hired_count": row["hired_count"],
        "interviewed_count": row["interviewed_count"],
        "offers_extended": row["offers_extended"],
        "offers_accepted": row["offers_accepted"],
        "dropped_count": row["dropped_count"],
        "interview_conversion_rate": safe_rate(row["interviewed_count"], total),
        "selection_rate": safe_rate(row["hired_count"], total),
        "offer_acceptance_rate": safe_rate(row["offers_accepted"], row["offers_extended"]),
        "avg_time_to_hire": float(row["avg_tth"]),
        "median_time_to_hire": float(row["median_tth"]),
        "candidate_dropoff_rate": safe_rate(row["dropped_count"], total),
    }


def _build_prev_filters(filters: dict[str, Any]) -> tuple[dict[str, Any], str]:
    with get_engine().connect() as conn:
        bounds = conn.execute(
            text("SELECT MIN(application_date), MAX(application_date) FROM applications")
        ).one()
    min_dt, max_dt = bounds[0], bounds[1]
    if not max_dt:
        return dict(filters), "All time"

    raw_start = filters.get("start_date")
    raw_end = filters.get("end_date")
    end_dt = date.fromisoformat(raw_end) if isinstance(raw_end, str) else (raw_end or max_dt)
    start_dt = date.fromisoformat(raw_start) if isinstance(raw_start, str) else (raw_start or min_dt)
    if not start_dt or start_dt > end_dt:
        start_dt = end_dt - timedelta(days=89)

    span = max(1, (end_dt - start_dt).days + 1)
    prev_end = start_dt - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span - 1)
    prev_filters = dict(filters)
    prev_filters["start_date"] = prev_start.isoformat()
    prev_filters["end_date"] = prev_end.isoformat()
    label = f"{start_dt.strftime('%b %d, %Y')} – {end_dt.strftime('%b %d, %Y')}"
    return prev_filters, label


def get_overview_kpis(filters: dict[str, Any]) -> dict[str, Any]:
    current = _fetch_kpi_snapshot(filters)
    prev_filters, period_label = _build_prev_filters(filters)
    previous = _fetch_kpi_snapshot(prev_filters)

    has_prev = previous["total_applications"] > 0

    def card(key: str, label: str, val: float | int, prev_val: float | int, unit: str = "", higher_is_better: bool = True, subtitle: str = "") -> dict[str, Any]:
        delta = pct_change(float(val), float(prev_val)) if has_prev else None
        return {
            "key": key,
            "label": label,
            "value": val,
            "previous_value": prev_val if has_prev else None,
            "delta_pct": delta,
            "unit": unit,
            "higher_is_better": higher_is_better,
            "period_label": period_label,
            "definition": KPI_DEFINITIONS[key],
            "subtitle": subtitle,
        }

    kpis = [
        card(
            "total_applications", "Total Applications",
            current["total_applications"], previous["total_applications"],
            subtitle=f"{current['hired_count']:,} hired in period",
        ),
        card(
            "active_job_openings", "Active Openings",
            current["active_job_openings"], current["active_job_openings"],
            subtitle="Currently open requisitions",
        ),
        card(
            "candidates_in_pipeline", "Candidates in Pipeline",
            current["candidates_in_pipeline"], previous["candidates_in_pipeline"],
            subtitle="Active across 7 hiring stages",
        ),
        card(
            "interview_conversion_rate", "Interview Conversion",
            current["interview_conversion_rate"], previous["interview_conversion_rate"],
            unit="%", subtitle=f"{current['interviewed_count']:,} interviewed",
        ),
        card(
            "selection_rate", "Selection Rate",
            current["selection_rate"], previous["selection_rate"],
            unit="%", subtitle=f"{current['hired_count']:,} candidates hired",
        ),
        card(
            "offer_acceptance_rate", "Offer Acceptance",
            current["offer_acceptance_rate"], previous["offer_acceptance_rate"],
            unit="%", subtitle=f"{current['offers_accepted']:,} of {current['offers_extended']:,} offers",
        ),
        card(
            "avg_time_to_hire", "Avg Time to Hire",
            current["avg_time_to_hire"], previous["avg_time_to_hire"],
            unit="days", higher_is_better=False,
            subtitle=f"Median: {current['median_time_to_hire']} days",
        ),
        card(
            "candidate_dropoff_rate", "Drop-off Rate",
            current["candidate_dropoff_rate"], previous["candidate_dropoff_rate"],
            unit="%", higher_is_better=False,
            subtitle=f"{current['dropped_count']:,} rejected/withdrawn",
        ),
    ]

    return {
        "period_label": period_label,
        "has_comparison": has_prev,
        "summary": current,
        "kpis": kpis,
    }


def get_application_trends(filters: dict[str, Any], granularity: str = "month") -> list[dict[str, Any]]:
    trunc = "week" if granularity == "week" else "month"
    where_sql, params = build_filter_clauses(filters)
    query = text(
        f"""
        SELECT
            DATE_TRUNC('{trunc}', a.application_date)::date AS period_date,
            COUNT(*)::int AS applications,
            COUNT(*) FILTER (WHERE EXISTS (
                SELECT 1 FROM application_stage_events e
                WHERE e.application_id = a.application_id
                  AND e.stage_name IN ('Technical Interview', 'HR Interview')
            ))::int AS interviewed,
            COUNT(*) FILTER (WHERE o.final_outcome = 'Hired')::int AS hired,
            COUNT(*) FILTER (WHERE o.final_outcome IN ('Rejected', 'Withdrawn', 'Offer Declined'))::int AS dropped,
            COALESCE(ROUND(AVG(o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired')::numeric, 1), 0)::float AS avg_tth
        FROM applications a
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY 1
        """
    )
    with get_engine().connect() as conn:
        rows = conn.execute(query, params).mappings().all()
    return [
        {
            "period": r["period_date"].isoformat(),
            "label": r["period_date"].strftime("%b %d" if trunc == "week" else "%b %Y"),
            "applications": r["applications"],
            "interviewed": r["interviewed"],
            "hired": r["hired"],
            "dropped": r["dropped"],
            "avg_tth": float(r["avg_tth"]),
        }
        for r in rows
    ]


def get_applications_table(
    filters: dict[str, Any],
    search: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> dict[str, Any]:
    where_sql, params = build_filter_clauses(filters)
    if search:
        where_sql += (
            " AND (c.full_name ILIKE :search OR a.application_code ILIKE :search "
            "OR j.title ILIKE :search OR rs.source_name ILIKE :search)"
        )
        params["search"] = f"%{search.strip()}%"

    count_q = text(
        f"""
        SELECT COUNT(*)::int
        FROM applications a
        JOIN candidates c ON c.candidate_id = a.candidate_id
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
        """
    )
    rows_q = text(
        f"""
        SELECT
            a.application_code,
            c.candidate_code,
            c.full_name,
            c.experience_years::float AS experience_years,
            j.job_code,
            j.title AS job_title,
            j.department,
            COALESCE(rs.source_name, 'Unattributed') AS source_name,
            a.application_date,
            a.current_stage,
            a.application_status,
            COALESCE(o.final_outcome, 'In Pipeline') AS final_outcome,
            o.total_time_to_hire_days::float AS time_to_hire_days,
            ass.score::float AS assessment_score,
            ass.is_score_flagged,
            a.has_data_warning
        FROM applications a
        JOIN candidates c ON c.candidate_id = a.candidate_id
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        LEFT JOIN LATERAL (
            SELECT score, is_score_flagged
            FROM assessments
            WHERE application_id = a.application_id
            ORDER BY assigned_date DESC
            LIMIT 1
        ) ass ON TRUE
        WHERE {where_sql}
        ORDER BY a.application_date DESC, a.application_code DESC
        LIMIT :limit OFFSET :offset
        """
    )
    params_page = dict(params, limit=limit, offset=offset)
    with get_engine().connect() as conn:
        total = conn.execute(count_q, params).scalar_one()
        rows = conn.execute(rows_q, params_page).mappings().all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "rows": [
            {
                "application_code": r["application_code"],
                "candidate_code": r["candidate_code"],
                "full_name": r["full_name"],
                "experience_years": r["experience_years"],
                "job_code": r["job_code"],
                "job_title": r["job_title"],
                "department": r["department"],
                "source_name": r["source_name"],
                "application_date": r["application_date"].isoformat(),
                "current_stage": r["current_stage"],
                "application_status": r["application_status"],
                "final_outcome": r["final_outcome"],
                "time_to_hire_days": r["time_to_hire_days"],
                "assessment_score": r["assessment_score"],
                "is_score_flagged": bool(r["is_score_flagged"]),
                "has_data_warning": bool(r["has_data_warning"]),
            }
            for r in rows
        ],
    }


def get_filter_options() -> dict[str, Any]:
    with get_engine().connect() as conn:
        depts = [r[0] for r in conn.execute(text("SELECT DISTINCT department FROM job_openings ORDER BY 1")).all()]
        jobs = [
            {"job_code": r[0], "title": r[1], "department": r[2], "status": r[3]}
            for r in conn.execute(
                text("SELECT job_code, title, department, status FROM job_openings ORDER BY department, title")
            ).all()
        ]
        sources = [r[0] for r in conn.execute(text("SELECT source_name FROM recruitment_sources ORDER BY 1")).all()]
        present_stages = {r[0] for r in conn.execute(text("SELECT DISTINCT stage_name FROM application_stage_events")).all()}
        bounds = conn.execute(text("SELECT MIN(application_date), MAX(application_date) FROM applications")).one()
    canonical_stages = [
        "Applied",
        "Resume Screening",
        "Assessment",
        "Technical Interview",
        "HR Interview",
        "Offer Extended",
        "Hired",
    ]
    active_stages = [s for s in canonical_stages if s in present_stages] or canonical_stages
    return {
        "departments": depts,
        "jobs": jobs,
        "sources": sources,
        "stages": active_stages,
        "outcomes": ["Hired", "Rejected", "Withdrawn", "Offer Declined", "In Pipeline"],
        "min_date": bounds[0].isoformat() if bounds[0] else None,
        "max_date": bounds[1].isoformat() if bounds[1] else None,
    }

