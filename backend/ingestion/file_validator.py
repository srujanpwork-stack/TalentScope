"""File format and column validation for CSV/XLSX ingestion (FR-01)."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

import pandas as pd

SUPPORTED_EXTENSIONS = {".csv", ".xlsx"}
REQUIRED_COLUMN_GROUPS = [
    ("candidate_id", "candidate_code"),
    ("job_id", "job_code"),
    ("application_date",),
]


class FileValidationError(ValueError):
    """Raised when an uploaded file fails format or required-column validation."""


@dataclass
class ValidatedUpload:
    file_name: str
    file_type: str
    file_hash: str
    columns: list[str]
    dataframe: pd.DataFrame


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def validate_and_load_file(file_name: str, content: bytes) -> ValidatedUpload:
    if not file_name:
        raise FileValidationError("File name is missing.")
    lower = file_name.lower()
    if lower.endswith(".csv"):
        file_type = "csv"
    elif lower.endswith(".xlsx"):
        file_type = "xlsx"
    else:
        raise FileValidationError(
            f"Unsupported file format for '{file_name}'. Only CSV (.csv) and Excel (.xlsx) files are accepted."
        )

    if not content:
        raise FileValidationError("Uploaded file is empty.")

    file_hash = compute_sha256(content)

    try:
        if file_type == "csv":
            df = pd.read_csv(io.BytesIO(content), dtype=object, keep_default_na=True)
        else:
            df = pd.read_excel(io.BytesIO(content), dtype=object, engine="openpyxl")
    except Exception as exc:
        raise FileValidationError(f"Could not parse {file_type.upper()} file: {exc}") from exc

    if df.empty:
        raise FileValidationError("File contains headers only or no data rows.")

    original_cols = [str(c).strip() for c in df.columns]
    normalized_cols = {c.lower().replace(" ", "_") for c in original_cols}

    missing_groups: list[str] = []
    for group in REQUIRED_COLUMN_GROUPS:
        if not any(alias in normalized_cols for alias in group):
            missing_groups.append(" / ".join(group))

    if missing_groups:
        raise FileValidationError(
            f"Missing required column(s): {', '.join(missing_groups)}. "
            f"Detected columns: {', '.join(original_cols)}"
        )

    return ValidatedUpload(
        file_name=file_name,
        file_type=file_type,
        file_hash=file_hash,
        columns=original_cols,
        dataframe=df,
    )

