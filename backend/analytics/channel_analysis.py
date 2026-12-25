"""Recruitment channel effectiveness & cost-per-hire analysis (FR-06)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text

from database.connection import get_engine
from preprocessing.transformations import build_filter_clauses, safe_rate


def get_channel_analysis(filters: dict[str, Any]) -> dict[str, Any]:
    where_sql, params = build_filter_clauses(filters)

    query = text(
        f"""
        SELECT
            COALESCE(rs.source_name, 'Unattributed') AS source_name,
            COALESCE(rs.source_category, 'Unknown') AS source_category,
            MAX(rs.cost_per_hire_estimate)::float AS cost_per_hire_estimate,
            COUNT(a.application_id)::int AS total_applications,
            COUNT(*) FILTER (WHERE a.is_qualified)::int AS qualified_applications,
            COUNT(*) FILTER (WHERE EXISTS (
                SELECT 1 FROM application_stage_events e
                WHERE e.application_id = a.application_id
                  AND e.stage_name IN ('Technical Interview', 'HR Interview')
            ))::int AS interviewed_count,
            COUNT(*) FILTER (WHERE o.offer_extended_date IS NOT NULL)::int AS offers_extended,
            COUNT(*) FILTER (WHERE o.final_outcome = 'Hired')::int AS hired_count,
            COALESCE(ROUND(AVG(o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired')::numeric, 1), 0)::float AS avg_time_to_hire_days
        FROM applications a
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
        GROUP BY 1, 2
        ORDER BY total_applications DESC
        """
    )

    with get_engine().connect() as conn:
        rows = conn.execute(query, params).mappings().all()

    channels: list[dict[str, Any]] = []
    avg_hire_rate = 0.0
    total_apps_all = sum(r["total_applications"] for r in rows)
    total_hired_all = sum(r["hired_count"] for r in rows)
    if total_apps_all:
        avg_hire_rate = (total_hired_all / total_apps_all) * 100.0

    for r in rows:
        total_apps = r["total_applications"]
        hired = r["hired_count"]
        hire_rate = safe_rate(hired, total_apps)
        qual_rate = safe_rate(r["qualified_applications"], total_apps)
        int_rate = safe_rate(r["interviewed_count"], total_apps)
        offer_rate = safe_rate(r["offers_extended"], total_apps)
        high_vol_low_conv = (total_apps >= (total_apps_all / max(1, len(rows)))) and (hire_rate < avg_hire_rate * 0.8)

        channels.append(
            {
                "source_name": r["source_name"],
                "source_category": r["source_category"],
                "total_applications": total_apps,
                "qualified_applications": r["qualified_applications"],
                "qualified_rate_pct": qual_rate,
                "interviewed_count": r["interviewed_count"],
                "interview_conversion_pct": int_rate,
                "offers_extended": r["offers_extended"],
                "selection_rate_pct": offer_rate,
                "hired_count": hired,
                "hiring_conversion_pct": hire_rate,
                "avg_time_to_hire_days": float(r["avg_time_to_hire_days"]),
                "cost_per_hire_usd": float(r["cost_per_hire_estimate"]) if r["cost_per_hire_estimate"] is not None else None,
                "high_volume_low_conversion": high_vol_low_conv,
            }
        )

    best_channel = max(channels, key=lambda c: c["hiring_conversion_pct"], default=None)
    watch_channels = [c["source_name"] for c in channels if c["high_volume_low_conversion"]]

    return {
        "total_applications": total_apps_all,
        "total_hired": total_hired_all,
        "benchmark_hire_rate_pct": round(avg_hire_rate, 2),
        "top_converting_channel": best_channel["source_name"] if best_channel else None,
        "high_volume_low_conversion_channels": watch_channels,
        "channels": channels,
    }

