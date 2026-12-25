"""Data cleaning & normalization operations (FR-02).

Every transformation preserves an audit record describing the raw and cleaned values
so questionable data is never silently discarded.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

import pandas as pd

SOURCE_CANONICAL_MAP: dict[str, str] = {
    "linkedin": "LinkedIn",
    "linked in": "LinkedIn",
    "li": "LinkedIn",
    "careers page": "Company Careers Page",
    "company careers": "Company Careers Page",
    "company careers page": "Company Careers Page",
    "careers": "Company Careers Page",
    "website": "Company Careers Page",
    "referral": "Employee Referrals",
    "employee referral": "Employee Referrals",
    "employee referrals": "Employee Referrals",
    "job portal": "Job Portals",
    "job portals": "Job Portals",
    "indeed": "Job Portals",
    "glassdoor": "Job Portals",
    "university": "University Recruitment",
    "university recruitment": "University Recruitment",
    "campus": "University Recruitment",
    "campus recruitment": "University Recruitment",
    "agency": "External Recruitment Agencies",
    "external agency": "External Recruitment Agencies",
    "external recruitment agencies": "External Recruitment Agencies",
    "recruitment agency": "External Recruitment Agencies",
    "github": "GitHub & Tech Communities",
    "tech communities": "GitHub & Tech Communities",
    "github & tech communities": "GitHub & Tech Communities",
    "social media": "Social Media",
    "twitter": "Social Media",
    "x": "Social Media",
}

STAGE_CANONICAL_MAP: dict[str, str] = {
    "applied": "Applied",
    "application": "Applied",
    "screening": "Resume Screening",
    "resume screen": "Resume Screening",
    "resume screening": "Resume Screening",
    "assessment": "Assessment",
    "coding test": "Assessment",
    "test": "Assessment",
    "technical": "Technical Interview",
    "tech interview": "Technical Interview",
    "technical interview": "Technical Interview",
    "interview": "Technical Interview",
    "hr": "HR Interview",
    "hr interview": "HR Interview",
    "final interview": "HR Interview",
    "offer": "Offer Extended",
    "offer extended": "Offer Extended",
    "hired": "Hired",
    "selected": "Hired",
}

STATUS_CANONICAL_MAP: dict[str, str] = {
    "active": "Active",
    "in pipeline": "Active",
    "in progress": "Active",
    "open": "Active",
    "pending": "Active",
    "hired": "Hired",
    "selected": "Hired",
    "accepted": "Hired",
    "rejected": "Rejected",
    "not selected": "Rejected",
    "declined by company": "Rejected",
    "withdrawn": "Withdrawn",
    "dropped": "Withdrawn",
    "offer declined": "Offer Declined",
    "declined": "Offer Declined",
}

RECRUITMENT_STAGES: list[str] = [
    "Applied",
    "Resume Screening",
    "Assessment",
    "Technical Interview",
    "HR Interview",
    "Offer Extended",
    "Hired",
]


@dataclass
class CleaningIssue:
    row_number: int
    record_ref: str
    entity_type: str
    field_name: str
    issue_category: str
    action_taken: str
    severity: str
    raw_value: str | None
    cleaned_value: str | None
    description: str


@dataclass
class CleaningResult:
    cleaned_df: pd.DataFrame
    issues: list[CleaningIssue] = field(default_factory=list)
    duplicate_count: int = 0
    corrected_count: int = 0
    flagged_count: int = 0
    rejected_count: int = 0
    row_statuses: dict[int, str] = field(default_factory=dict)


def _clean_str(val: Any) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() in {"null", "none", "nan", "n/a", "na", "-"}:
        return None
    return re.sub(r"\s+", " ", s)


def normalize_source(val: Any) -> tuple[str | None, bool]:
    raw = _clean_str(val)
    if raw is None:
        return None, False
    key = raw.lower()
    canonical = SOURCE_CANONICAL_MAP.get(key)
    if canonical:
        return canonical, canonical != raw
    titled = raw.title()
    return titled, titled != raw


def normalize_stage(val: Any) -> tuple[str | None, bool]:
    raw = _clean_str(val)
    if raw is None:
        return None, False
    canonical = STAGE_CANONICAL_MAP.get(raw.lower())
    if canonical:
        return canonical, canonical != raw
    return raw, False


def normalize_status(val: Any) -> tuple[str | None, bool]:
    raw = _clean_str(val)
    if raw is None:
        return None, False
    canonical = STATUS_CANONICAL_MAP.get(raw.lower())
    if canonical:
        return canonical, canonical != raw
    return raw, False


def parse_standard_date(val: Any) -> tuple[date | None, bool]:
    """Parse common date formats into an ISO date, noting if reformatted."""
    raw = _clean_str(val)
    if raw is None:
        return None, False
    if isinstance(val, datetime):
        return val.date(), False
    if isinstance(val, date):
        return val, False

    already_iso = bool(re.match(r"^\d{4}-\d{2}-\d{2}$", raw))
    formats = (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%m-%d-%Y",
        "%d %b %Y",
        "%b %d, %Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
    )
    for fmt in formats:
        try:
            dt = datetime.strptime(raw[:19], fmt)
            return dt.date(), not already_iso
        except ValueError:
            continue
    parsed = pd.to_datetime(raw, errors="coerce")
    if pd.notna(parsed):
        return parsed.date(), not already_iso
    return None, False


def clean_applications_dataframe(df: pd.DataFrame) -> CleaningResult:
    """Clean and normalize an incoming applications dataset with full audit logging."""
    issues: list[CleaningIssue] = []
    cleaned_rows: list[dict[str, Any]] = []
    row_statuses: dict[int, str] = {}
    seen_keys: set[tuple[str, str, str]] = set()
    duplicate_count = 0
    corrected_count = 0
    flagged_count = 0
    rejected_count = 0

    col_map = {c.strip().lower().replace(" ", "_"): c for c in df.columns}
    work = df.rename(columns={orig: norm for norm, orig in col_map.items()})

    for idx, row in work.iterrows():
        row_num = int(idx) + 1
        row_had_correction = False
        row_had_flag = False

        candidate_code = _clean_str(row.get("candidate_id") or row.get("candidate_code"))
        job_code = _clean_str(row.get("job_id") or row.get("job_code"))
        application_code = _clean_str(row.get("application_id") or row.get("application_code"))
        record_ref = application_code or candidate_code or f"ROW-{row_num}"

        # Reject rows missing mandatory candidate or job identifiers
        if not candidate_code or not job_code:
            rejected_count += 1
            row_statuses[row_num] = "rejected"
            missing_field = "candidate_id" if not candidate_code else "job_id"
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name=missing_field,
                    issue_category="missing_value",
                    action_taken="rejected",
                    severity="high",
                    raw_value=None,
                    cleaned_value=None,
                    description=f"Missing required identifier '{missing_field}'. Record quarantined.",
                )
            )
            continue

        # Parse & standardize application_date
        raw_date = row.get("application_date")
        std_date, date_reformatted = parse_standard_date(raw_date)
        if std_date is None:
            rejected_count += 1
            row_statuses[row_num] = "rejected"
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="application_date",
                    issue_category="invalid_format",
                    action_taken="rejected",
                    severity="high",
                    raw_value=_clean_str(raw_date),
                    cleaned_value=None,
                    description="Unparseable or missing application date. Record quarantined.",
                )
            )
            continue
        if date_reformatted:
            row_had_correction = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="application_date",
                    issue_category="normalized_value",
                    action_taken="corrected",
                    severity="low",
                    raw_value=_clean_str(raw_date),
                    cleaned_value=std_date.isoformat(),
                    description="Standardized application date to ISO format (YYYY-MM-DD).",
                )
            )

        # Deduplication rule: (candidate_code, job_code, application_date)
        dedup_key = (candidate_code.upper(), job_code.upper(), std_date.isoformat())
        if dedup_key in seen_keys:
            duplicate_count += 1
            row_statuses[row_num] = "duplicate"
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="candidate_id,job_id,application_date",
                    issue_category="duplicate",
                    action_taken="deduplicated",
                    severity="medium",
                    raw_value=f"{candidate_code} / {job_code} / {std_date.isoformat()}",
                    cleaned_value=None,
                    description="Duplicate application detected matching existing candidate, job, and date.",
                )
            )
            continue
        seen_keys.add(dedup_key)

        # Normalize recruitment source
        raw_source = row.get("recruitment_source") or row.get("source")
        norm_source, source_changed = normalize_source(raw_source)
        if norm_source is None:
            row_had_flag = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="recruitment_source",
                    issue_category="missing_value",
                    action_taken="flagged",
                    severity="medium",
                    raw_value=_clean_str(raw_source),
                    cleaned_value=None,
                    description="Missing recruitment source; preserved as NULL and flagged for review.",
                )
            )
        elif source_changed:
            row_had_correction = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="recruitment_source",
                    issue_category="normalized_value",
                    action_taken="corrected",
                    severity="low",
                    raw_value=_clean_str(raw_source),
                    cleaned_value=norm_source,
                    description=f"Normalized recruitment source '{_clean_str(raw_source)}' to '{norm_source}'.",
                )
            )

        # Normalize stage
        raw_stage = row.get("current_stage") or row.get("stage")
        norm_stage, stage_changed = normalize_stage(raw_stage)
        if norm_stage is None:
            norm_stage = "Applied"
            row_had_flag = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="current_stage",
                    issue_category="missing_value",
                    action_taken="flagged",
                    severity="low",
                    raw_value=None,
                    cleaned_value="Applied",
                    description="Missing current_stage defaulted to 'Applied' and flagged.",
                )
            )
        elif norm_stage not in RECRUITMENT_STAGES:
            row_had_flag = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="current_stage",
                    issue_category="invalid_format",
                    action_taken="flagged",
                    severity="medium",
                    raw_value=_clean_str(raw_stage),
                    cleaned_value="Applied",
                    description=f"Unrecognized stage '{_clean_str(raw_stage)}' defaulted to 'Applied' for review.",
                )
            )
            norm_stage = "Applied"
        elif stage_changed:
            row_had_correction = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="current_stage",
                    issue_category="normalized_value",
                    action_taken="corrected",
                    severity="low",
                    raw_value=_clean_str(raw_stage),
                    cleaned_value=norm_stage,
                    description=f"Normalized stage '{_clean_str(raw_stage)}' to '{norm_stage}'.",
                )
            )

        # Normalize status
        raw_status = row.get("application_status") or row.get("status")
        norm_status, status_changed = normalize_status(raw_status)
        if norm_status is None:
            norm_status = "Hired" if norm_stage == "Hired" else "Active"
            row_had_flag = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="application_status",
                    issue_category="missing_value",
                    action_taken="flagged",
                    severity="low",
                    raw_value=None,
                    cleaned_value=norm_status,
                    description=f"Missing application status inferred as '{norm_status}' and flagged.",
                )
            )
        elif status_changed:
            row_had_correction = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="application_status",
                    issue_category="normalized_value",
                    action_taken="corrected",
                    severity="low",
                    raw_value=_clean_str(raw_status),
                    cleaned_value=norm_status,
                    description=f"Normalized status '{_clean_str(raw_status)}' to '{norm_status}'.",
                )
            )

        if norm_status not in {"Active", "Hired", "Rejected", "Withdrawn", "Offer Declined"}:
            row_had_flag = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="application_status",
                    issue_category="status_inconsistency",
                    action_taken="flagged",
                    severity="medium",
                    raw_value=_clean_str(raw_status),
                    cleaned_value="Active",
                    description=f"Unknown status '{norm_status}' mapped to 'Active' and flagged.",
                )
            )
            norm_status = "Active"

        # Cross-field status consistency check
        if norm_status == "Hired" and norm_stage != "Hired":
            row_had_correction = True
            issues.append(
                CleaningIssue(
                    row_number=row_num,
                    record_ref=record_ref,
                    entity_type="application",
                    field_name="current_stage",
                    issue_category="status_inconsistency",
                    action_taken="corrected",
                    severity="medium",
                    raw_value=norm_stage,
                    cleaned_value="Hired",
                    description="Status is 'Hired' but stage was earlier; aligned stage to 'Hired'.",
                )
            )
            norm_stage = "Hired"

        email = _clean_str(row.get("email"))
        if email:
            email = email.lower()

        raw_exp = row.get("experience_years")
        exp_years: float | None = None
        if _clean_str(raw_exp) is not None:
            try:
                exp_val = float(raw_exp)
                if 0 <= exp_val <= 50:
                    exp_years = round(exp_val, 1)
                else:
                    row_had_flag = True
                    issues.append(
                        CleaningIssue(
                            row_number=row_num,
                            record_ref=record_ref,
                            entity_type="candidate",
                            field_name="experience_years",
                            issue_category="invalid_range",
                            action_taken="flagged",
                            severity="medium",
                            raw_value=str(raw_exp),
                            cleaned_value=None,
                            description="Experience years outside valid range [0, 50]. Set to NULL and flagged.",
                        )
                    )
            except (ValueError, TypeError):
                row_had_flag = True
                issues.append(
                    CleaningIssue(
                        row_number=row_num,
                        record_ref=record_ref,
                        entity_type="candidate",
                        field_name="experience_years",
                        issue_category="invalid_format",
                        action_taken="flagged",
                        severity="low",
                        raw_value=str(raw_exp),
                        cleaned_value=None,
                        description="Non-numeric experience years value. Set to NULL and flagged.",
                    )
                )

        raw_score = row.get("assessment_score") or row.get("score")
        score_val: float | None = None
        score_flagged = False
        if _clean_str(raw_score) is not None:
            try:
                parsed_score = float(raw_score)
                if 0 <= parsed_score <= 100:
                    score_val = round(parsed_score, 2)
                else:
                    score_val = round(parsed_score, 2)
                    score_flagged = True
                    row_had_flag = True
                    issues.append(
                        CleaningIssue(
                            row_number=row_num,
                            record_ref=record_ref,
                            entity_type="assessment",
                            field_name="assessment_score",
                            issue_category="invalid_range",
                            action_taken="flagged",
                            severity="high",
                            raw_value=str(raw_score),
                            cleaned_value=None,
                            description=f"Assessment score {parsed_score} outside valid 0-100 scale. Excluded from averages and flagged.",
                        )
                    )
            except (ValueError, TypeError):
                score_flagged = True
                row_had_flag = True
                issues.append(
                    CleaningIssue(
                        row_number=row_num,
                        record_ref=record_ref,
                        entity_type="assessment",
                        field_name="assessment_score",
                        issue_category="invalid_format",
                        action_taken="flagged",
                        severity="medium",
                        raw_value=str(raw_score),
                        cleaned_value=None,
                        description="Non-numeric assessment score. Flagged for analyst review.",
                    )
                )

        if row_had_flag:
            flagged_count += 1
            row_statuses[row_num] = "flagged"
        elif row_had_correction:
            corrected_count += 1
            row_statuses[row_num] = "corrected"
        else:
            row_statuses[row_num] = "accepted"

        cleaned_rows.append(
            {
                "row_number": row_num,
                "application_code": application_code or f"IMP-{candidate_code}-{job_code}-{std_date.strftime('%Y%m%d')}",
                "candidate_code": candidate_code.upper(),
                "full_name": _clean_str(row.get("full_name") or row.get("candidate_name")) or f"Candidate {candidate_code.upper()}",
                "email": email,
                "job_code": job_code.upper(),
                "recruitment_source": norm_source,
                "application_date": std_date,
                "experience_years": exp_years,
                "assessment_score": None if score_flagged else score_val,
                "raw_assessment_score": score_val if score_flagged else None,
                "score_flagged": score_flagged,
                "current_stage": norm_stage,
                "application_status": norm_status,
                "final_outcome": _clean_str(row.get("final_outcome")) or (
                    "In Pipeline" if norm_status == "Active" else norm_status
                ),
                "has_data_warning": row_had_flag,
            }
        )

    cleaned_df = pd.DataFrame(cleaned_rows)
    return CleaningResult(
        cleaned_df=cleaned_df,
        issues=issues,
        duplicate_count=duplicate_count,
        corrected_count=corrected_count,
        flagged_count=flagged_count,
        rejected_count=rejected_count,
        row_statuses=row_statuses,
    )

