"""CSV and PDF report generation for all 6 required TalentScope reports (FR-10)."""

from __future__ import annotations

import csv
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import text

from analytics.anomaly_detection import get_data_quality_and_anomalies
from analytics.assessment_analysis import get_assessment_analysis
from analytics.channel_analysis import get_channel_analysis
from analytics.funnel_analysis import get_funnel_analysis
from analytics.recruitment_kpis import get_overview_kpis
from analytics.time_to_hire import get_time_to_hire_analysis
from database.connection import get_connection

REPORT_CATALOG: list[dict[str, str]] = [
    {
        "id": "overview",
        "title": "Recruitment Overview Report",
        "description": "Executive summary of primary KPIs, period comparisons, and calculation definitions.",
    },
    {
        "id": "funnel",
        "title": "Recruitment Funnel Report",
        "description": "Cohort-consistent 7-stage funnel conversion, drop-offs, and stage durations.",
    },
    {
        "id": "channel",
        "title": "Channel Performance Report",
        "description": "Comparison of applications, qualification, interview, hire rate, and cost per hire by source.",
    },
    {
        "id": "assessment",
        "title": "Assessment and Interview Report",
        "description": "Score distribution, completion and pass rates, role breakdown, and correlation summary.",
    },
    {
        "id": "efficiency",
        "title": "Hiring Efficiency Report",
        "description": "Average and median time-to-hire milestones, stage delays, and job/channel comparisons.",
    },
    {
        "id": "quality",
        "title": "Data Quality Report",
        "description": "Import batch audit logs, deduplicated/flagged/rejected issues, and anomalies for review.",
    },
]


def _get_reports_dir() -> Path:
    rdir = Path(os.getenv("REPORTS_DIR", "/app/reports"))
    rdir.mkdir(parents=True, exist_ok=True)
    return rdir


def _collect_report_payload(report_type: str, filters: dict[str, Any]) -> dict[str, Any]:
    if report_type == "overview":
        data = get_overview_kpis(filters)
        rows = [
            [k["label"], f"{k['value']}{' ' + k['unit'] if k['unit'] else ''}", f"{k['delta_pct']}%" if k["delta_pct"] is not None else "N/A", k["definition"]]
            for k in data["kpis"]
        ]
        return {
            "title": "Recruitment Overview Report",
            "period": data["period_label"],
            "headers": ["KPI", "Value", "Delta vs Prior", "Calculation Definition"],
            "rows": rows,
            "observations": [
                f"Total applications in period: {data['summary']['total_applications']:,}, with {data['summary']['hired_count']:,} hires ({data['summary']['selection_rate']}% selection rate).",
                f"Average time to hire is {data['summary']['avg_time_to_hire']} days (median {data['summary']['median_time_to_hire']} days).",
                f"Offer acceptance stands at {data['summary']['offer_acceptance_rate']}% across {data['summary']['offers_extended']:,} extended offers.",
            ],
            "limitations": "Baseline dataset is synthetic and clearly labelled. Metrics reflect only records matching the selected filters.",
        }

    if report_type == "funnel":
        data = get_funnel_analysis(filters)
        rows = [
            [s["stage_name"], str(s["reached"]), f"{s['conversion_from_prev_pct']}%", f"{s['dropoff_from_prev_pct']}%", f"{s['conversion_from_top_pct']}%", f"{s['median_duration_days']} d"]
            for s in data["stages"]
        ]
        ld = data["largest_dropoff"]
        obs = [f"Cohort total: {data['cohort_total']:,} applications; overall hire rate: {data['overall_hire_rate_pct']}%."]
        if ld:
            obs.append(f"Largest drop-off occurs between {ld['from_stage']} and {ld['to_stage']} ({ld['dropoff_pct']}%, {ld['candidates_lost']:,} candidates).")
        return {
            "title": "Recruitment Funnel Report",
            "period": filters.get("period_label", "Selected Reporting Window"),
            "headers": ["Stage", "Reached", "Step Conv.", "Step Drop-off", "Cumulative Conv.", "Median Days"],
            "rows": rows,
            "observations": obs,
            "limitations": data["cohort_definition"],
        }

    if report_type == "channel":
        data = get_channel_analysis(filters)
        rows = [
            [c["source_name"], str(c["total_applications"]), f"{c['qualified_rate_pct']}%", f"{c['interview_conversion_pct']}%", str(c["hired_count"]), f"{c['hiring_conversion_pct']}%", f"{c['avg_time_to_hire_days']} d", f"${c['cost_per_hire_usd']:,.0f}" if c["cost_per_hire_usd"] is not None else "N/A"]
            for c in data["channels"]
        ]
        obs = [
            f"Top converting channel: {data['top_converting_channel'] or 'N/A'} (benchmark across all sources: {data['benchmark_hire_rate_pct']}%).",
            f"High-volume, lower-conversion watch list: {', '.join(data['high_volume_low_conversion_channels']) or 'None'}.",
        ]
        return {
            "title": "Channel Performance Report",
            "period": filters.get("period_label", "Selected Reporting Window"),
            "headers": ["Source", "Apps", "Qualified %", "Interview %", "Hired", "Hire %", "Avg TTH", "Est. Cost/Hire"],
            "rows": rows,
            "observations": obs,
            "limitations": "Cost per hire figures use estimated channel budgets where available and should be reconciled against finance ledgers.",
        }

    if report_type == "assessment":
        data = get_assessment_analysis(filters)
        rows = [
            [r["job_title"], r["department"], str(r["completed_count"]), f"{r['avg_score']}", f"{r['pass_rate_pct']}%"]
            for r in data["by_role"]
        ]
        corr = data["correlation"]
        return {
            "title": "Assessment and Interview Report",
            "period": filters.get("period_label", "Selected Reporting Window"),
            "headers": ["Job Title", "Department", "Completed", "Avg Score", "Pass Rate"],
            "rows": rows,
            "observations": [
                f"Overall completion rate: {data['summary']['completion_rate_pct']}% ({data['summary']['flagged_scores_excluded']} out-of-range scores excluded from averages).",
                f"Score vs. interview rating correlation: {corr['interpretation']}",
            ],
            "limitations": corr["caveat"],
        }

    if report_type == "efficiency":
        data = get_time_to_hire_analysis(filters)
        rows = [
            [m["label"], f"{m['avg_days']} d", f"{m['median_days']} d"]
            for m in data["milestones"]
        ]
        return {
            "title": "Hiring Efficiency Report",
            "period": filters.get("period_label", "Selected Reporting Window"),
            "headers": ["Milestone", "Average Duration", "Median Duration"],
            "rows": rows,
            "observations": [
                f"Average total time to hire: {data['avg_total_days']} days vs. median {data['median_total_days']} days (n = {data['hired_sample']} hires).",
                f"Slowest processing stage (median): {data['slowest_stage'] or 'N/A'}.",
            ],
            "limitations": "Median values are emphasized alongside averages to avoid distortion from outlier requisitions.",
        }

    # quality
    data = get_data_quality_and_anomalies()
    rows = [
        [i["record_ref"] or "", i["entity_type"], i["field_name"], i["issue_category"], i["action_taken"], i["severity"], i["raw_value"] or "", i["cleaned_value"] or ""]
        for i in data["issues"][:40]
    ]
    return {
        "title": "Data Quality Report",
        "period": "All Import Batches",
        "headers": ["Record", "Entity", "Field", "Category", "Action", "Severity", "Raw", "Cleaned"],
        "rows": rows,
        "observations": [
            f"Average batch quality score: {data['summary']['avg_quality_score']} / 100 across {data['summary']['total_processed']:,} processed rows.",
            f"Open anomalies awaiting investigation: {data['summary']['open_anomalies']}.",
        ],
        "limitations": "Anomalies indicate variance requiring human review and are not automatically classified as errors or fraud.",
    }


def generate_report_bytes(report_type: str, fmt: str, filters: dict[str, Any]) -> tuple[bytes, str, str]:
    payload = _collect_report_payload(report_type, filters)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"talentscope_{report_type}_{stamp}.{fmt}"

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([payload["title"]])
        writer.writerow(["Reporting Period", payload["period"]])
        writer.writerow(["Generated At (UTC)", datetime.now(timezone.utc).isoformat()])
        writer.writerow([])
        writer.writerow(payload["headers"])
        writer.writerows(payload["rows"])
        writer.writerow([])
        writer.writerow(["Key Observations"])
        for o in payload["observations"]:
            writer.writerow([o])
        writer.writerow(["Data Limitations", payload["limitations"]])
        content = buf.getvalue().encode("utf-8")
        media_type = "text/csv; charset=utf-8"
    else:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=letter,
            leftMargin=0.55 * inch,
            rightMargin=0.55 * inch,
            topMargin=0.6 * inch,
            bottomMargin=0.6 * inch,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "TitleCustom", parent=styles["Heading1"], fontSize=17, textColor=colors.HexColor("#0f172a"), spaceAfter=4
        )
        sub_style = ParagraphStyle(
            "SubCustom", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=12
        )
        h2_style = ParagraphStyle(
            "H2Custom", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor("#0f172a"), spaceBefore=12, spaceAfter=6
        )
        body_style = ParagraphStyle("BodyCustom", parent=styles["Normal"], fontSize=9, leading=13, textColor=colors.HexColor("#334155"))

        elements = [
            Paragraph(f"TalentScope — {payload['title']}", title_style),
            Paragraph(
                f"Reporting Period: {payload['period']} &nbsp;|&nbsp; Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                sub_style,
            ),
        ]

        table_data = [payload["headers"]] + payload["rows"]
        col_count = len(payload["headers"])
        avail_w = 7.4 * inch
        if col_count == 4 and report_type == "overview":
            col_widths = [1.8 * inch, 1.0 * inch, 1.0 * inch, 3.6 * inch]
        else:
            col_widths = [avail_w / col_count] * col_count

        t = Table(table_data, colWidths=col_widths, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 8),
                    ("FONTSIZE", (0, 1), (-1, -1), 7.5),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(t)
        elements.append(Paragraph("Key Observations", h2_style))
        for obs in payload["observations"]:
            elements.append(Paragraph(f"• {obs}", body_style))
            elements.append(Spacer(1, 3))
        elements.append(Paragraph("Metric Definitions & Data Limitations", h2_style))
        elements.append(Paragraph(payload["limitations"], body_style))

        doc.build(elements)
        content = buf.getvalue()
        media_type = "application/pdf"

    # Archive copy & log metadata
    (_get_reports_dir() / filename).write_bytes(content)
    with get_connection() as conn:
        conn.execute(
            text(
                """
                INSERT INTO generated_reports (report_type, report_format, period_label, filters_json, file_name, row_count)
                VALUES (:rt, :fmt, :pl, CAST(:fj AS jsonb), :fn, :rc)
                """
            ),
            {
                "rt": report_type,
                "fmt": fmt,
                "pl": payload["period"],
                "fj": json.dumps(filters),
                "fn": filename,
                "rc": len(payload["rows"]),
            },
        )

    return content, filename, media_type


def list_generated_reports() -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            text(
                """
                SELECT report_id, report_type, report_format, period_label, file_name, row_count, generated_at
                FROM generated_reports
                ORDER BY generated_at DESC
                LIMIT 20
                """
            )
        ).mappings().all()
    return [
        {
            **dict(r),
            "report_id": str(r["report_id"]),
            "generated_at": r["generated_at"].isoformat(),
        }
        for r in rows
    ]

