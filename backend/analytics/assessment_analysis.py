"""Assessment & interview statistical analytics (FR-07)."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats
from sqlalchemy import text

from database.connection import get_engine
from preprocessing.transformations import build_filter_clauses, safe_rate


def get_assessment_analysis(filters: dict[str, Any]) -> dict[str, Any]:
    where_sql, params = build_filter_clauses(filters)

    summary_q = text(
        f"""
        SELECT
            COUNT(ass.assessment_id)::int AS total_assigned,
            COUNT(ass.assessment_id) FILTER (WHERE ass.completion_status = 'Completed')::int AS completed_count,
            COUNT(ass.assessment_id) FILTER (WHERE ass.is_score_flagged)::int AS flagged_scores_excluded,
            COALESCE(ROUND(AVG(ass.score) FILTER (WHERE ass.completion_status = 'Completed' AND NOT ass.is_score_flagged)::numeric, 1), 0)::float AS avg_score,
            COALESCE(ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY ass.score) FILTER (WHERE ass.completion_status = 'Completed' AND NOT ass.is_score_flagged))::numeric, 1), 0)::float AS median_score,
            COUNT(ass.assessment_id) FILTER (WHERE ass.passed = TRUE AND NOT ass.is_score_flagged)::int AS passed_count
        FROM assessments ass
        JOIN applications a ON a.application_id = ass.application_id
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
        """
    )

    scores_q = text(
        f"""
        SELECT
            ass.score::float AS score,
            j.department,
            j.title AS job_title,
            iv.rating::float AS interview_rating,
            iv.outcome AS interview_outcome
        FROM assessments ass
        JOIN applications a ON a.application_id = ass.application_id
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        LEFT JOIN LATERAL (
            SELECT rating, outcome
            FROM interviews
            WHERE application_id = a.application_id
              AND interview_status = 'Completed'
            ORDER BY CASE WHEN interview_stage = 'Technical Interview' THEN 1 ELSE 2 END
            LIMIT 1
        ) iv ON TRUE
        WHERE {where_sql}
          AND ass.completion_status = 'Completed'
          AND NOT ass.is_score_flagged
          AND ass.score IS NOT NULL
        """
    )

    interview_q = text(
        f"""
        SELECT
            iv.interview_stage,
            COUNT(*)::int AS total_interviews,
            COUNT(*) FILTER (WHERE iv.interview_status = 'Completed')::int AS completed,
            COUNT(*) FILTER (WHERE iv.outcome = 'Pass')::int AS passed,
            COUNT(*) FILTER (WHERE iv.outcome = 'Fail')::int AS failed,
            COUNT(*) FILTER (WHERE iv.interview_status = 'No Show')::int AS no_shows,
            COALESCE(ROUND(AVG(iv.rating) FILTER (WHERE iv.rating IS NOT NULL)::numeric, 2), 0)::float AS avg_rating
        FROM interviews iv
        JOIN applications a ON a.application_id = iv.application_id
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
        GROUP BY iv.interview_stage
        ORDER BY CASE WHEN iv.interview_stage = 'Technical Interview' THEN 1 ELSE 2 END
        """
    )

    by_role_q = text(
        f"""
        SELECT
            j.department,
            j.title AS job_title,
            COUNT(ass.assessment_id) FILTER (WHERE ass.completion_status = 'Completed' AND NOT ass.is_score_flagged)::int AS completed_count,
            COALESCE(ROUND(AVG(ass.score) FILTER (WHERE ass.completion_status = 'Completed' AND NOT ass.is_score_flagged)::numeric, 1), 0)::float AS avg_score,
            COUNT(ass.assessment_id) FILTER (WHERE ass.passed = TRUE AND NOT ass.is_score_flagged)::int AS passed_count
        FROM assessments ass
        JOIN applications a ON a.application_id = ass.application_id
        JOIN job_openings j ON j.job_id = a.job_id
        LEFT JOIN recruitment_sources rs ON rs.source_id = a.source_id
        LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
        WHERE {where_sql}
        GROUP BY j.department, j.title
        HAVING COUNT(ass.assessment_id) FILTER (WHERE ass.completion_status = 'Completed' AND NOT ass.is_score_flagged) >= 5
        ORDER BY avg_score DESC
        LIMIT 12
        """
    )

    with get_engine().connect() as conn:
        summary = dict(conn.execute(summary_q, params).mappings().one())
        score_rows = conn.execute(scores_q, params).mappings().all()
        interview_rows = conn.execute(interview_q, params).mappings().all()
        role_rows = conn.execute(by_role_q, params).mappings().all()

    # Build 10-point histogram bins
    bins = [(i, i + 10) for i in range(0, 100, 10)]
    histogram = []
    valid_scores = [float(r["score"]) for r in score_rows if 0 <= float(r["score"]) <= 100]
    for lo, hi in bins:
        cnt = sum(1 for s in valid_scores if (lo <= s < hi) or (hi == 100 and s == 100))
        histogram.append({"range": f"{lo}-{hi}", "min": lo, "max": hi, "count": cnt})

    # Score band vs interview pass rate
    bands = [("0-49", 0, 50), ("50-64", 50, 65), ("65-79", 65, 80), ("80-100", 80, 101)]
    band_outcomes = []
    for label, lo, hi in bands:
        subset = [r for r in score_rows if r["interview_outcome"] in ("Pass", "Fail") and lo <= float(r["score"]) < hi]
        passed_iv = sum(1 for r in subset if r["interview_outcome"] == "Pass")
        avg_rating = (
            round(float(np.mean([r["interview_rating"] for r in subset if r["interview_rating"] is not None])), 2)
            if any(r["interview_rating"] is not None for r in subset)
            else None
        )
        band_outcomes.append(
            {
                "score_band": label,
                "interviewed": len(subset),
                "passed": passed_iv,
                "pass_rate_pct": safe_rate(passed_iv, len(subset)),
                "avg_interview_rating": avg_rating,
            }
        )

    # Pearson & Spearman correlation between assessment score and interview rating
    paired = [(float(r["score"]), float(r["interview_rating"])) for r in score_rows if r["interview_rating"] is not None]
    correlation: dict[str, Any] = {
        "sample_size": len(paired),
        "pearson_r": None,
        "pearson_p": None,
        "spearman_rho": None,
        "spearman_p": None,
        "interpretation": "Insufficient paired data for correlation analysis.",
        "caveat": "Correlation measures statistical association only and does not imply causation or measure total candidate quality.",
    }
    if len(paired) >= 10:
        xs = np.array([p[0] for p in paired])
        ys = np.array([p[1] for p in paired])
        pr, pp = stats.pearsonr(xs, ys)
        sr, sp = stats.spearmanr(xs, ys)
        abs_r = abs(float(pr))
        strength = "weak" if abs_r < 0.3 else ("moderate" if abs_r < 0.6 else "strong")
        direction = "positive" if pr >= 0 else "negative"
        correlation.update(
            {
                "pearson_r": round(float(pr), 3),
                "pearson_p": round(float(pp), 5),
                "spearman_rho": round(float(sr), 3),
                "spearman_p": round(float(sp), 5),
                "interpretation": f"{strength.capitalize()} {direction} linear association (r = {pr:.2f}, n = {len(paired)}).",
            }
        )

    # Sample scatter points (max 250 for responsive charting)
    scatter = [
        {"score": round(x, 1), "rating": round(y, 2)}
        for x, y in paired[:250]
    ]

    return {
        "summary": {
            **summary,
            "completion_rate_pct": safe_rate(summary["completed_count"], summary["total_assigned"]),
            "pass_rate_pct": safe_rate(summary["passed_count"], summary["completed_count"]),
        },
        "distribution": histogram,
        "score_band_outcomes": band_outcomes,
        "correlation": correlation,
        "scatter_sample": scatter,
        "interviews_by_stage": [
            {
                "stage": r["interview_stage"],
                "total": r["total_interviews"],
                "completed": r["completed"],
                "passed": r["passed"],
                "failed": r["failed"],
                "no_shows": r["no_shows"],
                "pass_rate_pct": safe_rate(r["passed"], r["completed"]),
                "avg_rating": float(r["avg_rating"]),
            }
            for r in interview_rows
        ],
        "by_role": [
            {
                "department": r["department"],
                "job_title": r["job_title"],
                "completed_count": r["completed_count"],
                "avg_score": float(r["avg_score"]),
                "pass_rate_pct": safe_rate(r["passed_count"], r["completed_count"]),
            }
            for r in role_rows
        ],
    }

