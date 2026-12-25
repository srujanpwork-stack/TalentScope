"""TalentScope FastAPI Backend Application.

Provides REST APIs for recruitment analytics KPIs, funnel, channels,
assessments, time-to-hire, CSV/XLSX ingestion, data quality audit logs,
anomaly detection, and CSV/PDF report exports.
"""

from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import text

from analytics.anomaly_detection import get_data_quality_and_anomalies, run_anomaly_detection
from analytics.assessment_analysis import get_assessment_analysis
from analytics.channel_analysis import get_channel_analysis
from analytics.funnel_analysis import get_funnel_analysis
from analytics.recruitment_kpis import (
    get_applications_table,
    get_application_trends,
    get_filter_options,
    get_overview_kpis,
)
from analytics.reporting import REPORT_CATALOG, generate_report_bytes, list_generated_reports
from analytics.time_to_hire import get_time_to_hire_analysis
from database.connection import check_connection, get_connection, init_schema
from ingestion.file_validator import FileValidationError
from ingestion.import_data import ingest_file_bytes
from ingestion.load_public_dataset import get_datasets_status, switch_dataset
from ingestion.seed_data import seed_database_if_empty

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("talentscope.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Wait briefly for PostgreSQL when starting in Docker Compose
    for attempt in range(1, 16):
        if check_connection():
            break
        logger.info("Waiting for PostgreSQL (attempt %d/15)...", attempt)
        time.sleep(1.5)
    try:
        init_schema()
        if os.getenv("SEED_ON_STARTUP", "true").lower() == "true":
            seeded = seed_database_if_empty()
            if seeded:
                logger.info("Seeded synthetic dataset: %s", seeded)
            run_anomaly_detection()
    except Exception as exc:
        logger.exception("Startup initialization failed: %s", exc)
    yield


app = FastAPI(
    title="TalentScope Analytics API",
    version="1.0.0",
    description="Recruitment & Talent Acquisition Analytics Platform API",
    lifespan=lifespan,
)

cors_origins = [
    o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _extract_filters(
    start_date: str | None = None,
    end_date: str | None = None,
    department: str | None = None,
    job_id: str | None = None,
    source: str | None = None,
    stage: str | None = None,
    outcome: str | None = None,
) -> dict[str, Any]:
    return {
        "start_date": start_date or None,
        "end_date": end_date or None,
        "department": department or None,
        "job_id": job_id or None,
        "source": source or None,
        "stage": stage or None,
        "outcome": outcome or None,
    }


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    db_ok = check_connection()
    return {"status": "ok" if db_ok else "degraded", "database": "connected" if db_ok else "unreachable"}


@app.get("/api/filters")
def api_filters() -> dict[str, Any]:
    return get_filter_options()


@app.get("/api/dashboard/overview")
def api_overview(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    department: str | None = Query(None),
    job_id: str | None = Query(None),
    source: str | None = Query(None),
    stage: str | None = Query(None),
    outcome: str | None = Query(None),
    granularity: str = Query("month", pattern="^(week|month)$"),
) -> dict[str, Any]:
    filters = _extract_filters(start_date, end_date, department, job_id, source, stage, outcome)
    kpis = get_overview_kpis(filters)
    trends = get_application_trends(filters, granularity=granularity)
    funnel = get_funnel_analysis(filters)
    channels = get_channel_analysis(filters)
    dq = get_data_quality_and_anomalies()
    latest_batch = dq["batches"][0] if dq.get("batches") else None
    if latest_batch:
        data_notice = f"Active dataset: {latest_batch['file_name']} ({latest_batch['valid_rows']:,} valid rows)."
    else:
        data_notice = "No dataset loaded yet. Upload a CSV/XLSX on /ingestion."
    return {
        "kpis": kpis,
        "trends": trends,
        "funnel_preview": funnel["stages"],
        "largest_dropoff": funnel["largest_dropoff"],
        "channels_preview": channels["channels"][:6],
        "quality_summary": dq["summary"],
        "top_anomalies": dq["anomalies"][:4],
        "data_notice": data_notice,
    }


@app.get("/api/dashboard/applications")
def api_applications(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    department: str | None = Query(None),
    job_id: str | None = Query(None),
    source: str | None = Query(None),
    stage: str | None = Query(None),
    outcome: str | None = Query(None),
    search: str | None = Query(None),
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    filters = _extract_filters(start_date, end_date, department, job_id, source, stage, outcome)
    return get_applications_table(filters, search=search, limit=limit, offset=offset)


@app.get("/api/analytics/funnel")
def api_funnel(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    department: str | None = Query(None),
    job_id: str | None = Query(None),
    source: str | None = Query(None),
    stage: str | None = Query(None),
    outcome: str | None = Query(None),
) -> dict[str, Any]:
    filters = _extract_filters(start_date, end_date, department, job_id, source, stage, outcome)
    return get_funnel_analysis(filters)


@app.get("/api/analytics/channels")
def api_channels(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    department: str | None = Query(None),
    job_id: str | None = Query(None),
    source: str | None = Query(None),
    stage: str | None = Query(None),
    outcome: str | None = Query(None),
) -> dict[str, Any]:
    filters = _extract_filters(start_date, end_date, department, job_id, source, stage, outcome)
    return get_channel_analysis(filters)


@app.get("/api/analytics/assessments")
def api_assessments(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    department: str | None = Query(None),
    job_id: str | None = Query(None),
    source: str | None = Query(None),
    stage: str | None = Query(None),
    outcome: str | None = Query(None),
) -> dict[str, Any]:
    filters = _extract_filters(start_date, end_date, department, job_id, source, stage, outcome)
    return get_assessment_analysis(filters)


@app.get("/api/analytics/time-to-hire")
def api_time_to_hire(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    department: str | None = Query(None),
    job_id: str | None = Query(None),
    source: str | None = Query(None),
    stage: str | None = Query(None),
    outcome: str | None = Query(None),
) -> dict[str, Any]:
    filters = _extract_filters(start_date, end_date, department, job_id, source, stage, outcome)
    return get_time_to_hire_analysis(filters)


@app.get("/api/quality")
def api_quality() -> dict[str, Any]:
    return get_data_quality_and_anomalies()


class AnomalyStatusUpdate(BaseModel):
    status: str


@app.patch("/api/anomalies/{anomaly_id}")
def api_update_anomaly(anomaly_id: str, payload: AnomalyStatusUpdate) -> dict[str, Any]:
    allowed = {"Needs Investigation", "Reviewed", "Expected Variance", "Resolved"}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(allowed)}")
    with get_connection() as conn:
        updated = conn.execute(
            text("UPDATE anomalies SET status = :st WHERE anomaly_id = CAST(:id AS uuid) RETURNING anomaly_id, status"),
            {"st": payload.status, "id": anomaly_id},
        ).mappings().first()
    if not updated:
        raise HTTPException(status_code=404, detail="Anomaly not found.")
    return {"anomaly_id": str(updated["anomaly_id"]), "status": updated["status"]}


@app.post("/api/ingestion/upload")
async def api_upload(
    file: UploadFile = File(...),
    dataset_type: str = Form("applications"),
    imported_by: str = Form("hr_analyst"),
) -> dict[str, Any]:
    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 25 MB upload limit.")
    try:
        result = ingest_file_bytes(
            file_name=file.filename or "upload.csv",
            content=content,
            dataset_type=dataset_type,
            imported_by=imported_by,
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Upload ingestion failed")
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {exc}") from exc

    # Re-run anomaly detection after successful import (FR-11)
    if result["status"] in ("completed", "completed_with_warnings"):
        anomaly_res = run_anomaly_detection()
        result["anomalies_checked"] = anomaly_res["detected_count"]
    return result


@app.get("/api/ingestion/sample/{sample_name}")
def api_download_sample(sample_name: str):
    allowed_files = {
        "clean": "talentscope_sample_applications.csv",
        "messy": "sample_messy_upload.csv",
    }
    if sample_name not in allowed_files:
        raise HTTPException(status_code=404, detail="Sample file not found.")
    path = Path(os.getenv("DATA_DIR", "/app/data")) / "sample" / allowed_files[sample_name]
    if not path.exists():
        raise HTTPException(status_code=404, detail="Sample file not yet generated.")
    return FileResponse(path, media_type="text/csv", filename=allowed_files[sample_name])


@app.get("/api/datasets")
def api_list_datasets() -> dict[str, Any]:
    return get_datasets_status()


class DatasetSwitchRequest(BaseModel):
    dataset_key: str


@app.post("/api/datasets/switch")
def api_switch_dataset(payload: DatasetSwitchRequest) -> dict[str, Any]:
    try:
        return switch_dataset(payload.dataset_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Dataset switch failed for %s", payload.dataset_key)
        raise HTTPException(status_code=500, detail=f"Dataset switch failed: {exc}") from exc


@app.post("/api/pipeline/refresh")
def api_refresh_pipeline() -> dict[str, Any]:
    anomaly_result = run_anomaly_detection()
    return {
        "status": "refreshed",
        "anomalies_detected": anomaly_result["detected_count"],
        "message": "Anomaly detection and analytical metrics refreshed against current PostgreSQL records.",
    }


@app.get("/api/reports/catalog")
def api_report_catalog() -> dict[str, Any]:
    return {
        "reports": REPORT_CATALOG,
        "recent": list_generated_reports(),
    }


@app.get("/api/reports/export")
def api_export_report(
    report_type: str = Query(..., pattern="^(overview|funnel|channel|assessment|efficiency|quality)$"),
    fmt: str = Query("csv", alias="format", pattern="^(csv|pdf)$"),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    department: str | None = Query(None),
    job_id: str | None = Query(None),
    source: str | None = Query(None),
    stage: str | None = Query(None),
    outcome: str | None = Query(None),
):
    filters = _extract_filters(start_date, end_date, department, job_id, source, stage, outcome)
    content, filename, media_type = generate_report_bytes(report_type, fmt, filters)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

