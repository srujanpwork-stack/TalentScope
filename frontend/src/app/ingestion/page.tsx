"use client"

import * as React from "react"
import Link from "next/link"
import {
  AlertCircleIcon,
  CheckCircle2Icon,
  DatabaseIcon,
  DownloadIcon,
  ExternalLinkIcon,
  FileSpreadsheetIcon,
  Loader2Icon,
  UploadCloudIcon,
} from "lucide-react"
import { toast } from "sonner"

import { api } from "@/lib/api"
import type { DatasetsResponse, UploadResult } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import { DashboardShell } from "@/components/dashboard-shell"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

export default function IngestionPage() {
  const { refreshNonce, triggerRefresh, resetFilters } = useFilters()
  const [datasetsInfo, setDatasetsInfo] = React.useState<DatasetsResponse | null>(null)
  const [switchingKey, setSwitchingKey] = React.useState<string | null>(null)
  const [file, setFile] = React.useState<File | null>(null)
  const [importedBy, setImportedBy] = React.useState("hr_analyst")
  const [uploading, setUploading] = React.useState(false)
  const [result, setResult] = React.useState<UploadResult | null>(null)
  const [error, setError] = React.useState<string | null>(null)

  React.useEffect(() => {
    api
      .getDatasets()
      .then(setDatasetsInfo)
      .catch((err) => console.error("Failed to load datasets:", err))
  }, [refreshNonce])

  const handleSwitchDataset = async (key: string, name: string) => {
    setSwitchingKey(key)
    const toastId = toast.loading(`Loading ${name} into PostgreSQL…`)
    try {
      const res = await api.switchDataset(key)
      resetFilters()
      triggerRefresh()
      toast.success(
        `Switched to ${name} (${Number(res.applications ?? 0).toLocaleString()} applications, ${res.anomalies_detected ?? 0} anomalies detected)`,
        { id: toastId }
      )
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to switch dataset", {
        id: toastId,
      })
    } finally {
      setSwitchingKey(null)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!file) return
    setUploading(true)
    setError(null)
    setResult(null)
    try {
      const res = await api.uploadDataset(file, importedBy)
      setResult(res)
      triggerRefresh()
      if (res.status === "duplicate_skipped") {
        toast.warning("Duplicate file detected — ingestion skipped")
      } else {
        toast.success(`Imported ${res.valid_rows} records (quality ${res.quality_score ?? "—"}%)`)
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Upload failed"
      setError(msg)
      toast.error(msg)
    } finally {
      setUploading(false)
    }
  }

  return (
    <DashboardShell
      title="Data Ingestion & Pipeline"
      subtitle="Switch between built-in public datasets without restarting Docker, or upload CSV/XLSX files"
      showFilters={false}
    >
      <div className="px-4 lg:px-6">
        <Card className="border-border/80 shadow-none">
          <CardHeader className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-base font-semibold">
                <DatabaseIcon className="size-4 text-muted-foreground" />
                Dataset Library (Live Switcher)
              </CardTitle>
              <CardDescription>
                Swaps PostgreSQL records and re-runs anomaly detection instantly — no Docker restart needed.
              </CardDescription>
            </div>
            {datasetsInfo && (
              <Badge variant="secondary" className="w-fit font-mono text-[11px] tabular-nums">
                {datasetsInfo.active_applications.toLocaleString()} active applications
              </Badge>
            )}
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 @5xl/main:grid-cols-4">
              {(datasetsInfo?.datasets ?? []).map((ds) => {
                const isActive = ds.active
                const isLoading = switchingKey === ds.key
                return (
                  <div
                    key={ds.key}
                    className={`flex flex-col justify-between rounded-lg border p-3.5 transition-colors ${
                      isActive
                        ? "border-primary/50 bg-primary/5"
                        : "border-border/80 bg-background"
                    }`}
                  >
                    <div className="space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="truncate text-sm font-semibold">{ds.name}</div>
                          <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                            <span>{ds.source_label}</span>
                            <span>·</span>
                            <span>{ds.license}</span>
                            <span>·</span>
                            <span className="tabular-nums">{ds.date_range}</span>
                          </div>
                        </div>
                        {isActive && (
                          <Badge className="shrink-0 gap-1 bg-emerald-600 text-[10px] text-white hover:bg-emerald-600">
                            <CheckCircle2Icon className="size-3" />
                            Active
                          </Badge>
                        )}
                      </div>
                      <p className="text-xs leading-relaxed text-muted-foreground">
                        {ds.description}
                      </p>
                      <div className="flex flex-wrap gap-1">
                        {ds.highlights.map((h) => (
                          <Badge key={h} variant="outline" className="h-5 px-1.5 text-[10px] font-normal">
                            {h}
                          </Badge>
                        ))}
                      </div>
                    </div>

                    <div className="mt-3.5 space-y-2 border-t pt-3">
                      <div className="text-[11px] font-medium text-foreground/80 tabular-nums">
                        {ds.records_label}
                      </div>
                      <div className="flex items-center gap-2">
                        <Button
                          size="sm"
                          variant={isActive ? "secondary" : "default"}
                          disabled={isActive || !ds.available || Boolean(switchingKey)}
                          onClick={() => handleSwitchDataset(ds.key, ds.name)}
                          className="h-8 flex-1 gap-1.5 text-xs"
                        >
                          {isLoading ? (
                            <>
                              <Loader2Icon className="size-3.5 animate-spin" />
                              Loading…
                            </>
                          ) : isActive ? (
                            "Currently Active"
                          ) : (
                            "Switch Dataset"
                          )}
                        </Button>
                        {ds.source_url && (
                          <Button
                            size="icon-sm"
                            variant="outline"
                            render={
                              <a
                                href={ds.source_url}
                                target="_blank"
                                rel="noreferrer"
                                aria-label={`Open ${ds.name} source`}
                              />
                            }
                          >
                            <ExternalLinkIcon className="size-3.5" />
                          </Button>
                        )}
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @4xl/main:grid-cols-3">
        <Card className="border-border/80 shadow-none @4xl/main:col-span-2">
          <CardHeader>
            <CardTitle className="text-base font-semibold">Upload Recruitment Dataset</CardTitle>
            <CardDescription>
              Accepts .csv and .xlsx files. Required columns: <code className="font-mono text-xs">candidate_id</code>,{" "}
              <code className="font-mono text-xs">job_id</code>, and{" "}
              <code className="font-mono text-xs">application_date</code>.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="flex flex-col items-center justify-center rounded-lg border-2 border-dashed border-border bg-muted/20 px-6 py-8 text-center">
                <UploadCloudIcon className="mb-2 size-8 text-muted-foreground" />
                <p className="text-sm font-medium">
                  {file ? file.name : "Select a CSV or Excel (.xlsx) file to ingest"}
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  Raw file is preserved separately from cleaned PostgreSQL tables. Identical files are rejected via SHA-256 hash.
                </p>
                <Input
                  type="file"
                  accept=".csv,.xlsx"
                  className="mt-4 max-w-xs cursor-pointer bg-background text-xs"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="importedBy" className="text-xs">Imported By</Label>
                  <Input
                    id="importedBy"
                    value={importedBy}
                    onChange={(e) => setImportedBy(e.target.value)}
                    className="h-8 text-xs"
                  />
                </div>
                <div className="flex items-end justify-end">
                  <Button type="submit" disabled={!file || uploading} className="w-full sm:w-auto">
                    {uploading ? "Validating & Cleaning..." : "Ingest & Run Pipeline"}
                  </Button>
                </div>
              </div>
            </form>

            {error && (
              <Alert variant="destructive" className="mt-4">
                <AlertCircleIcon className="size-4" />
                <AlertTitle>Validation / Ingestion Error</AlertTitle>
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            {result && (
              <div className="mt-5 space-y-3 rounded-lg border bg-muted/20 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-sm font-semibold">
                    <CheckCircle2Icon className="size-4 text-emerald-600" />
                    Batch Result: {result.file_name}
                  </div>
                  <Badge variant="outline">{result.status.replaceAll("_", " ")}</Badge>
                </div>
                <p className="text-xs text-muted-foreground">{result.message}</p>
                <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-5">
                  <div className="rounded border bg-background p-2 tabular-nums">
                    <div className="text-muted-foreground">Total</div>
                    <div className="text-base font-semibold">{result.total_rows}</div>
                  </div>
                  <div className="rounded border bg-background p-2 tabular-nums">
                    <div className="text-muted-foreground">Inserted</div>
                    <div className="text-base font-semibold">{result.valid_rows}</div>
                  </div>
                  <div className="rounded border bg-background p-2 tabular-nums">
                    <div className="text-muted-foreground">Corrected</div>
                    <div className="text-base font-semibold">{result.corrected_rows}</div>
                  </div>
                  <div className="rounded border bg-background p-2 tabular-nums">
                    <div className="text-muted-foreground">Flagged</div>
                    <div className="text-base font-semibold">{result.flagged_rows}</div>
                  </div>
                  <div className="rounded border bg-background p-2 tabular-nums">
                    <div className="text-muted-foreground">Dupes / Rej.</div>
                    <div className="text-base font-semibold">{result.duplicate_rows} / {result.rejected_rows}</div>
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
                  <span className="font-mono text-[11px] text-muted-foreground">Batch ID: {result.batch_id}</span>
                  <Button variant="outline" size="sm" render={<Link href="/quality" />}>
                    View Data Quality Report
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border-border/80 shadow-none">
          <CardHeader>
            <CardTitle className="text-base font-semibold">Sample Templates</CardTitle>
            <CardDescription>Download sample CSV files to test clean ingestion or dirty-data auditing</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="rounded-lg border p-3">
              <div className="flex items-center gap-2 text-sm font-medium">
                <FileSpreadsheetIcon className="size-4 text-chart-2" />
                Messy Test Upload
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                Includes duplicate C9001, lowercase source labels, invalid score 120, NULL source, and malformed email to demonstrate FR-02 cleaning.
              </p>
                <Button variant="outline" size="sm" className="mt-3 w-full gap-1.5 text-xs" render={<a href={api.getSampleUrl("messy")} download />}>
                  <DownloadIcon className="size-3.5 shrink-0" />
                  <span className="truncate">Download Messy Sample CSV</span>
                </Button>
            </div>

            <div className="rounded-lg border p-3">
              <div className="flex items-center gap-2 text-sm font-medium">
                <FileSpreadsheetIcon className="size-4 text-chart-1" />
                Clean Baseline Sample
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                250 synthetic recruitment records formatted with all recommended columns.
              </p>
                <Button variant="outline" size="sm" className="mt-3 w-full gap-1.5 text-xs" render={<a href={api.getSampleUrl("clean")} download />}>
                  <DownloadIcon className="size-3.5 shrink-0" />
                  <span className="truncate">Download Clean Sample CSV</span>
                </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </DashboardShell>
  )
}

