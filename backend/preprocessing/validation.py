"""Field-level and referential validation helpers (FR-02)."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from preprocessing.cleaning import CleaningIssue

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
CODE_REGEX = re.compile(r"^[A-Za-z0-9_\-]{2,64}$")


def validate_email(email: str | None) -> bool:
    if not email:
        return True
    return bool(EMAIL_REGEX.match(email))


def validate_identifier(code: str | None) -> bool:
    if not code:
        return False
    return bool(CODE_REGEX.match(code))


def validate_cleaned_records(
    df: pd.DataFrame,
    known_job_codes: set[str] | None = None,
) -> tuple[pd.DataFrame, list[CleaningIssue]]:
    """Run format and referential integrity checks on cleaned application rows."""
    if df.empty:
        return df, []

    issues: list[CleaningIssue] = []
    valid_mask: list[bool] = []

    for _, row in df.iterrows():
        row_num = int(row.get("row_number", 0))
        ref = str(row.get("application_code") or row.get("candidate_code") or f"ROW-{row_num}")
        keep = True

        email = row.get("email")
        if email and not validate_email(str(email)):
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=ref,
                    entity_type="candidate",
                    field_name="email",
                    issue_category="invalid_format",
                    action_taken="flagged",
                    severity="medium",
                    raw_value=str(email),
                    cleaned_value=None,
                    description=f"Email '{email}' failed RFC format validation; flagged for review.",
                )
            )
            df.at[_, "has_data_warning"] = True

        cand_code = str(row.get("candidate_code") or "")
        if not validate_identifier(cand_code):
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=ref,
                    entity_type="candidate",
                    field_name="candidate_code",
                    issue_category="invalid_format",
                    action_taken="rejected",
                    severity="high",
                    raw_value=cand_code,
                    cleaned_value=None,
                    description="Candidate identifier contains unsupported characters or invalid length.",
                )
            )
            keep = False

        job_code = str(row.get("job_code") or "")
        if known_job_codes is not None and job_code not in known_job_codes:
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=ref,
                    entity_type="application",
                    field_name="job_code",
                    issue_category="referential_integrity",
                    action_taken="flagged",
                    severity="medium",
                    raw_value=job_code,
                    cleaned_value=None,
                    description=f"Job opening '{job_code}' was not found; auto-registration recommended or record flagged.",
                )
            )
            df.at[_, "has_data_warning"] = True

        valid_mask.append(keep)

    return df[valid_mask].reset_index(drop=True), issues


def compute_quality_score(
    total_rows: int,
    duplicate_rows: int,
    rejected_rows: int,
    flagged_rows: int,
    corrected_rows: int,
) -> float:
    """Weighted 0-100 data quality score for an import batch."""
    if total_rows <= 0:
        return 100.0
    penalty = (
        rejected_rows * 1.0
        + duplicate_rows * 0.6
        + flagged_rows * 0.4
        + corrected_rows * 0.15
    ) / total_rows
    return round(max(0.0, min(100.0, (1.0 - penalty) * 100.0)), 2)


def serialize_value(val: Any) -> Any:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return val

