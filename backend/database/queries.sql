-- TalentScope Analytical SQL Queries
-- Reference library of documented recruitment analytics queries (NFR-04).

-- 1. Core KPI Summary
-- Calculates application counts, pipeline volume, interview/selection/offer acceptance rates,
-- average & median time to hire, and candidate drop-off rate.
WITH base_apps AS (
    SELECT
        a.application_id,
        a.application_date,
        a.current_stage,
        a.application_status,
        o.final_outcome,
        o.offer_extended_date,
        o.offer_accepted,
        o.total_time_to_hire_days,
        EXISTS (
            SELECT 1 FROM application_stage_events e
            WHERE e.application_id = a.application_id
              AND e.stage_name IN ('Technical Interview', 'HR Interview')
        ) AS was_interviewed
    FROM applications a
    LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
)
SELECT
    COUNT(*) AS total_applications,
    COUNT(*) FILTER (WHERE application_status = 'Active') AS candidates_in_pipeline,
    COUNT(*) FILTER (WHERE was_interviewed) AS interviewed_count,
    COUNT(*) FILTER (WHERE final_outcome = 'Hired') AS hired_count,
    COUNT(*) FILTER (WHERE offer_extended_date IS NOT NULL) AS offers_extended,
    COUNT(*) FILTER (WHERE offer_accepted = TRUE) AS offers_accepted,
    COUNT(*) FILTER (WHERE final_outcome IN ('Rejected', 'Withdrawn', 'Offer Declined')) AS dropped_count,
    ROUND(AVG(total_time_to_hire_days) FILTER (WHERE final_outcome = 'Hired'), 1) AS avg_time_to_hire_days,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_time_to_hire_days) FILTER (WHERE final_outcome = 'Hired')::numeric, 1) AS median_time_to_hire_days
FROM base_apps;

-- 2. Cohort-Consistent 7-Stage Recruitment Funnel
SELECT
    stage_order,
    stage_name,
    COUNT(DISTINCT application_id) AS candidates_reached,
    COUNT(DISTINCT application_id) FILTER (WHERE stage_outcome = 'passed') AS passed_count,
    COUNT(DISTINCT application_id) FILTER (WHERE stage_outcome IN ('rejected', 'withdrawn', 'declined')) AS dropped_count,
    ROUND(AVG(duration_days), 1) AS avg_stage_days,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY duration_days)::numeric, 1) AS median_stage_days
FROM application_stage_events
GROUP BY stage_order, stage_name
ORDER BY stage_order;

-- 3. Recruitment Channel Effectiveness Comparison
SELECT
    rs.source_name,
    rs.source_category,
    COUNT(a.application_id) AS total_applications,
    COUNT(*) FILTER (WHERE a.is_qualified) AS qualified_applications,
    COUNT(*) FILTER (WHERE EXISTS (
        SELECT 1 FROM application_stage_events e
        WHERE e.application_id = a.application_id AND e.stage_name = 'Technical Interview'
    )) AS interviewed_count,
    COUNT(*) FILTER (WHERE o.offer_extended_date IS NOT NULL) AS offers_extended,
    COUNT(*) FILTER (WHERE o.final_outcome = 'Hired') AS hired_count,
    ROUND(AVG(o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired'), 1) AS avg_time_to_hire_days,
    rs.cost_per_hire_estimate
FROM recruitment_sources rs
LEFT JOIN applications a ON a.source_id = rs.source_id
LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
GROUP BY rs.source_id, rs.source_name, rs.source_category, rs.cost_per_hire_estimate
ORDER BY total_applications DESC;

-- 4. Assessment Score vs Interview Outcome by Department
SELECT
    j.department,
    j.title AS job_title,
    COUNT(ass.assessment_id) AS assessments_total,
    COUNT(ass.assessment_id) FILTER (WHERE ass.completion_status = 'Completed') AS completed_count,
    ROUND(AVG(ass.score) FILTER (WHERE ass.completion_status = 'Completed' AND NOT ass.is_score_flagged), 1) AS avg_score,
    COUNT(ass.assessment_id) FILTER (WHERE ass.passed = TRUE) AS passed_count
FROM assessments ass
JOIN applications a ON a.application_id = ass.application_id
JOIN job_openings j ON j.job_id = a.job_id
GROUP BY j.department, j.title
ORDER BY avg_score DESC NULLS LAST;

-- 5. Monthly Application & Hiring Volume Trend
SELECT
    DATE_TRUNC('month', a.application_date)::date AS month,
    COUNT(*) AS applications,
    COUNT(*) FILTER (WHERE o.final_outcome = 'Hired') AS hired,
    COUNT(*) FILTER (WHERE o.final_outcome = 'Rejected') AS rejected,
    COUNT(*) FILTER (WHERE o.final_outcome = 'Withdrawn') AS withdrawn,
    ROUND(AVG(o.total_time_to_hire_days) FILTER (WHERE o.final_outcome = 'Hired'), 1) AS avg_tth
FROM applications a
LEFT JOIN hiring_outcomes o ON o.application_id = a.application_id
GROUP BY 1
ORDER BY 1;

-- 6. Data Quality Summary by Issue Category and Action
SELECT
    issue_category,
    action_taken,
    severity,
    COUNT(*) AS issue_count
FROM data_quality_issues
GROUP BY issue_category, action_taken, severity
ORDER BY issue_count DESC;

