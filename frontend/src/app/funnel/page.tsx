"use client"

import * as React from "react"
import { Bar, BarChart, CartesianGrid, Cell, XAxis, YAxis } from "recharts"
import { AlertTriangleIcon, InfoIcon } from "lucide-react"

import { api } from "@/lib/api"
import type { FunnelResponse } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import { DashboardShell } from "@/components/dashboard-shell"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"

const funnelChartConfig = {
  reached: { label: "Candidates Reached", color: "var(--chart-1)" },
} satisfies ChartConfig

export default function FunnelPage() {
  const { filters, refreshNonce } = useFilters()
  const [data, setData] = React.useState<FunnelResponse | null>(null)
  const [loading, setLoading] = React.useState(true)

  React.useEffect(() => {
    let active = true
    setLoading(true)
    api
      .getFunnel(filters)
      .then((res) => active && setData(res))
      .catch(console.error)
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [filters, refreshNonce])

  return (
    <DashboardShell
      title="Recruitment Funnel Analysis"
      subtitle="Cohort-consistent stage progression, step conversion rates, and drop-off diagnostics"
    >
      <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @xl/main:grid-cols-3">
        <Card className="border-border/80 shadow-none">
          <CardHeader className="pb-2">
            <CardDescription>Cohort Total (Applied)</CardDescription>
            <CardTitle className="text-3xl font-semibold tabular-nums">
              {loading && !data ? <Skeleton className="h-8 w-24" /> : data?.cohort_total.toLocaleString()}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Distinct applications entering the funnel cohort
          </CardContent>
        </Card>

        <Card className="border-border/80 shadow-none">
          <CardHeader className="pb-2">
            <CardDescription>Overall Hire Conversion</CardDescription>
            <CardTitle className="text-3xl font-semibold tabular-nums">
              {loading && !data ? (
                <Skeleton className="h-8 w-20" />
              ) : data && !data.has_hired_stage ? (
                "N/A"
              ) : (
                `${data?.overall_hire_rate_pct.toFixed(1)}%`
              )}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {data && !data.has_hired_stage
              ? "Hired stage is not tracked in this dataset"
              : "Share of initial cohort reaching Hired stage"}
          </CardContent>
        </Card>

        <Card className="border-rose-500/30 bg-rose-500/5 shadow-none">
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center gap-1.5 text-rose-700 dark:text-rose-400">
              <AlertTriangleIcon className="size-3.5" />
              Largest Drop-off Step
            </CardDescription>
            <CardTitle className="text-xl font-semibold tabular-nums">
              {data?.largest_dropoff
                ? `${data.largest_dropoff.from_stage} → ${data.largest_dropoff.to_stage}`
                : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground tabular-nums">
            {data?.largest_dropoff
              ? `${data.largest_dropoff.dropoff_pct}% drop-off (${data.largest_dropoff.candidates_lost.toLocaleString()} candidates)`
              : "No drop-off calculated"}
          </CardContent>
        </Card>
      </div>

      {data && (
        <>
          {data.skipped_stages && data.skipped_stages.length > 0 && (
            <div className="px-4 lg:px-6">
              <Alert className="border-border bg-muted/30">
                <InfoIcon className="size-4" />
                <AlertTitle>Adapted Funnel ({data.stage_count} of 7 canonical stages present)</AlertTitle>
                <AlertDescription>
                  This dataset does not record{" "}
                  <strong>{data.skipped_stages.join(", ")}</strong>. Those stages are excluded from
                  step-to-step conversion and drop-off calculations so rates reflect only real transitions.
                </AlertDescription>
              </Alert>
            </div>
          )}

          <div className="px-4 lg:px-6">
            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">
                  {data.stage_count}-Stage Cohort Funnel
                </CardTitle>
                <CardDescription>{data.cohort_definition}</CardDescription>
              </CardHeader>
              <CardContent className="grid grid-cols-1 gap-6 @4xl/main:grid-cols-2">
                <ChartContainer config={funnelChartConfig} className="h-[320px] w-full">
                  <BarChart data={data.stages} layout="vertical" margin={{ left: 10, right: 20 }}>
                    <CartesianGrid horizontal={false} strokeDasharray="3 3" className="stroke-border/60" />
                    <XAxis type="number" tickLine={false} axisLine={false} className="text-xs" />
                    <YAxis
                      type="category"
                      dataKey="stage_name"
                      width={138}
                      tickLine={false}
                      axisLine={false}
                      className="text-xs"
                    />
                    <ChartTooltip content={<ChartTooltipContent />} />
                    <Bar dataKey="reached" radius={[0, 5, 5, 0]}>
                      {data.stages.map((s) => (
                        <Cell
                          key={s.stage_name}
                          fill={
                            s.stage_name === "Hired"
                              ? "var(--chart-2)"
                              : data.largest_dropoff?.to_stage === s.stage_name
                                ? "var(--chart-5)"
                                : "var(--chart-1)"
                          }
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ChartContainer>

                <div className="space-y-3">
                  {data.stages.map((s) => (
                    <div key={s.stage_name} className="space-y-1.5 rounded-lg border bg-muted/20 p-3">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-medium">
                          {s.stage_order}. {s.stage_name}
                        </span>
                        <span className="tabular-nums text-muted-foreground">
                          <strong className="text-foreground">{s.reached.toLocaleString()}</strong> reached ({s.conversion_from_top_pct}%)
                        </span>
                      </div>
                      <Progress value={s.conversion_from_top_pct} className="h-2" />
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted-foreground tabular-nums">
                        <span>
                          Step conversion: <strong className="text-foreground">{s.conversion_from_prev_pct}%</strong>
                        </span>
                        <span>Drop-off: {s.dropoff_from_prev_pct}%</span>
                        <span>Median time: {s.median_duration_days} d</span>
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="px-4 lg:px-6">
            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Funnel Comparison by Job Opening</CardTitle>
                <CardDescription>Top roles by application volume with stage-by-stage reach</CardDescription>
              </CardHeader>
              <CardContent className="px-0">
                <div className="overflow-x-auto border-t">
                  <Table>
                    <TableHeader>
                      <TableRow className="bg-muted/35 hover:bg-muted/35">
                        <TableHead className="pl-6 text-xs">Job Opening</TableHead>
                        <TableHead className="text-xs">Department</TableHead>
                        <TableHead className="text-right text-xs">Applied</TableHead>
                        {data.active_stage_names?.includes("Resume Screening") && (
                          <TableHead className="text-right text-xs">Screened</TableHead>
                        )}
                        {data.active_stage_names?.includes("Assessment") && (
                          <TableHead className="text-right text-xs">Assessed</TableHead>
                        )}
                        {data.active_stage_names?.includes("Technical Interview") && (
                          <TableHead className="text-right text-xs">Interviewed</TableHead>
                        )}
                        {data.active_stage_names?.includes("Offer Extended") && (
                          <TableHead className="text-right text-xs">Offered</TableHead>
                        )}
                        {data.has_hired_stage ? (
                          <>
                            <TableHead className="text-right text-xs">Hired</TableHead>
                            <TableHead className="pr-6 text-right text-xs">Hire Rate</TableHead>
                          </>
                        ) : (
                          <TableHead className="pr-6 text-right text-xs">Interview Rate</TableHead>
                        )}
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.by_job.map((j) => (
                        <TableRow key={j.job_code}>
                          <TableCell className="pl-6 text-xs font-medium">
                            {j.title}
                            <div className="font-mono text-[11px] font-normal text-muted-foreground">{j.job_code}</div>
                          </TableCell>
                          <TableCell className="text-xs text-muted-foreground">{j.department}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{j.applied}</TableCell>
                          {data.active_stage_names?.includes("Resume Screening") && (
                            <TableCell className="text-right text-xs tabular-nums">{j.screened}</TableCell>
                          )}
                          {data.active_stage_names?.includes("Assessment") && (
                            <TableCell className="text-right text-xs tabular-nums">{j.assessed}</TableCell>
                          )}
                          {data.active_stage_names?.includes("Technical Interview") && (
                            <TableCell className="text-right text-xs tabular-nums">{j.interviewed}</TableCell>
                          )}
                          {data.active_stage_names?.includes("Offer Extended") && (
                            <TableCell className="text-right text-xs tabular-nums">{j.offered}</TableCell>
                          )}
                          {data.has_hired_stage ? (
                            <>
                              <TableCell className="text-right text-xs font-medium tabular-nums">{j.hired}</TableCell>
                              <TableCell className="pr-6 text-right">
                                <Badge variant="outline" className="text-xs tabular-nums">
                                  {j.hire_rate_pct}%
                                </Badge>
                              </TableCell>
                            </>
                          ) : (
                            <TableCell className="pr-6 text-right">
                              <Badge variant="outline" className="text-xs tabular-nums">
                                {j.interview_rate_pct}%
                              </Badge>
                            </TableCell>
                          )}
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </DashboardShell>
  )
}

