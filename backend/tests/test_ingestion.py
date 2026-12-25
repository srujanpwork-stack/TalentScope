"""Unit tests for file format and column validation (FR-01)."""

import io

import pandas as pd
import pytest

from ingestion.file_validator import FileValidationError, validate_and_load_file


def test_rejects_unsupported_extension():
    with pytest.raises(FileValidationError, match="Unsupported file format"):
        validate_and_load_file("candidates.txt", b"hello")


def test_rejects_missing_required_columns():
    csv_bytes = b"full_name,email\nAlice,alice@example.com\n"
    with pytest.raises(FileValidationError, match="Missing required column"):
        validate_and_load_file("incomplete.csv", csv_bytes)


def test_accepts_valid_csv_and_computes_hash():
    csv_bytes = b"candidate_id,job_id,application_date,recruitment_source\nC1,JOB-1,2026-11-01,LinkedIn\n"
    parsed = validate_and_load_file("valid.csv", csv_bytes)
    assert parsed.file_type == "csv"
    assert len(parsed.dataframe) == 1
    assert len(parsed.file_hash) == 64


def test_accepts_valid_xlsx():
    buf = io.BytesIO()
    pd.DataFrame(
        [{"candidate_id": "C1", "job_id": "JOB-1", "application_date": "2026-11-01"}]
    ).to_excel(buf, index=False, engine="openpyxl")
    parsed = validate_and_load_file("valid.xlsx", buf.getvalue())
    assert parsed.file_type == "xlsx"
    assert len(parsed.dataframe) == 1

