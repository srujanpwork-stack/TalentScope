"use client"

import * as React from "react"
import { Bar, BarChart, CartesianGrid, Scatter, ScatterChart, XAxis, YAxis } from "recharts"
import { InfoIcon } from "lucide-react"

import { api } from "@/lib/api"
import type { AssessmentResponse } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import { DashboardShell } from "@/components/dashboard-shell"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"

const histConfig = {
  count: { label: "Candidates", color: "var(--chart-1)" },
  pass_rate_pct: { label: "Interview Pass Rate %", color: "var(--chart-2)" },
} satisfies ChartConfig

export default function AssessmentsPage() {
  const { filters, refreshNonce } = useFilters()
  const [data, setData] = React.useState<AssessmentResponse | null>(null)

  React.useEffect(() => {
    let active = true
    api.getAssessments(filters).then((res) => active && setData(res)).catch(console.error)
    return () => {
      active = false
    }
  }, [filters, refreshNonce])

  return (
    <DashboardShell
      title="Assessment & Interview Analytics"
      subtitle="Score distributions, completion and pass rates, role benchmarks, and statistical correlation"
    >
      {data && (
        <>
          <div className="grid grid-cols-1 gap-3.5 px-4 lg:px-6 @xl/main:grid-cols-2 @5xl/main:grid-cols-4">
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Avg Assessment Score</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">{data.summary.avg_score.toFixed(1)}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground tabular-nums">
                Median: {data.summary.median_score.toFixed(1)} · {data.summary.flagged_scores_excluded} flagged excluded
              </CardContent>
            </Card>
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Completion Rate</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">{data.summary.completion_rate_pct}%</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground tabular-nums">
                {data.summary.completed_count.toLocaleString()} of {data.summary.total_assigned.toLocaleString()} assigned
              </CardContent>
            </Card>
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Assessment Pass Rate</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">{data.summary.pass_rate_pct}%</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground tabular-nums">
                {data.summary.passed_count.toLocaleString()} passing valid threshold
              </CardContent>
            </Card>
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Score ↔ Rating Correlation</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">
                  {data.correlation.pearson_r !== null ? `r = ${data.correlation.pearson_r.toFixed(2)}` : "N/A"}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground tabular-nums">
                Spearman ρ = {data.correlation.spearman_rho?.toFixed(2) ?? "—"} (n = {data.correlation.sample_size})
              </CardContent>
            </Card>
          </div>

          <div className="px-4 lg:px-6">
            <Alert className="border-border bg-muted/30">
              <InfoIcon className="size-4" />
              <AlertTitle>Statistical Interpretation Note</AlertTitle>
              <AlertDescription>
                {data.correlation.interpretation} {data.correlation.caveat}
              </AlertDescription>
            </Alert>
          </div>

          <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @4xl/main:grid-cols-2">
            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Assessment Score Distribution</CardTitle>
                <CardDescription>Valid scores on 0–100 scale (out-of-range flagged rows excluded)</CardDescription>
              </CardHeader>
              <CardContent>
                <ChartContainer config={histConfig} className="h-[270px] w-full">
                  <BarChart data={data.distribution}>
                    <CartesianGrid vertical={false} strokeDasharray="3 3" className="stroke-border/60" />
                    <XAxis dataKey="range" tickLine={false} axisLine={false} className="text-xs" />
                    <YAxis tickLine={false} axisLine={false} width={38} className="text-xs" />
                    <ChartTooltip content={<ChartTooltipContent />} />
                    <Bar dataKey="count" fill="var(--chart-1)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ChartContainer>
              </CardContent>
            </Card>

            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Score Band vs. Interview Pass Rate</CardTitle>
                <CardDescription>Descriptive association between assessment scores and subsequent interview outcome</CardDescription>
              </CardHeader>
              <CardContent>
                <ChartContainer config={histConfig} className="h-[270px] w-full">
                  <BarChart data={data.score_band_outcomes}>
                    <CartesianGrid vertical={false} strokeDasharray="3 3" className="stroke-border/60" />
                    <XAxis dataKey="score_band" tickLine={false} axisLine={false} className="text-xs" />
                    <YAxis unit="%" tickLine={false} axisLine={false} width={44} className="text-xs" />
                    <ChartTooltip content={<ChartTooltipContent />} />
                    <Bar dataKey="pass_rate_pct" fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ChartContainer>
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @4xl/main:grid-cols-2">
            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Score vs. Interview Rating Scatter</CardTitle>
                <CardDescription>Sample of {data.scatter_sample.length} paired candidate evaluations</CardDescription>
              </CardHeader>
              <CardContent>
                <ChartContainer config={histConfig} className="h-[260px] w-full">
                  <ScatterChart margin={{ left: 4, right: 12, top: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border/60" />
                    <XAxis type="number" dataKey="score" domain={[0, 100]} name="Score" className="text-xs" />
                    <YAxis type="number" dataKey="rating" domain={[1, 5]} name="Rating" className="text-xs" />
                    <ChartTooltip content={<ChartTooltipContent />} />
                    <Scatter data={data.scatter_sample} fill="var(--chart-1)" fillOpacity={0.5} />
                  </ScatterChart>
                </ChartContainer>
              </CardContent>
            </Card>

            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Interview Stage Outcomes</CardTitle>
                <CardDescription>Completion, pass/fail rates, no-shows, and average rating (1–5)</CardDescription>
              </CardHeader>
              <CardContent className="px-0">
                <div className="overflow-x-auto border-t">
                  <Table>
                    <TableHeader>
                      <TableRow className="bg-muted/35 hover:bg-muted/35">
                        <TableHead className="pl-6 text-xs">Stage</TableHead>
                        <TableHead className="text-right text-xs">Total</TableHead>
                        <TableHead className="text-right text-xs">Completed</TableHead>
                        <TableHead className="text-right text-xs">No-Shows</TableHead>
                        <TableHead className="text-right text-xs">Pass %</TableHead>
                        <TableHead className="pr-6 text-right text-xs">Avg Rating</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.interviews_by_stage.map((iv) => (
                        <TableRow key={iv.stage}>
                          <TableCell className="pl-6 text-xs font-medium">{iv.stage}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{iv.total.toLocaleString()}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{iv.completed.toLocaleString()}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{iv.no_shows}</TableCell>
                          <TableCell className="text-right text-xs font-medium tabular-nums">{iv.pass_rate_pct}%</TableCell>
                          <TableCell className="pr-6 text-right text-xs tabular-nums">{iv.avg_rating.toFixed(2)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="px-4 lg:px-6">
            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Assessment Performance by Job Role</CardTitle>
              </CardHeader>
              <CardContent className="px-0">
                <div className="overflow-x-auto border-t">
                  <Table>
                    <TableHeader>
                      <TableRow className="bg-muted/35 hover:bg-muted/35">
                        <TableHead className="pl-6 text-xs">Role</TableHead>
                        <TableHead className="text-xs">Department</TableHead>
                        <TableHead className="text-right text-xs">Completed</TableHead>
                        <TableHead className="text-right text-xs">Avg Score</TableHead>
                        <TableHead className="pr-6 text-right text-xs">Pass Rate</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.by_role.map((r) => (
                        <TableRow key={`${r.department}-${r.job_title}`}>
                          <TableCell className="pl-6 text-xs font-medium">{r.job_title}</TableCell>
                          <TableCell className="text-xs text-muted-foreground">{r.department}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{r.completed_count}</TableCell>
                          <TableCell className="text-right text-xs font-medium tabular-nums">{r.avg_score.toFixed(1)}</TableCell>
                          <TableCell className="pr-6 text-right text-xs tabular-nums">{r.pass_rate_pct}%</TableCell>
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

