"""Unit tests for data cleaning, normalization, and validation rules (FR-02)."""

import pandas as pd

from preprocessing.cleaning import clean_applications_dataframe, normalize_source, parse_standard_date
from preprocessing.validation import compute_quality_score, validate_cleaned_records, validate_email


def test_normalize_source_variants():
    assert normalize_source("linkedin") == ("LinkedIn", True)
    assert normalize_source("LinkedIn") == ("LinkedIn", False)
    assert normalize_source("referral") == ("Employee Referrals", True)
    assert normalize_source("NULL") == (None, False)
    assert normalize_source("") == (None, False)


def test_parse_standard_date():
    iso, changed = parse_standard_date("2026-12-01")
    assert iso.isoformat() == "2026-12-01"
    assert changed is False

    alt, changed_alt = parse_standard_date("02/12/2026")
    assert alt is not None
    assert changed_alt is True

    bad, _ = parse_standard_date("not-a-date")
    assert bad is None


def test_clean_applications_handles_duplicates_invalid_scores_and_nulls():
    raw = pd.DataFrame(
        [
            {
                "candidate_id": "C001",
                "job_id": "JOB-ENG-001",
                "application_date": "2026-11-01",
                "recruitment_source": "LinkedIn",
                "current_stage": "Technical Interview",
                "application_status": "Active",
                "assessment_score": 85,
            },
            {
                "candidate_id": "C001",
                "job_id": "JOB-ENG-001",
                "application_date": "2026-11-01",
                "recruitment_source": "linkedin",
                "current_stage": "interview",
                "application_status": "Active",
                "assessment_score": 85,
            },
            {
                "candidate_id": "C002",
                "job_id": "JOB-DAT-001",
                "application_date": "2026-11-02",
                "recruitment_source": "referral",
                "current_stage": "Offer Extended",
                "application_status": "Selected",
                "assessment_score": 120,
            },
            {
                "candidate_id": "C003",
                "job_id": "JOB-PRD-001",
                "application_date": "2026-11-03",
                "recruitment_source": "NULL",
                "current_stage": "Applied",
                "application_status": "Active",
                "assessment_score": 75,
            },
            {
                "candidate_id": "",
                "job_id": "JOB-PRD-001",
                "application_date": "2026-11-04",
                "recruitment_source": "LinkedIn",
                "current_stage": "Applied",
                "application_status": "Active",
                "assessment_score": 70,
            },
        ]
    )

    result = clean_applications_dataframe(raw)
    assert len(result.cleaned_df) == 3
    assert result.duplicate_count == 1
    assert result.rejected_count == 1

    # C002 should have score flagged and excluded, and stage aligned to Hired
    c2 = result.cleaned_df[result.cleaned_df["candidate_code"] == "C002"].iloc[0]
    assert bool(c2["score_flagged"]) is True
    assert pd.isna(c2["assessment_score"])
    assert c2["recruitment_source"] == "Employee Referrals"
    assert c2["current_stage"] == "Hired"
    assert c2["application_status"] == "Hired"

    # C003 missing source should be preserved as None and flagged
    c3 = result.cleaned_df[result.cleaned_df["candidate_code"] == "C003"].iloc[0]
    assert c3["recruitment_source"] is None
    assert bool(c3["has_data_warning"]) is True


def test_validation_checks():
    assert validate_email("analyst@talentscope.org") is True
    assert validate_email("bad-email") is False

    df = pd.DataFrame(
        [
            {
                "row_number": 1,
                "application_code": "A1",
                "candidate_code": "C001",
                "job_code": "JOB-UNKNOWN",
                "email": "invalid",
                "has_data_warning": False,
            }
        ]
    )
    out, issues = validate_cleaned_records(df, {"JOB-ENG-001"})
    assert len(out) == 1
    assert len(issues) == 2
    assert compute_quality_score(100, 2, 1, 5, 10) > 85.0

