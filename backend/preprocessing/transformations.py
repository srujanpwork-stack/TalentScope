"""Reusable analytical transformation helpers."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

STAGE_ORDER: dict[str, int] = {
    "Applied": 1,
    "Resume Screening": 2,
    "Assessment": 3,
    "Technical Interview": 4,
    "HR Interview": 5,
    "Offer Extended": 6,
    "Hired": 7,
}


def compute_previous_period(
    start_date: date | None,
    end_date: date | None,
    fallback_days: int = 90,
) -> tuple[date, date, date, date]:
    """Return (current_start, current_end, prev_start, prev_end)."""
    today = end_date or date.today()
    cur_start = start_date or (today - timedelta(days=fallback_days - 1))
    span_days = max(1, (today - cur_start).days + 1)
    prev_end = cur_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)
    return cur_start, today, prev_start, prev_end


def pct_change(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None:
        return None
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / abs(previous)) * 100.0, 1)


def safe_rate(numerator: int | float, denominator: int | float) -> float:
    if not denominator:
        return 0.0
    return round((float(numerator) / float(denominator)) * 100.0, 1)


def build_filter_clauses(
    filters: dict[str, Any],
    *,
    app_alias: str = "a",
    job_alias: str = "j",
    source_alias: str = "rs",
    outcome_alias: str = "o",
) -> tuple[str, dict[str, Any]]:
    """Build parameterized SQL WHERE clauses from shared dashboard filters."""
    clauses: list[str] = ["1=1"]
    params: dict[str, Any] = {}

    if filters.get("start_date"):
        clauses.append(f"{app_alias}.application_date >= :start_date")
        params["start_date"] = filters["start_date"]
    if filters.get("end_date"):
        clauses.append(f"{app_alias}.application_date <= :end_date")
        params["end_date"] = filters["end_date"]
    if filters.get("department") and filters["department"] != "all":
        clauses.append(f"{job_alias}.department = :department")
        params["department"] = filters["department"]
    if filters.get("job_id") and filters["job_id"] != "all":
        clauses.append(f"{job_alias}.job_code = :job_code")
        params["job_code"] = filters["job_id"]
    if filters.get("source") and filters["source"] != "all":
        clauses.append(f"{source_alias}.source_name = :source_name")
        params["source_name"] = filters["source"]
    if filters.get("stage") and filters["stage"] != "all":
        clauses.append(f"{app_alias}.current_stage = :stage")
        params["stage"] = filters["stage"]
    if filters.get("outcome") and filters["outcome"] != "all":
        clauses.append(f"{outcome_alias}.final_outcome = :outcome")
        params["outcome"] = filters["outcome"]

    return " AND ".join(clauses), params

