import type {
  ApplicationsTableResponse,
  AssessmentResponse,
  ChannelsResponse,
  DashboardFilters,
  DatasetsResponse,
  DatasetSwitchResult,
  FilterOptions,
  FunnelResponse,
  OverviewResponse,
  QualityResponse,
  ReportCatalogResponse,
  TimeToHireResponse,
  UploadResult,
} from "@/lib/types"

const API_BASE = process.env.NEXT_PUBLIC_API_URL || ""

export function buildFilterQuery(filters: DashboardFilters = {}, extra?: Record<string, string | number | undefined>) {
  const params = new URLSearchParams()
  const entries: Record<string, string | number | undefined> = {
    start_date: filters.start_date,
    end_date: filters.end_date,
    department: filters.department && filters.department !== "all" ? filters.department : undefined,
    job_id: filters.job_id && filters.job_id !== "all" ? filters.job_id : undefined,
    source: filters.source && filters.source !== "all" ? filters.source : undefined,
    stage: filters.stage && filters.stage !== "all" ? filters.stage : undefined,
    outcome: filters.outcome && filters.outcome !== "all" ? filters.outcome : undefined,
    ...extra,
  }
  for (const [k, v] of Object.entries(entries)) {
    if (v !== undefined && v !== null && String(v).length > 0) {
      params.set(k, String(v))
    }
  }
  const qs = params.toString()
  return qs ? `?${qs}` : ""
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
  })
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (body?.detail) detail = body.detail
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  getFilters: () => fetchJson<FilterOptions>("/api/filters"),

  getOverview: (filters: DashboardFilters, granularity: "week" | "month" = "month") =>
    fetchJson<OverviewResponse>(`/api/dashboard/overview${buildFilterQuery(filters, { granularity })}`),

  getApplications: (filters: DashboardFilters, search = "", limit = 15, offset = 0) =>
    fetchJson<ApplicationsTableResponse>(
      `/api/dashboard/applications${buildFilterQuery(filters, {
        search: search || undefined,
        limit,
        offset,
      })}`
    ),

  getFunnel: (filters: DashboardFilters) =>
    fetchJson<FunnelResponse>(`/api/analytics/funnel${buildFilterQuery(filters)}`),

  getChannels: (filters: DashboardFilters) =>
    fetchJson<ChannelsResponse>(`/api/analytics/channels${buildFilterQuery(filters)}`),

  getAssessments: (filters: DashboardFilters) =>
    fetchJson<AssessmentResponse>(`/api/analytics/assessments${buildFilterQuery(filters)}`),

  getTimeToHire: (filters: DashboardFilters) =>
    fetchJson<TimeToHireResponse>(`/api/analytics/time-to-hire${buildFilterQuery(filters)}`),

  getQuality: () => fetchJson<QualityResponse>("/api/quality"),

  updateAnomalyStatus: (id: string, status: string) =>
    fetchJson<{ anomaly_id: string; status: string }>(`/api/anomalies/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),

  uploadDataset: async (file: File, importedBy = "hr_analyst"): Promise<UploadResult> => {
    const form = new FormData()
    form.append("file", file)
    form.append("dataset_type", "applications")
    form.append("imported_by", importedBy)
    return fetchJson<UploadResult>("/api/ingestion/upload", {
      method: "POST",
      body: form,
    })
  },

  getDatasets: () => fetchJson<DatasetsResponse>("/api/datasets"),

  switchDataset: (datasetKey: string) =>
    fetchJson<DatasetSwitchResult>("/api/datasets/switch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dataset_key: datasetKey }),
    }),

  refreshPipeline: () =>
    fetchJson<{ status: string; anomalies_detected: number; message: string }>("/api/pipeline/refresh", {
      method: "POST",
    }),

  getReportCatalog: () => fetchJson<ReportCatalogResponse>("/api/reports/catalog"),

  getExportUrl: (reportType: string, format: "csv" | "pdf", filters: DashboardFilters) =>
    `${API_BASE}/api/reports/export${buildFilterQuery(filters, {
      report_type: reportType,
      format,
    })}`,

  getSampleUrl: (sample: "clean" | "messy") => `${API_BASE}/api/ingestion/sample/${sample}`,
}

