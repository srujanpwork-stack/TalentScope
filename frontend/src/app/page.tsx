"use client"

import * as React from "react"
import Link from "next/link"
import { AlertCircleIcon, ArrowRightIcon, ShieldAlertIcon, FileDownIcon } from "lucide-react"

import { api } from "@/lib/api"
import type { OverviewResponse } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import { DashboardShell } from "@/components/dashboard-shell"
import { SectionCards } from "@/components/section-cards"
import {
  OverviewChannelsSnapshot,
  OverviewFunnelSnapshot,
  OverviewTrendChart,
} from "@/components/overview-charts"
import { ApplicationsTable } from "@/components/applications-table"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"

export default function OverviewPage() {
  const { filters, refreshNonce } = useFilters()
  const [granularity, setGranularity] = React.useState<"week" | "month">("month")
  const [data, setData] = React.useState<OverviewResponse | null>(null)
  const [loading, setLoading] = React.useState(true)
  const [error, setError] = React.useState<string | null>(null)

  React.useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)
    api
      .getOverview(filters, granularity)
      .then((res) => {
        if (active) setData(res)
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load overview")
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [filters, granularity, refreshNonce])

  return (
    <DashboardShell
      title="Recruitment Overview"
      subtitle="KPIs, funnel progression, source performance, and data quality alerts"
      actions={
        <Button
          size="sm"
          variant="outline"
          className="hidden gap-1.5 sm:inline-flex"
          render={<Link href="/reports" />}
        >
          <FileDownIcon className="size-3.5" />
          Export Report
        </Button>
      }
    >
      {error && (
        <div className="px-4 lg:px-6">
          <Alert variant="destructive">
            <AlertCircleIcon className="size-4" />
            <AlertTitle>Unable to connect to TalentScope API</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        </div>
      )}

      {/* Primary KPI Grid (8 PRD KPIs with hover definitions & period deltas) */}
      <SectionCards items={data?.kpis.kpis || []} loading={loading && !data} />

      {/* Main Trend Chart */}
      {data && (
        <div className="px-4 lg:px-6">
          <OverviewTrendChart
            data={data.trends}
            granularity={granularity}
            onGranularityChange={setGranularity}
          />
        </div>
      )}

      {/* Funnel & Channel Snapshots */}
      {data && (
        <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @4xl/main:grid-cols-2">
          <OverviewFunnelSnapshot
            stages={data.funnel_preview}
            largestDropoff={data.largest_dropoff}
          />
          <OverviewChannelsSnapshot channels={data.channels_preview} />
        </div>
      )}

      {/* Data Quality & Anomalies Summary Strip */}
      {data && (
        <div className="px-4 lg:px-6">
          <Card className="border-border/80 shadow-none">
            <CardHeader className="gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle className="flex items-center gap-2 text-base font-semibold">
                  <ShieldAlertIcon className="size-4 text-amber-600 dark:text-amber-400" />
                  Data Quality & Anomalies Watchlist
                </CardTitle>
                <CardDescription className="tabular-nums">
                  Avg batch quality score: {data.quality_summary.avg_quality_score.toFixed(1)}/100 ·{" "}
                  {data.quality_summary.duplicates} duplicates ·{" "}
                  {data.quality_summary.flagged} flagged ·{" "}
                  {data.quality_summary.open_anomalies} items needing investigation
                </CardDescription>
              </div>
              <CardAction>
                <Button variant="outline" size="sm" render={<Link href="/quality" />} className="gap-1 text-xs">
                  Inspect all
                  <ArrowRightIcon className="size-3.5" />
                </Button>
              </CardAction>
            </CardHeader>
            {data.top_anomalies.length > 0 && (
              <CardContent className="grid grid-cols-1 gap-2.5 @3xl/main:grid-cols-2">
                {data.top_anomalies.map((an) => (
                  <div
                    key={an.anomaly_id}
                    className="flex items-start justify-between gap-3 rounded-lg border bg-muted/20 p-3 text-xs"
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="font-medium text-foreground">
                        {an.metric_name} — <span className="text-muted-foreground">{an.dimension_value}</span>
                      </div>
                      <p className="line-clamp-2 text-muted-foreground">{an.explanation}</p>
                    </div>
                    <Badge
                      variant="outline"
                      className={
                        an.severity === "high"
                          ? "shrink-0 border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-400"
                          : "shrink-0 border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-400"
                      }
                    >
                      {an.severity}
                    </Badge>
                  </div>
                ))}
              </CardContent>
            )}
          </Card>
        </div>
      )}

      {/* Searchable Applications Table */}
      <div className="px-4 lg:px-6">
        <ApplicationsTable filters={filters} refreshNonce={refreshNonce} />
      </div>
    </DashboardShell>
  )
}
