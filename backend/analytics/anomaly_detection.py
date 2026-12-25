"""Anomaly detection using rule-based thresholds, IQR/Z-score, and Isolation Forest (FR-09).

Anomalies are surfaced as items requiring investigation, never automatically classified
as fraudulent or incorrect.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy import text

from database.connection import get_connection, get_engine


def run_anomaly_detection() -> dict[str, Any]:
    """Scan PostgreSQL recruitment metrics and upsert detected anomalies."""
    detected: list[dict[str, Any]] = []

    with get_engine().connect() as conn:
        # 1. Weekly application volume spikes (Z-score + Isolation Forest)
        weekly_rows = conn.execute(
            text(
                """
                SELECT DATE_TRUNC('week', application_date)::date AS wk, COUNT(*)::float AS apps
                FROM applications
                GROUP BY 1
                ORDER BY 1
                """
            )
        ).mappings().all()

        if len(weekly_rows) >= 8:
            vals = np.array([float(r["apps"]) for r in weekly_rows])
            mean_v = float(np.mean(vals))
            std_v = float(np.std(vals)) or 1.0
            low_exp = max(0.0, mean_v - 1.8 * std_v)
            high_exp = mean_v + 1.8 * std_v

            iso = IsolationForest(contamination=0.06, random_state=42)
            preds = iso.fit_predict(vals.reshape(-1, 1))

            for r, val, pred in zip(weekly_rows, vals, preds):
                z = (val - mean_v) / std_v
                if abs(z) >= 1.9 or pred == -1:
                    direction = "spike" if val > mean_v else "drop"
                    sev = "high" if abs(z) >= 2.5 else "medium"
                    method = "Z-Score + Isolation Forest" if pred == -1 and abs(z) >= 1.9 else (
                        "Isolation Forest" if pred == -1 else "Z-Score Threshold"
                    )
                    detected.append(
                        {
                            "metric_name": f"Weekly Application Volume ({direction})",
                            "dimension_type": "time_period",
                            "dimension_value": f"Week of {r['wk'].isoformat()}",
                            "period_label": r["wk"].strftime("%b %d, %Y"),
                            "detected_value": round(float(val), 1),
                            "expected_low": round(low_exp, 1),
                            "expected_high": round(high_exp, 1),
                            "deviation_score": round(abs(float(z)), 2),
                            "detection_method": method,
                            "severity": sev,
                            "explanation": (
                                f"Observed {int(val)} applications compared to expected range "
                                f"{low_exp:.0f}–{high_exp:.0f} (mean {mean_v:.0f}). "
                                "Investigate campaign launches, job board changes, or duplicate imports."
                            ),
                        }
                    )

        # 2. Abnormally long stage durations by department (Rule + IQR threshold)
        stage_dept_rows = conn.execute(
            text(
                """
                SELECT
                    j.department,
                    e.stage_name,
                    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY e.duration_days)::float AS median_days,
                    COUNT(*)::int AS cnt
                FROM application_stage_events e
                JOIN applications a ON a.application_id = e.application_id
                JOIN job_openings j ON j.job_id = a.job_id
                WHERE e.stage_name <> 'Hired' AND e.duration_days IS NOT NULL
                GROUP BY j.department, e.stage_name
                HAVING COUNT(*) >= 30
                """
            )
        ).mappings().all()

        stage_baseline: dict[str, list[float]] = {}
        for r in stage_dept_rows:
            stage_baseline.setdefault(r["stage_name"], []).append(float(r["median_days"]))

        for r in stage_dept_rows:
            peers = stage_baseline[r["stage_name"]]
            base_med = float(np.median(peers))
            val = float(r["median_days"])
            if base_med > 0 and val >= base_med * 1.32 and val >= 7.0:
                detected.append(
                    {
                        "metric_name": "Stage Processing Delay",
                        "dimension_type": "department_stage",
                        "dimension_value": f"{r['department']} · {r['stage_name']}",
                        "period_label": "Trailing 12 months",
                        "detected_value": round(val, 1),
                        "expected_low": round(base_med * 0.7, 1),
                        "expected_high": round(base_med * 1.25, 1),
                        "deviation_score": round(val / base_med, 2),
                        "detection_method": "Rule-Based Peer Ratio",
                        "severity": "high" if val >= base_med * 1.55 else "medium",
                        "explanation": (
                            f"Median {r['stage_name']} duration in {r['department']} is {val:.1f} days "
                            f"vs. cross-department baseline of {base_med:.1f} days. Review interviewer capacity or scheduling lag."
                        ),
                    }
                )

        # 3. High rejection rate by recruitment source
        src_rows = conn.execute(
            text(
                """
                SELECT
                    rs.source_name,
                    COUNT(*)::int AS total,
                    COUNT(*) FILTER (WHERE o.final_outcome = 'Rejected')::int AS rejected
                FROM applications a
                JOIN recruitment_sources rs ON rs.source_id = a.source_id
                LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
                GROUP BY rs.source_name
                HAVING COUNT(*) >= 100
                """
            )
        ).mappings().all()

        if src_rows:
            rates = np.array([r["rejected"] / r["total"] * 100.0 for r in src_rows])
            mean_r = float(np.mean(rates))
            std_r = float(np.std(rates)) or 1.0
            for r, rate in zip(src_rows, rates):
                if rate >= mean_r + 1.25 * std_r:
                    detected.append(
                        {
                            "metric_name": "Channel Rejection Rate",
                            "dimension_type": "recruitment_source",
                            "dimension_value": r["source_name"],
                            "period_label": "Trailing 12 months",
                            "detected_value": round(float(rate), 1),
                            "expected_low": round(max(0.0, mean_r - std_r), 1),
                            "expected_high": round(min(100.0, mean_r + std_r), 1),
                            "deviation_score": round((float(rate) - mean_r) / std_r, 2),
                            "detection_method": "Statistical Threshold",
                            "severity": "medium",
                            "explanation": (
                                f"{r['source_name']} shows a {rate:.1f}% rejection rate "
                                f"(average across channels: {mean_r:.1f}%). Investigate targeting criteria or screening alignment."
                            ),
                        }
                    )

        # 4. Out-of-range assessment scores requiring investigation
        flagged_scores = conn.execute(
            text("SELECT COUNT(*)::int FROM assessments WHERE is_score_flagged = TRUE")
        ).scalar_one()
        if flagged_scores > 0:
            detected.append(
                {
                    "metric_name": "Invalid Assessment Score Range",
                    "dimension_type": "data_integrity",
                    "dimension_value": "Assessments (0–100 scale)",
                    "period_label": "Current Database",
                    "detected_value": float(flagged_scores),
                    "expected_low": 0.0,
                    "expected_high": 0.0,
                    "deviation_score": float(flagged_scores),
                    "detection_method": "Rule-Based Scale Check",
                    "severity": "high",
                    "explanation": (
                        f"Detected {flagged_scores} assessment records outside the valid 0–100 score range. "
                        "These rows are excluded from averages until corrected at source."
                    ),
                }
            )

    # Persist idempotently
    with get_connection() as conn:
        for item in detected:
            conn.execute(
                text(
                    """
                    INSERT INTO anomalies (
                        metric_name, dimension_type, dimension_value, period_label,
                        detected_value, expected_low, expected_high, deviation_score,
                        detection_method, severity, explanation
                    )
                    VALUES (
                        :metric_name, :dimension_type, :dimension_value, :period_label,
                        :detected_value, :expected_low, :expected_high, :deviation_score,
                        :detection_method, :severity, :explanation
                    )
                    ON CONFLICT (metric_name, dimension_type, dimension_value, period_label, detection_method)
                    DO UPDATE SET
                        detected_value = EXCLUDED.detected_value,
                        expected_low = EXCLUDED.expected_low,
                        expected_high = EXCLUDED.expected_high,
                        deviation_score = EXCLUDED.deviation_score,
                        severity = EXCLUDED.severity,
                        explanation = EXCLUDED.explanation,
                        detected_at = NOW()
                    """
                ),
                item,
            )

    return {"detected_count": len(detected), "anomalies": detected}


def get_data_quality_and_anomalies() -> dict[str, Any]:
    with get_engine().connect() as conn:
        batches = conn.execute(
            text(
                """
                SELECT
                    batch_id, file_name, file_type, status, total_rows, valid_rows,
                    corrected_rows, flagged_rows, rejected_rows, duplicate_rows,
                    quality_score::float AS quality_score, is_synthetic,
                    summary_notes, imported_by, created_at, completed_at
                FROM import_batches
                ORDER BY created_at DESC
                LIMIT 25
                """
            )
        ).mappings().all()

        issues = conn.execute(
            text(
                """
                SELECT
                    issue_id, batch_id, row_number, record_ref, entity_type, field_name,
                    issue_category, action_taken, severity, raw_value, cleaned_value,
                    description, resolved, detected_at
                FROM data_quality_issues
                ORDER BY detected_at DESC
                LIMIT 100
                """
            )
        ).mappings().all()

        category_summary = conn.execute(
            text(
                """
                SELECT issue_category, action_taken, COUNT(*)::int AS count
                FROM data_quality_issues
                GROUP BY issue_category, action_taken
                ORDER BY count DESC
                """
            )
        ).mappings().all()

        anomalies = conn.execute(
            text(
                """
                SELECT
                    anomaly_id, metric_name, dimension_type, dimension_value, period_label,
                    detected_value::float AS detected_value,
                    expected_low::float AS expected_low,
                    expected_high::float AS expected_high,
                    deviation_score::float AS deviation_score,
                    detection_method, severity, explanation, status, detected_at
                FROM anomalies
                ORDER BY
                    CASE severity WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
                    detected_at DESC
                """
            )
        ).mappings().all()

        totals = conn.execute(
            text(
                """
                SELECT
                    COALESCE(SUM(total_rows), 0)::int AS total_processed,
                    COALESCE(SUM(corrected_rows), 0)::int AS corrected,
                    COALESCE(SUM(flagged_rows), 0)::int AS flagged,
                    COALESCE(SUM(rejected_rows), 0)::int AS rejected,
                    COALESCE(SUM(duplicate_rows), 0)::int AS duplicates,
                    COALESCE(ROUND(AVG(quality_score)::numeric, 2), 100)::float AS avg_quality_score
                FROM import_batches
                """
            )
        ).mappings().one()

    return {
        "summary": {
            **dict(totals),
            "open_anomalies": sum(1 for a in anomalies if a["status"] == "Needs Investigation"),
            "total_anomalies": len(anomalies),
        },
        "batches": [
            {
                **dict(b),
                "batch_id": str(b["batch_id"]),
                "created_at": b["created_at"].isoformat(),
                "completed_at": b["completed_at"].isoformat() if b["completed_at"] else None,
            }
            for b in batches
        ],
        "issues": [
            {
                **dict(i),
                "issue_id": str(i["issue_id"]),
                "batch_id": str(i["batch_id"]) if i["batch_id"] else None,
                "detected_at": i["detected_at"].isoformat(),
            }
            for i in issues
        ],
        "category_breakdown": [dict(c) for c in category_summary],
        "anomalies": [
            {
                **dict(a),
                "anomaly_id": str(a["anomaly_id"]),
                "detected_at": a["detected_at"].isoformat(),
            }
            for a in anomalies
        ],
    }

