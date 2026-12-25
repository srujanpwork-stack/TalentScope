export interface DashboardFilters {
  start_date?: string
  end_date?: string
  department?: string
  job_id?: string
  source?: string
  stage?: string
  outcome?: string
}

export interface FilterOptions {
  departments: string[]
  jobs: { job_code: string; title: string; department: string; status: string }[]
  sources: string[]
  stages: string[]
  outcomes: string[]
  min_date: string | null
  max_date: string | null
}

export interface KpiCardItem {
  key: string
  label: string
  value: number
  previous_value: number | null
  delta_pct: number | null
  unit: string
  higher_is_better: boolean
  period_label: string
  definition: string
  subtitle: string
}

export interface OverviewResponse {
  kpis: {
    period_label: string
    has_comparison: boolean
    summary: Record<string, number>
    kpis: KpiCardItem[]
  }
  trends: {
    period: string
    label: string
    applications: number
    interviewed: number
    hired: number
    dropped: number
    avg_tth: number
  }[]
  funnel_preview: FunnelStage[]
  largest_dropoff: {
    from_stage: string
    to_stage: string
    dropoff_pct: number
    candidates_lost: number
  } | null
  channels_preview: ChannelItem[]
  quality_summary: QualitySummary
  top_anomalies: AnomalyItem[]
  data_notice: string
}

export interface ApplicationRow {
  application_code: string
  candidate_code: string
  full_name: string
  experience_years: number | null
  job_code: string
  job_title: string
  department: string
  source_name: string
  application_date: string
  current_stage: string
  application_status: string
  final_outcome: string
  time_to_hire_days: number | null
  assessment_score: number | null
  is_score_flagged: boolean
  has_data_warning: boolean
}

export interface ApplicationsTableResponse {
  total: number
  limit: number
  offset: number
  rows: ApplicationRow[]
}

export interface FunnelStage {
  stage_order: number
  stage_name: string
  reached: number
  passed: number
  dropped: number
  active_in_stage: number
  conversion_from_prev_pct: number
  dropoff_from_prev_pct: number
  conversion_from_top_pct: number
  dropped_entering_stage: number
  avg_duration_days: number
  median_duration_days: number
}

export interface FunnelResponse {
  cohort_definition: string
  stage_count: number
  active_stage_names: string[]
  skipped_stages: string[]
  has_hired_stage: boolean
  cohort_total: number
  overall_hire_rate_pct: number
  largest_dropoff: {
    from_stage: string
    to_stage: string
    dropoff_pct: number
    candidates_lost: number
  } | null
  stages: FunnelStage[]
  by_job: {
    job_code: string
    title: string
    department: string
    applied: number
    screened: number
    assessed: number
    interviewed: number
    offered: number
    hired: number
    hire_rate_pct: number
    interview_rate_pct: number
  }[]
}

export interface ChannelItem {
  source_name: string
  source_category: string
  total_applications: number
  qualified_applications: number
  qualified_rate_pct: number
  interviewed_count: number
  interview_conversion_pct: number
  offers_extended: number
  selection_rate_pct: number
  hired_count: number
  hiring_conversion_pct: number
  avg_time_to_hire_days: number
  cost_per_hire_usd: number | null
  high_volume_low_conversion: boolean
}

export interface ChannelsResponse {
  total_applications: number
  total_hired: number
  benchmark_hire_rate_pct: number
  top_converting_channel: string | null
  high_volume_low_conversion_channels: string[]
  channels: ChannelItem[]
}

export interface AssessmentResponse {
  summary: {
    total_assigned: number
    completed_count: number
    flagged_scores_excluded: number
    avg_score: number
    median_score: number
    passed_count: number
    completion_rate_pct: number
    pass_rate_pct: number
  }
  distribution: { range: string; min: number; max: number; count: number }[]
  score_band_outcomes: {
    score_band: string
    interviewed: number
    passed: number
    pass_rate_pct: number
    avg_interview_rating: number | null
  }[]
  correlation: {
    sample_size: number
    pearson_r: number | null
    pearson_p: number | null
    spearman_rho: number | null
    spearman_p: number | null
    interpretation: string
    caveat: string
  }
  scatter_sample: { score: number; rating: number }[]
  interviews_by_stage: {
    stage: string
    total: number
    completed: number
    passed: number
    failed: number
    no_shows: number
    pass_rate_pct: number
    avg_rating: number
  }[]
  by_role: {
    department: string
    job_title: string
    completed_count: number
    avg_score: number
    pass_rate_pct: number
  }[]
}

export interface TimeToHireResponse {
  hired_sample: number
  avg_total_days: number
  median_total_days: number
  slowest_stage: string | null
  milestones: { label: string; avg_days: number; median_days: number }[]
  stage_delays: {
    stage_order: number
    stage_name: string
    sample_size: number
    avg_days: number
    median_days: number
    p90_days: number
  }[]
  by_job: {
    job_code: string
    title: string
    department: string
    hired_count: number
    avg_days: number
    median_days: number
  }[]
  by_channel: {
    source_name: string
    hired_count: number
    avg_days: number
    median_days: number
  }[]
  trend: { period: string; label: string; avg_days: number; median_days: number }[]
}

export interface QualitySummary {
  total_processed: number
  corrected: number
  flagged: number
  rejected: number
  duplicates: number
  avg_quality_score: number
  open_anomalies: number
  total_anomalies: number
}

export interface ImportBatch {
  batch_id: string
  file_name: string
  file_type: string
  status: string
  total_rows: number
  valid_rows: number
  corrected_rows: number
  flagged_rows: number
  rejected_rows: number
  duplicate_rows: number
  quality_score: number | null
  is_synthetic: boolean
  summary_notes: string | null
  imported_by: string
  created_at: string
  completed_at: string | null
}

export interface DataQualityIssue {
  issue_id: string
  batch_id: string | null
  row_number: number | null
  record_ref: string | null
  entity_type: string
  field_name: string
  issue_category: string
  action_taken: string
  severity: "low" | "medium" | "high"
  raw_value: string | null
  cleaned_value: string | null
  description: string
  resolved: boolean
  detected_at: string
}

export interface AnomalyItem {
  anomaly_id: string
  metric_name: string
  dimension_type: string
  dimension_value: string
  period_label: string
  detected_value: number
  expected_low: number
  expected_high: number
  deviation_score: number | null
  detection_method: string
  severity: "low" | "medium" | "high"
  explanation: string
  status: string
  detected_at: string
}

export interface QualityResponse {
  summary: QualitySummary
  batches: ImportBatch[]
  issues: DataQualityIssue[]
  category_breakdown: { issue_category: string; action_taken: string; count: number }[]
  anomalies: AnomalyItem[]
}

export interface UploadResult {
  batch_id: string
  status: string
  file_name: string
  message: string
  total_rows: number
  valid_rows: number
  corrected_rows: number
  flagged_rows: number
  rejected_rows: number
  duplicate_rows: number
  quality_score: number | null
  columns_detected: string[]
  issues_logged?: number
  anomalies_checked?: number
}

export interface ReportCatalogResponse {
  reports: { id: string; title: string; description: string }[]
  recent: {
    report_id: string
    report_type: string
    report_format: string
    period_label: string | null
    file_name: string
    row_count: number
    generated_at: string
  }[]
}

export interface DatasetOption {
  key: string
  name: string
  short_label: string
  batch_file_name: string
  source_label: string
  source_url: string | null
  license: string
  records_label: string
  date_range: string
  is_public: boolean
  description: string
  highlights: string[]
  available: boolean
  active: boolean
}

export interface DatasetsResponse {
  active_key: string | null
  active_applications: number
  active_batch: {
    batch_id: string
    file_name: string
    valid_rows: number
    total_rows: number
    quality_score: number | null
    completed_at: string | null
  } | null
  datasets: DatasetOption[]
}

export interface DatasetSwitchResult {
  status: string
  dataset: string
  source: string
  applications?: number
  anomalies_detected?: number
  [key: string]: unknown
}

