-- TalentScope PostgreSQL Schema
-- Normalized recruitment analytics schema supporting FR-01 through FR-11.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Import Batches (FR-01, FR-02, FR-11)
CREATE TABLE IF NOT EXISTS import_batches (
    batch_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(16) NOT NULL CHECK (file_type IN ('csv', 'xlsx', 'synthetic_seed')),
    file_hash VARCHAR(64) NOT NULL UNIQUE,
    dataset_type VARCHAR(64) NOT NULL DEFAULT 'applications',
    status VARCHAR(32) NOT NULL CHECK (status IN ('processing', 'completed', 'completed_with_warnings', 'failed', 'duplicate_skipped')),
    total_rows INTEGER NOT NULL DEFAULT 0,
    valid_rows INTEGER NOT NULL DEFAULT 0,
    corrected_rows INTEGER NOT NULL DEFAULT 0,
    flagged_rows INTEGER NOT NULL DEFAULT 0,
    rejected_rows INTEGER NOT NULL DEFAULT 0,
    duplicate_rows INTEGER NOT NULL DEFAULT 0,
    quality_score NUMERIC(5, 2),
    raw_file_path TEXT,
    columns_detected JSONB DEFAULT '[]'::jsonb,
    summary_notes TEXT,
    error_message TEXT,
    is_synthetic BOOLEAN NOT NULL DEFAULT FALSE,
    imported_by VARCHAR(100) DEFAULT 'system',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- Raw uploaded rows preserved separately from cleaned tables (FR-01 #6)
CREATE TABLE IF NOT EXISTS raw_import_records (
    raw_id BIGSERIAL PRIMARY KEY,
    batch_id UUID NOT NULL REFERENCES import_batches(batch_id) ON DELETE CASCADE,
    row_number INTEGER NOT NULL,
    raw_payload JSONB NOT NULL,
    processing_status VARCHAR(32) NOT NULL DEFAULT 'pending'
        CHECK (processing_status IN ('pending', 'accepted', 'corrected', 'flagged', 'rejected', 'duplicate')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_raw_import_batch ON raw_import_records(batch_id);

-- 2. Recruitment Sources (FR-06)
CREATE TABLE IF NOT EXISTS recruitment_sources (
    source_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_code VARCHAR(64) NOT NULL UNIQUE,
    source_name VARCHAR(120) NOT NULL UNIQUE,
    source_category VARCHAR(64) NOT NULL,
    annual_budget NUMERIC(12, 2) DEFAULT 0,
    cost_per_hire_estimate NUMERIC(10, 2),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Job Openings (FR-03, FR-05)
CREATE TABLE IF NOT EXISTS job_openings (
    job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_code VARCHAR(64) NOT NULL UNIQUE,
    title VARCHAR(180) NOT NULL,
    department VARCHAR(100) NOT NULL,
    location VARCHAR(120) NOT NULL,
    employment_type VARCHAR(40) NOT NULL DEFAULT 'Full-time',
    seniority_level VARCHAR(40) NOT NULL DEFAULT 'Mid',
    status VARCHAR(32) NOT NULL CHECK (status IN ('open', 'closed', 'paused', 'filled')),
    target_hires INTEGER NOT NULL DEFAULT 1 CHECK (target_hires > 0),
    hiring_manager VARCHAR(120),
    opened_date DATE NOT NULL,
    closed_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_jobs_department ON job_openings(department);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON job_openings(status);

-- 4. Candidates (FR-03)
CREATE TABLE IF NOT EXISTS candidates (
    candidate_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_code VARCHAR(64) NOT NULL UNIQUE,
    full_name VARCHAR(180) NOT NULL,
    email VARCHAR(255),
    experience_years NUMERIC(4, 1) CHECK (experience_years IS NULL OR (experience_years >= 0 AND experience_years <= 50)),
    location VARCHAR(120),
    education_level VARCHAR(64),
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    batch_id UUID REFERENCES import_batches(batch_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_candidates_email ON candidates(email);

-- 5. Applications (FR-03, FR-04, FR-05)
CREATE TABLE IF NOT EXISTS applications (
    application_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_code VARCHAR(64) NOT NULL UNIQUE,
    candidate_id UUID NOT NULL REFERENCES candidates(candidate_id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES job_openings(job_id) ON DELETE CASCADE,
    source_id UUID REFERENCES recruitment_sources(source_id) ON DELETE SET NULL,
    application_date DATE NOT NULL,
    current_stage VARCHAR(40) NOT NULL CHECK (current_stage IN (
        'Applied',
        'Resume Screening',
        'Assessment',
        'Technical Interview',
        'HR Interview',
        'Offer Extended',
        'Hired'
    )),
    application_status VARCHAR(32) NOT NULL CHECK (application_status IN (
        'Active', 'Hired', 'Rejected', 'Withdrawn', 'Offer Declined'
    )),
    is_qualified BOOLEAN NOT NULL DEFAULT FALSE,
    has_data_warning BOOLEAN NOT NULL DEFAULT FALSE,
    batch_id UUID REFERENCES import_batches(batch_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_apps_date ON applications(application_date);
CREATE INDEX IF NOT EXISTS idx_apps_job ON applications(job_id);
CREATE INDEX IF NOT EXISTS idx_apps_source ON applications(source_id);
CREATE INDEX IF NOT EXISTS idx_apps_stage ON applications(current_stage);
CREATE INDEX IF NOT EXISTS idx_apps_status ON applications(application_status);
CREATE INDEX IF NOT EXISTS idx_apps_candidate_job ON applications(candidate_id, job_id);

-- Stage progression events for exact cohort funnel & stage duration metrics (FR-05, FR-08)
CREATE TABLE IF NOT EXISTS application_stage_events (
    event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id UUID NOT NULL REFERENCES applications(application_id) ON DELETE CASCADE,
    stage_name VARCHAR(40) NOT NULL CHECK (stage_name IN (
        'Applied',
        'Resume Screening',
        'Assessment',
        'Technical Interview',
        'HR Interview',
        'Offer Extended',
        'Hired'
    )),
    stage_order SMALLINT NOT NULL CHECK (stage_order BETWEEN 1 AND 7),
    entered_at TIMESTAMPTZ NOT NULL,
    exited_at TIMESTAMPTZ,
    stage_outcome VARCHAR(32) NOT NULL CHECK (stage_outcome IN ('in_progress', 'passed', 'rejected', 'withdrawn', 'declined')),
    duration_days NUMERIC(8, 2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (application_id, stage_name)
);
CREATE INDEX IF NOT EXISTS idx_stage_events_app ON application_stage_events(application_id);
CREATE INDEX IF NOT EXISTS idx_stage_events_stage ON application_stage_events(stage_name, stage_order);
CREATE INDEX IF NOT EXISTS idx_stage_events_entered ON application_stage_events(entered_at);

-- 6. Assessments (FR-07)
CREATE TABLE IF NOT EXISTS assessments (
    assessment_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_code VARCHAR(64) NOT NULL UNIQUE,
    application_id UUID NOT NULL REFERENCES applications(application_id) ON DELETE CASCADE,
    assessment_type VARCHAR(64) NOT NULL,
    assigned_date DATE NOT NULL,
    completed_date DATE,
    completion_status VARCHAR(32) NOT NULL CHECK (completion_status IN ('Completed', 'Pending', 'Expired', 'Skipped')),
    score NUMERIC(6, 2),
    max_score NUMERIC(6, 2) NOT NULL DEFAULT 100,
    passed BOOLEAN,
    is_score_flagged BOOLEAN NOT NULL DEFAULT FALSE,
    batch_id UUID REFERENCES import_batches(batch_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_assessments_app ON assessments(application_id);
CREATE INDEX IF NOT EXISTS idx_assessments_score ON assessments(score);

-- 7. Interviews (FR-07, FR-08)
CREATE TABLE IF NOT EXISTS interviews (
    interview_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    interview_code VARCHAR(64) NOT NULL UNIQUE,
    application_id UUID NOT NULL REFERENCES applications(application_id) ON DELETE CASCADE,
    interview_stage VARCHAR(40) NOT NULL CHECK (interview_stage IN ('Technical Interview', 'HR Interview')),
    scheduled_date DATE NOT NULL,
    completed_date DATE,
    interviewer_name VARCHAR(120),
    interview_status VARCHAR(32) NOT NULL CHECK (interview_status IN ('Completed', 'Scheduled', 'No Show', 'Cancelled')),
    rating NUMERIC(3, 2) CHECK (rating IS NULL OR (rating >= 1 AND rating <= 5)),
    outcome VARCHAR(32) CHECK (outcome IN ('Pass', 'Fail', 'On Hold', 'Pending')),
    batch_id UUID REFERENCES import_batches(batch_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_interviews_app ON interviews(application_id);
CREATE INDEX IF NOT EXISTS idx_interviews_stage ON interviews(interview_stage);

-- 8. Hiring Outcomes (FR-03, FR-04, FR-08)
CREATE TABLE IF NOT EXISTS hiring_outcomes (
    outcome_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id UUID NOT NULL UNIQUE REFERENCES applications(application_id) ON DELETE CASCADE,
    final_outcome VARCHAR(32) NOT NULL CHECK (final_outcome IN ('Hired', 'Rejected', 'Withdrawn', 'Offer Declined', 'In Pipeline')),
    offer_extended_date DATE,
    offer_response_date DATE,
    offer_accepted BOOLEAN,
    hire_date DATE,
    rejection_stage VARCHAR(40),
    rejection_reason VARCHAR(160),
    total_time_to_hire_days NUMERIC(8, 2),
    time_to_first_interview_days NUMERIC(8, 2),
    time_to_assessment_days NUMERIC(8, 2),
    interview_to_offer_days NUMERIC(8, 2),
    offer_to_acceptance_days NUMERIC(8, 2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_outcomes_final ON hiring_outcomes(final_outcome);
CREATE INDEX IF NOT EXISTS idx_outcomes_hire_date ON hiring_outcomes(hire_date);

-- 9. Data Quality Issues (FR-02)
CREATE TABLE IF NOT EXISTS data_quality_issues (
    issue_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    batch_id UUID REFERENCES import_batches(batch_id) ON DELETE CASCADE,
    row_number INTEGER,
    record_ref VARCHAR(120),
    entity_type VARCHAR(64) NOT NULL,
    field_name VARCHAR(64) NOT NULL,
    issue_category VARCHAR(64) NOT NULL CHECK (issue_category IN (
        'duplicate', 'missing_value', 'invalid_format', 'invalid_range',
        'normalized_value', 'status_inconsistency', 'referential_integrity'
    )),
    action_taken VARCHAR(32) NOT NULL CHECK (action_taken IN ('corrected', 'flagged', 'rejected', 'deduplicated')),
    severity VARCHAR(16) NOT NULL CHECK (severity IN ('low', 'medium', 'high')),
    raw_value TEXT,
    cleaned_value TEXT,
    description TEXT NOT NULL,
    resolved BOOLEAN NOT NULL DEFAULT FALSE,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_dq_issues_batch ON data_quality_issues(batch_id);
CREATE INDEX IF NOT EXISTS idx_dq_issues_category ON data_quality_issues(issue_category);
CREATE INDEX IF NOT EXISTS idx_dq_issues_severity ON data_quality_issues(severity);

-- 10. Anomaly Records (FR-09)
CREATE TABLE IF NOT EXISTS anomalies (
    anomaly_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    metric_name VARCHAR(120) NOT NULL,
    dimension_type VARCHAR(64) NOT NULL,
    dimension_value VARCHAR(160) NOT NULL,
    period_label VARCHAR(64) NOT NULL,
    detected_value NUMERIC(12, 4) NOT NULL,
    expected_low NUMERIC(12, 4) NOT NULL,
    expected_high NUMERIC(12, 4) NOT NULL,
    deviation_score NUMERIC(8, 3),
    detection_method VARCHAR(64) NOT NULL,
    severity VARCHAR(16) NOT NULL CHECK (severity IN ('low', 'medium', 'high')),
    explanation TEXT NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'Needs Investigation'
        CHECK (status IN ('Needs Investigation', 'Reviewed', 'Expected Variance', 'Resolved')),
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (metric_name, dimension_type, dimension_value, period_label, detection_method)
);
CREATE INDEX IF NOT EXISTS idx_anomalies_status ON anomalies(status);
CREATE INDEX IF NOT EXISTS idx_anomalies_severity ON anomalies(severity);

-- 11. Saved Reports Metadata (FR-10)
CREATE TABLE IF NOT EXISTS generated_reports (
    report_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_type VARCHAR(64) NOT NULL,
    report_format VARCHAR(16) NOT NULL CHECK (report_format IN ('csv', 'pdf')),
    period_label VARCHAR(64),
    filters_json JSONB DEFAULT '{}'::jsonb,
    file_name VARCHAR(255) NOT NULL,
    row_count INTEGER DEFAULT 0,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

