"use client"

import * as React from "react"
import { Bar, BarChart, CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts"

import { api } from "@/lib/api"
import type { TimeToHireResponse } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import { DashboardShell } from "@/components/dashboard-shell"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"

const tthConfig = {
  avg_days: { label: "Average (days)", color: "var(--chart-1)" },
  median_days: { label: "Median (days)", color: "var(--chart-2)" },
  p90_days: { label: "P90 (days)", color: "var(--chart-5)" },
} satisfies ChartConfig

export default function EfficiencyPage() {
  const { filters, refreshNonce } = useFilters()
  const [data, setData] = React.useState<TimeToHireResponse | null>(null)

  React.useEffect(() => {
    let active = true
    api.getTimeToHire(filters).then((res) => active && setData(res)).catch(console.error)
    return () => {
      active = false
    }
  }, [filters, refreshNonce])

  return (
    <DashboardShell
      title="Time-to-Hire & Hiring Efficiency"
      subtitle="Average and median hiring durations, stage bottlenecks, and job/channel velocity"
    >
      {data && (
        <>
          <div className="grid grid-cols-1 gap-3.5 px-4 lg:px-6 @xl/main:grid-cols-3">
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Average Time to Hire</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">{data.avg_total_days} d</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground tabular-nums">
                Across {data.hired_sample.toLocaleString()} hired candidates
              </CardContent>
            </Card>
            <Card className="border-border/80 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription>Median Time to Hire</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">{data.median_total_days} d</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Included alongside mean to mitigate outlier skew
              </CardContent>
            </Card>
            <Card className="border-amber-500/30 bg-amber-500/5 shadow-none">
              <CardHeader className="pb-2">
                <CardDescription className="text-amber-700 dark:text-amber-400">Slowest Stage (Median)</CardDescription>
                <CardTitle className="text-2xl font-semibold">{data.slowest_stage || "—"}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Primary scheduling or review bottleneck
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @4xl/main:grid-cols-2">
            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Hiring Velocity Trend</CardTitle>
                <CardDescription>Monthly average vs. median days from application to hire</CardDescription>
              </CardHeader>
              <CardContent>
                <ChartContainer config={tthConfig} className="h-[280px] w-full">
                  <LineChart data={data.trend} margin={{ left: 4, right: 12 }}>
                    <CartesianGrid vertical={false} strokeDasharray="3 3" className="stroke-border/60" />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} className="text-xs" />
                    <YAxis unit="d" tickLine={false} axisLine={false} width={38} className="text-xs" />
                    <ChartTooltip content={<ChartTooltipContent />} />
                    <Line type="monotone" dataKey="avg_days" stroke="var(--chart-1)" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="median_days" stroke="var(--chart-2)" strokeWidth={2} dot={false} />
                  </LineChart>
                </ChartContainer>
              </CardContent>
            </Card>

            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Stage-wise Processing Delays</CardTitle>
                <CardDescription>Median vs. 90th-percentile duration in days per stage</CardDescription>
              </CardHeader>
              <CardContent>
                <ChartContainer config={tthConfig} className="h-[280px] w-full">
                    <BarChart data={data.stage_delays} margin={{ left: 4, right: 12, bottom: 16 }}>
                      <CartesianGrid vertical={false} strokeDasharray="3 3" className="stroke-border/60" />
                      <XAxis dataKey="stage_name" tickLine={false} axisLine={false} className="text-[10px]" interval={0} angle={-18} textAnchor="end" height={60} />
                      <YAxis unit="d" tickLine={false} axisLine={false} width={36} className="text-xs" />
                      <ChartTooltip content={<ChartTooltipContent />} />
                      <Bar dataKey="median_days" fill="var(--chart-2)" radius={[3, 3, 0, 0]} />
                      <Bar dataKey="p90_days" fill="var(--chart-5)" radius={[3, 3, 0, 0]} />
                    </BarChart>
                </ChartContainer>
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @4xl/main:grid-cols-2">
            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Milestone Breakdown</CardTitle>
                <CardDescription>Mean and median durations across hiring checkpoints</CardDescription>
              </CardHeader>
              <CardContent className="px-0">
                <div className="overflow-x-auto border-t">
                  <Table>
                    <TableHeader>
                      <TableRow className="bg-muted/35 hover:bg-muted/35">
                        <TableHead className="pl-6 text-xs">Milestone</TableHead>
                        <TableHead className="text-right text-xs">Average</TableHead>
                        <TableHead className="pr-6 text-right text-xs">Median</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.milestones.map((m) => (
                        <TableRow key={m.label}>
                          <TableCell className="pl-6 text-xs font-medium">{m.label}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{m.avg_days} days</TableCell>
                          <TableCell className="pr-6 text-right text-xs font-medium tabular-nums">{m.median_days} days</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>

            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Time to Hire by Channel</CardTitle>
                <CardDescription>Fastest-to-slowest recruitment sources</CardDescription>
              </CardHeader>
              <CardContent className="px-0">
                <div className="overflow-x-auto border-t">
                  <Table>
                    <TableHeader>
                      <TableRow className="bg-muted/35 hover:bg-muted/35">
                        <TableHead className="pl-6 text-xs">Channel</TableHead>
                        <TableHead className="text-right text-xs">Hires</TableHead>
                        <TableHead className="text-right text-xs">Avg</TableHead>
                        <TableHead className="pr-6 text-right text-xs">Median</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.by_channel.map((ch) => (
                        <TableRow key={ch.source_name}>
                          <TableCell className="pl-6 text-xs font-medium">{ch.source_name}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{ch.hired_count}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{ch.avg_days} d</TableCell>
                          <TableCell className="pr-6 text-right text-xs font-medium tabular-nums">{ch.median_days} d</TableCell>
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
                <CardTitle className="text-base font-semibold">Slowest Hiring Processes by Job Opening</CardTitle>
              </CardHeader>
              <CardContent className="px-0">
                <div className="overflow-x-auto border-t">
                  <Table>
                    <TableHeader>
                      <TableRow className="bg-muted/35 hover:bg-muted/35">
                        <TableHead className="pl-6 text-xs">Role</TableHead>
                        <TableHead className="text-xs">Department</TableHead>
                        <TableHead className="text-right text-xs">Hires</TableHead>
                        <TableHead className="text-right text-xs">Average</TableHead>
                        <TableHead className="pr-6 text-right text-xs">Median</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.by_job.map((j) => (
                        <TableRow key={j.job_code}>
                          <TableCell className="pl-6 text-xs font-medium">{j.title}</TableCell>
                          <TableCell className="text-xs text-muted-foreground">{j.department}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{j.hired_count}</TableCell>
                          <TableCell className="text-right text-xs tabular-nums">{j.avg_days} d</TableCell>
                          <TableCell className="pr-6 text-right text-xs font-medium tabular-nums">{j.median_days} d</TableCell>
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

