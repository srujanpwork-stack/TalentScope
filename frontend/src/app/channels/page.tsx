"use client"

import * as React from "react"
import { Bar, BarChart, CartesianGrid, Cell, Scatter, ScatterChart, XAxis, YAxis, ZAxis } from "recharts"
import { AlertTriangleIcon } from "lucide-react"

import { api } from "@/lib/api"
import type { ChannelsResponse } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import { DashboardShell } from "@/components/dashboard-shell"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"

const barConfig = {
  total_applications: { label: "Applications", color: "var(--chart-1)" },
  hiring_conversion_pct: { label: "Hire Rate %", color: "var(--chart-2)" },
} satisfies ChartConfig

export default function ChannelsPage() {
  const { filters, refreshNonce } = useFilters()
  const [data, setData] = React.useState<ChannelsResponse | null>(null)

  React.useEffect(() => {
    let active = true
    api.getChannels(filters).then((res) => active && setData(res)).catch(console.error)
    return () => {
      active = false
    }
  }, [filters, refreshNonce])

  return (
    <DashboardShell
      title="Recruitment Channel Performance"
      subtitle="Compare source volume, qualified rate, hiring conversion, time-to-hire, and estimated cost per hire"
    >
      {data && data.high_volume_low_conversion_channels.length > 0 && (
        <div className="px-4 lg:px-6">
          <Alert className="border-amber-500/40 bg-amber-500/8">
            <AlertTriangleIcon className="size-4 text-amber-600" />
            <AlertTitle>High-volume, low-conversion channels detected</AlertTitle>
            <AlertDescription>
              {data.high_volume_low_conversion_channels.join(", ")} generate above-average application volume while converting below 80% of the {data.benchmark_hire_rate_pct}% benchmark hire rate.
            </AlertDescription>
          </Alert>
        </div>
      )}

      {data && (
        <>
          <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @4xl/main:grid-cols-2">
            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Volume vs. Hiring Conversion</CardTitle>
                <CardDescription>Bubble size reflects total hires; amber marks watch-list channels</CardDescription>
              </CardHeader>
              <CardContent>
                <ChartContainer config={barConfig} className="h-[300px] w-full">
                  <ScatterChart margin={{ left: 8, right: 20, top: 12, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border/60" />
                    <XAxis
                      type="number"
                      dataKey="total_applications"
                      name="Applications"
                      tickLine={false}
                      axisLine={false}
                      className="text-xs"
                    />
                    <YAxis
                      type="number"
                      dataKey="hiring_conversion_pct"
                      name="Hire Rate"
                      unit="%"
                      tickLine={false}
                      axisLine={false}
                      className="text-xs"
                    />
                    <ZAxis type="number" dataKey="hired_count" range={[80, 460]} name="Hired" />
                    <ChartTooltip
                      cursor={{ strokeDasharray: "3 3" }}
                      content={
                        <ChartTooltipContent
                          formatter={(_v, _n, item) => (
                            <div className="space-y-0.5 text-xs tabular-nums">
                              <div className="font-medium">{item.payload.source_name}</div>
                              <div>Apps: {item.payload.total_applications.toLocaleString()}</div>
                              <div>Hire rate: {item.payload.hiring_conversion_pct}%</div>
                              <div>Hired: {item.payload.hired_count}</div>
                            </div>
                          )}
                        />
                      }
                    />
                    <Scatter data={data.channels}>
                      {data.channels.map((ch) => (
                        <Cell
                          key={ch.source_name}
                          fill={ch.high_volume_low_conversion ? "var(--chart-3)" : "var(--chart-2)"}
                          fillOpacity={0.85}
                        />
                      ))}
                    </Scatter>
                  </ScatterChart>
                </ChartContainer>
              </CardContent>
            </Card>

            <Card className="border-border/80 shadow-none">
              <CardHeader>
                <CardTitle className="text-base font-semibold">Hiring Conversion by Source</CardTitle>
                <CardDescription>
                  Top converting: {data.top_converting_channel || "—"} · Benchmark: {data.benchmark_hire_rate_pct}%
                </CardDescription>
              </CardHeader>
              <CardContent>
                    <ChartContainer config={barConfig} className="h-[320px] w-full">
                      <BarChart data={data.channels.filter((c) => c.total_applications > 1)} layout="vertical" margin={{ left: 10, right: 20 }}>
                        <CartesianGrid horizontal={false} strokeDasharray="3 3" className="stroke-border/60" />
                        <XAxis type="number" unit="%" tickLine={false} axisLine={false} className="text-xs" />
                        <YAxis
                          type="category"
                          dataKey="source_name"
                          width={168}
                          tickLine={false}
                          axisLine={false}
                          className="text-[11px]"
                        />
                        <ChartTooltip content={<ChartTooltipContent />} />
                        <Bar dataKey="hiring_conversion_pct" radius={[0, 4, 4, 0]}>
                            {
                              data.channels.filter((c) => c.total_applications > 1).map((ch) => (
                                <Cell
                                  key={ch.source_name}
                                  fill={ch.high_volume_low_conversion ? "var(--chart-3)" : "var(--chart-1)"}
                                />
                              ))
                            }
                    </Bar>
                      </BarChart>
                    </ChartContainer>
                  </CardContent>
                </Card>
              </div>

              <div className="px-4 lg:px-6">
                <Card className="border-border/80 shadow-none">
                  <CardHeader>
                    <CardTitle className="text-base font-semibold">Channel Effectiveness Matrix</CardTitle>
                    <CardDescription>Estimated cost per hire reflects allocated channel budgets where available</CardDescription>
                  </CardHeader>
                  <CardContent className="px-0">
                    <div className="overflow-x-auto border-t">
                      <Table>
                        <TableHeader>
                          <TableRow className="bg-muted/35 hover:bg-muted/35">
                            <TableHead className="pl-6 text-xs">Source</TableHead>
                            <TableHead className="text-right text-xs">Apps</TableHead>
                            <TableHead className="text-right text-xs">Qualified %</TableHead>
                            <TableHead className="text-right text-xs">Interview %</TableHead>
                            <TableHead className="text-right text-xs">Selection %</TableHead>
                            <TableHead className="text-right text-xs">Hired</TableHead>
                            <TableHead className="text-right text-xs">Hire Conv. %</TableHead>
                            <TableHead className="text-right text-xs">Avg TTH</TableHead>
                            <TableHead className="pr-6 text-right text-xs">Est. Cost/Hire</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {data.channels.map((ch) => (
                            <TableRow key={ch.source_name}>
                              <TableCell className="pl-6 text-xs font-medium">
                                <div className="flex items-center gap-2">
                                  {ch.source_name}
                                  {ch.high_volume_low_conversion && (
                                    <Badge variant="outline" className="border-amber-500/40 bg-amber-500/10 text-[10px] text-amber-700 dark:text-amber-400">
                                      Watch
                                    </Badge>
                                  )}
                                </div>
                                <div className="text-[11px] font-normal text-muted-foreground">{ch.source_category}</div>
                              </TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{ch.total_applications.toLocaleString()}</TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{ch.qualified_rate_pct}%</TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{ch.interview_conversion_pct}%</TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{ch.selection_rate_pct}%</TableCell>
                              <TableCell className="text-right text-xs font-medium tabular-nums">{ch.hired_count}</TableCell>
                              <TableCell className="text-right text-xs font-medium tabular-nums">{ch.hiring_conversion_pct}%</TableCell>
                              <TableCell className="text-right text-xs tabular-nums">{ch.avg_time_to_hire_days} d</TableCell>
                              <TableCell className="pr-6 text-right text-xs tabular-nums">
                                {ch.cost_per_hire_usd !== null ? `$${ch.cost_per_hire_usd.toLocaleString()}` : "—"}
                              </TableCell>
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

