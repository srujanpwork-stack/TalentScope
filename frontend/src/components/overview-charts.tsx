"use client"

import * as React from "react"
import Link from "next/link"
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  XAxis,
  YAxis,
} from "recharts"
import { ArrowRightIcon } from "lucide-react"

import type { ChannelItem, FunnelStage, OverviewResponse } from "@/lib/types"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

const trendConfig = {
  applications: {
    label: "Applications",
    color: "var(--chart-1)",
  },
  interviewed: {
    label: "Interviewed",
    color: "var(--chart-4)",
  },
  hired: {
    label: "Hired",
    color: "var(--chart-2)",
  },
} satisfies ChartConfig

const funnelConfig = {
  reached: {
    label: "Candidates",
    color: "var(--chart-1)",
  },
} satisfies ChartConfig

const channelConfig = {
  hiring_conversion_pct: {
    label: "Hire Conversion %",
    color: "var(--chart-2)",
  },
} satisfies ChartConfig

export function OverviewTrendChart({
  data,
  granularity,
  onGranularityChange,
}: {
  data: OverviewResponse["trends"]
  granularity: "week" | "month"
  onGranularityChange: (g: "week" | "month") => void
}) {
  return (
    <Card className="border-border/80 shadow-none">
      <CardHeader>
        <div>
          <CardTitle className="text-base font-semibold">
            Application & Hiring Trend
          </CardTitle>
          <CardDescription>
            Volume progression from application receipt through interview and hire
          </CardDescription>
        </div>
        <CardAction>
          <ToggleGroup
            value={[granularity]}
            onValueChange={(vals) => {
              const next = vals[vals.length - 1]
              if (next === "week" || next === "month") onGranularityChange(next)
            }}
            variant="outline"
            size="sm"
          >
            <ToggleGroupItem value="month" className="px-3 text-xs">
              Monthly
            </ToggleGroupItem>
            <ToggleGroupItem value="week" className="px-3 text-xs">
              Weekly
            </ToggleGroupItem>
          </ToggleGroup>
        </CardAction>
      </CardHeader>
      <CardContent className="px-2 pt-2 sm:px-5">
        <ChartContainer config={trendConfig} className="h-[280px] w-full">
          <AreaChart data={data} margin={{ left: 4, right: 12, top: 8 }}>
            <defs>
              <linearGradient id="fillApps" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="var(--color-applications)" stopOpacity={0.28} />
                <stop offset="95%" stopColor="var(--color-applications)" stopOpacity={0.02} />
              </linearGradient>
              <linearGradient id="fillHired" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="var(--color-hired)" stopOpacity={0.35} />
                <stop offset="95%" stopColor="var(--color-hired)" stopOpacity={0.04} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} strokeDasharray="3 3" className="stroke-border/60" />
            <XAxis
              dataKey="label"
              tickLine={false}
              axisLine={false}
              tickMargin={8}
              minTickGap={24}
              className="text-[11px]"
            />
            <YAxis
              tickLine={false}
              axisLine={false}
              width={40}
              className="text-[11px]"
            />
            <ChartTooltip content={<ChartTooltipContent indicator="dot" />} />
            <Area
              dataKey="applications"
              type="monotone"
              fill="url(#fillApps)"
              stroke="var(--color-applications)"
              strokeWidth={2}
            />
            <Area
              dataKey="interviewed"
              type="monotone"
              fill="transparent"
              stroke="var(--color-interviewed)"
              strokeWidth={1.75}
              strokeDasharray="4 3"
            />
            <Area
              dataKey="hired"
              type="monotone"
              fill="url(#fillHired)"
              stroke="var(--color-hired)"
              strokeWidth={2}
            />
          </AreaChart>
        </ChartContainer>
      </CardContent>
    </Card>
  )
}

export function OverviewFunnelSnapshot({
  stages,
  largestDropoff,
}: {
  stages: FunnelStage[]
  largestDropoff: OverviewResponse["largest_dropoff"]
}) {
  return (
    <Card className="border-border/80 shadow-none">
      <CardHeader>
        <div>
          <CardTitle className="text-base font-semibold">
            Recruitment Funnel Snapshot
          </CardTitle>
          <CardDescription>
            {largestDropoff
              ? `Largest drop-off: ${largestDropoff.from_stage} → ${largestDropoff.to_stage} (${largestDropoff.dropoff_pct}%)`
            : `Cohort-consistent ${stages.length}-stage progression`}
          </CardDescription>
        </div>
        <CardAction>
          <Button variant="ghost" size="sm" render={<Link href="/funnel" />} className="gap-1 text-xs">
            Details
            <ArrowRightIcon className="size-3.5" />
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent>
        <ChartContainer config={funnelConfig} className="h-[260px] w-full">
          <BarChart data={stages} layout="vertical" margin={{ left: 8, right: 18 }}>
            <CartesianGrid horizontal={false} strokeDasharray="3 3" className="stroke-border/60" />
            <XAxis type="number" hide />
            <YAxis
              type="category"
              dataKey="stage_name"
              width={132}
              tickLine={false}
              axisLine={false}
              className="text-xs"
            />
            <ChartTooltip
              content={
                <ChartTooltipContent
                  formatter={(value, _name, item) => (
                    <div className="flex flex-col gap-0.5 tabular-nums">
                      <span className="font-medium">
                        {Number(value).toLocaleString()} candidates
                      </span>
                      <span className="text-[11px] text-muted-foreground">
                        {item.payload.conversion_from_prev_pct}% from prior ·{" "}
                        {item.payload.conversion_from_top_pct}% cumulative
                      </span>
                    </div>
                  )}
                />
              }
            />
            <Bar dataKey="reached" radius={[0, 4, 4, 0]}>
              {stages.map((s) => (
                <Cell
                  key={s.stage_name}
                  fill={
                    s.stage_name === "Hired"
                      ? "var(--chart-2)"
                      : largestDropoff && s.stage_name === largestDropoff.to_stage
                        ? "var(--chart-5)"
                        : "var(--chart-1)"
                  }
                />
              ))}
            </Bar>
          </BarChart>
        </ChartContainer>
      </CardContent>
    </Card>
  )
}

export function OverviewChannelsSnapshot({ channels }: { channels: ChannelItem[] }) {
  return (
    <Card className="border-border/80 shadow-none">
      <CardHeader>
        <div>
          <CardTitle className="text-base font-semibold">
            Channel Conversion Comparison
          </CardTitle>
          <CardDescription>
            Hiring conversion rate (%) across top recruitment sources
          </CardDescription>
        </div>
        <CardAction>
          <Button variant="ghost" size="sm" render={<Link href="/channels" />} className="gap-1 text-xs">
            Compare all
            <ArrowRightIcon className="size-3.5" />
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent>
        <ChartContainer config={channelConfig} className="h-[260px] w-full">
          <BarChart data={channels} layout="vertical" margin={{ left: 8, right: 18 }}>
            <CartesianGrid horizontal={false} strokeDasharray="3 3" className="stroke-border/60" />
            <XAxis type="number" unit="%" tickLine={false} axisLine={false} className="text-[11px]" />
            <YAxis
              type="category"
              dataKey="source_name"
              width={162}
              tickLine={false}
              axisLine={false}
              className="text-[11px]"
            />
            <ChartTooltip
              content={
                <ChartTooltipContent
                  formatter={(value, _name, item) => (
                    <div className="flex flex-col gap-0.5 tabular-nums">
                      <span className="font-medium">{value}% hire conversion</span>
                      <span className="text-[11px] text-muted-foreground">
                        {item.payload.total_applications.toLocaleString()} apps ·{" "}
                        {item.payload.hired_count.toLocaleString()} hired
                      </span>
                    </div>
                  )}
                />
              }
            />
            <Bar dataKey="hiring_conversion_pct" radius={[0, 4, 4, 0]}>
              {channels.map((ch) => (
                <Cell
                  key={ch.source_name}
                  fill={ch.high_volume_low_conversion ? "var(--chart-3)" : "var(--chart-2)"}
                />
              ))}
            </Bar>
          </BarChart>
        </ChartContainer>
      </CardContent>
    </Card>
  )
}

