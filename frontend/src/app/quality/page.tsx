"use client"

import * as React from "react"
import { toast } from "sonner"

import { api } from "@/lib/api"
import type { QualityResponse } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import { DashboardShell } from "@/components/dashboard-shell"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"

const SEV_STYLE: Record<string, string> = {
  high: "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-400",
  medium: "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-400",
  low: "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-400",
}

export default function QualityPage() {
  const { refreshNonce } = useFilters()
  const [data, setData] = React.useState<QualityResponse | null>(null)

  const load = React.useCallback(() => {
    api.getQuality().then(setData).catch(console.error)
  }, [])

  React.useEffect(() => {
    load()
  }, [load, refreshNonce])

  const handleStatusChange = async (id: string, status: string) => {
    try {
      await api.updateAnomalyStatus(id, status)
      toast.success(`Anomaly status updated to "${status}"`)
      load()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update anomaly")
    }
  }

  return (
    <DashboardShell
      title="Data Quality & Anomalies"
      subtitle="Validation audit logs, import batch health, and statistical anomalies requiring investigation"
      showFilters={false}
    >
      {data && (
        <>
          <div className="grid grid-cols-1 gap-3.5 px-4 lg:px-6 @xl/main:grid-cols-2 @5xl/main:grid-cols-5">
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Avg Quality Score</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">
                  {data.summary.avg_quality_score.toFixed(1)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">Out of 100 across batches</CardContent>
            </Card>
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Corrected / Normalized</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">{data.summary.corrected}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">Standardized automatically</CardContent>
            </Card>
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Duplicates Removed</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">{data.summary.duplicates}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">Preserved in audit history</CardContent>
            </Card>
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Flagged / Rejected</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">
                  {data.summary.flagged} / {data.summary.rejected}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">Never silently discarded</CardContent>
            </Card>
            <Card className="border-amber-500/30 bg-amber-500/5 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription className="text-amber-700 dark:text-amber-400">Open Anomalies</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">{data.summary.open_anomalies}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">Marked for review</CardContent>
            </Card>
          </div>

          <div className="px-4 lg:px-6">
            <Tabs defaultValue="anomalies" className="space-y-4">
              <TabsList>
                <TabsTrigger value="anomalies">Anomalies ({data.anomalies.length})</TabsTrigger>
                <TabsTrigger value="issues">Validation Issues ({data.issues.length})</TabsTrigger>
                <TabsTrigger value="batches">Import Batches ({data.batches.length})</TabsTrigger>
              </TabsList>

              <TabsContent value="anomalies">
                <Card className="border-border/80 shadow-none">
                  <CardHeader>
                    <CardTitle className="text-base font-semibold">Detected Anomalies & Exceptions</CardTitle>
                    <CardDescription>
                      Anomalies are surfaced as patterns needing investigation — not automatically classified as errors or fraud.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="px-0">
                    <div className="overflow-x-auto border-t">
                      <Table>
                        <TableHeader>
                          <TableRow className="bg-muted/35 hover:bg-muted/35">
                            <TableHead className="pl-6 text-xs">Metric & Dimension</TableHead>
                            <TableHead className="text-right text-xs">Detected</TableHead>
                            <TableHead className="text-right text-xs">Expected Range</TableHead>
                            <TableHead className="text-xs">Method</TableHead>
                            <TableHead className="text-xs">Severity</TableHead>
                            <TableHead className="pr-6 text-xs">Review Status</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {data.anomalies.map((an) => (
                            <TableRow key={an.anomaly_id}>
                              <TableCell className="max-w-md pl-6 text-xs">
                                <div className="font-medium text-foreground">{an.metric_name}</div>
                                <div className="text-muted-foreground">{an.dimension_value} · {an.period_label}</div>
                                <div className="mt-1 text-[11px] leading-relaxed text-muted-foreground">{an.explanation}</div>
                              </TableCell>
                              <TableCell className="text-right text-xs font-semibold tabular-nums">
                                {an.detected_value}
                              </TableCell>
                              <TableCell className="text-right text-xs text-muted-foreground tabular-nums">
                                {an.expected_low} – {an.expected_high}
                              </TableCell>
                              <TableCell className="text-xs text-muted-foreground">{an.detection_method}</TableCell>
                              <TableCell>
                                <Badge variant="outline" className={`text-[11px] ${SEV_STYLE[an.severity] || ""}`}>
                                  {an.severity}
                                </Badge>
                              </TableCell>
                              <TableCell className="pr-6">
                                <Select
                                  value={an.status}
                                  onValueChange={(v) => v && handleStatusChange(an.anomaly_id, v)}
                                >
                                  <SelectTrigger size="sm" className="h-7 w-[165px] text-xs">
                                    <SelectValue>{an.status}</SelectValue>
                                  </SelectTrigger>
                                  <SelectContent>
                                    <SelectItem value="Needs Investigation">Needs Investigation</SelectItem>
                                    <SelectItem value="Reviewed">Reviewed</SelectItem>
                                    <SelectItem value="Expected Variance">Expected Variance</SelectItem>
                                    <SelectItem value="Resolved">Resolved</SelectItem>
                                  </SelectContent>
                                </Select>
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </div>
                  </CardContent>
                </Card>
              </TabsContent>

              <TabsContent value="issues">
                <Card className="border-border/80 shadow-none">
                  <CardHeader>
                    <CardTitle className="text-base font-semibold">Cleaning & Validation Audit Trail</CardTitle>
                    <CardDescription>Every corrected, deduplicated, flagged, and rejected record is logged</CardDescription>
                  </CardHeader>
                  <CardContent className="px-0">
                    <div className="overflow-x-auto border-t">
                      <Table>
                        <TableHeader>
                          <TableRow className="bg-muted/35 hover:bg-muted/35">
                            <TableHead className="pl-6 text-xs">Ref / Row</TableHead>
                            <TableHead className="text-xs">Field</TableHead>
                            <TableHead className="text-xs">Category</TableHead>
                            <TableHead className="text-xs">Action</TableHead>
                            <TableHead className="text-xs">Raw → Cleaned</TableHead>
                            <TableHead className="pr-6 text-xs">Description</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {data.issues.map((iss) => (
                            <TableRow key={iss.issue_id}>
                              <TableCell className="pl-6 font-mono text-xs tabular-nums">
                                {iss.record_ref || "—"}
                                <div className="text-[10px] text-muted-foreground">Row {iss.row_number ?? "—"}</div>
                              </TableCell>
                              <TableCell className="text-xs">
                                <span className="font-medium">{iss.field_name}</span>
                                <div className="text-[10px] text-muted-foreground">{iss.entity_type}</div>
                              </TableCell>
                              <TableCell className="text-xs">{iss.issue_category.replaceAll("_", " ")}</TableCell>
                              <TableCell>
                                <Badge variant="outline" className={`text-[11px] ${SEV_STYLE[iss.severity] || ""}`}>
                                  {iss.action_taken}
                                </Badge>
                              </TableCell>
                              <TableCell className="font-mono text-[11px]">
                                <span className="text-muted-foreground">{iss.raw_value ?? "NULL"}</span>
                                <span className="mx-1">→</span>
                                <span>{iss.cleaned_value ?? "—"}</span>
                              </TableCell>
                              <TableCell className="max-w-sm pr-6 text-xs text-muted-foreground">
                                {iss.description}
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </div>
                  </CardContent>
                </Card>
              </TabsContent>

              <TabsContent value="batches">
                <Card className="border-border/80 shadow-none">
                  <CardHeader>
                    <CardTitle className="text-base font-semibold">Import Batches</CardTitle>
                    <CardDescription>Full ingestion lineage with SHA-256 duplicate batch protection</CardDescription>
                  </CardHeader>
                  <CardContent className="px-0">
                    <div className="overflow-x-auto border-t">
                      <Table>
                        <TableHeader>
                          <TableRow className="bg-muted/35 hover:bg-muted/35">
                            <TableHead className="pl-6 text-xs">File</TableHead>
                            <TableHead className="text-xs">Status</TableHead>
                            <TableHead className="text-right text-xs">Total</TableHead>
                            <TableHead className="text-right text-xs">Valid</TableHead>
                            <TableHead className="text-right text-xs">Corrected</TableHead>
                            <TableHead className="text-right text-xs">Flagged</TableHead>
                            <TableHead className="text-right text-xs">Dupes</TableHead>
                            <TableHead className="text-right text-xs">Rejected</TableHead>
                            <TableHead className="pr-6 text-right text-xs">Quality</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {data.batches.map((b) => (
                            <TableRow key={b.batch_id}>
                              <TableCell className="pl-6 text-xs font-medium">
                                <div className="flex items-center gap-2">
                                  {b.file_name}
                                  {b.is_synthetic && (
                                    <Badge variant="outline" className="text-[10px]">Synthetic</Badge>
                                  )}
                                </div>
                                <div className="text-[10px] font-normal text-muted-foreground">
                                  {new Date(b.created_at).toLocaleString()} · {b.imported_by}
                                </div>
                              </TableCell>
                              <TableCell>
                                <Badge variant="outline" className="text-[11px]">{b.status.replaceAll("_", " ")}</Badge>
                              </TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{b.total_rows.toLocaleString()}</TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{b.valid_rows.toLocaleString()}</TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{b.corrected_rows}</TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{b.flagged_rows}</TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{b.duplicate_rows}</TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{b.rejected_rows}</TableCell>
                              <TableCell className="pr-6 text-right text-xs font-semibold tabular-nums">
                                {b.quality_score !== null ? `${b.quality_score.toFixed(1)}%` : "—"}
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </div>
                  </CardContent>
                </Card>
              </TabsContent>
            </Tabs>
          </div>
        </>
      )}
    </DashboardShell>
  )
}

