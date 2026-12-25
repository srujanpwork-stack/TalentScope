"use client"

import { InfoIcon, TrendingDownIcon, TrendingUpIcon, MinusIcon } from "lucide-react"
import type { KpiCardItem } from "@/lib/types"
import { Badge } from "@/components/ui/badge"
import {
  Card,
  CardAction,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import { Skeleton } from "@/components/ui/skeleton"

function formatKpiValue(item: KpiCardItem) {
  if (item.unit === "%") return `${item.value.toFixed(1)}%`
  if (item.unit === "days") return `${item.value.toFixed(1)} d`
  return Math.round(item.value).toLocaleString()
}

export function SectionCards({
  items,
  loading,
}: {
  items: KpiCardItem[]
  loading?: boolean
}) {
  if (loading) {
    return (
      <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @xl/main:grid-cols-2 @5xl/main:grid-cols-4">
        {Array.from({ length: 8 }).map((_, i) => (
          <Card key={i} className="gap-3 py-4">
            <CardHeader className="px-4">
              <Skeleton className="h-4 w-28" />
              <Skeleton className="mt-2 h-8 w-24" />
            </CardHeader>
            <CardFooter className="px-4">
              <Skeleton className="h-3.5 w-36" />
            </CardFooter>
          </Card>
        ))}
      </div>
    )
  }

  return (
    <div className="grid grid-cols-1 gap-3.5 px-4 lg:px-6 @xl/main:grid-cols-2 @5xl/main:grid-cols-4">
      {items.map((item) => {
        const hasDelta = item.delta_pct !== null && item.delta_pct !== undefined
        const delta = item.delta_pct ?? 0
        const isGood = item.higher_is_better ? delta > 0 : delta < 0
        const isNeutral = delta === 0

        return (
          <Card
            key={item.key}
            className="@container/card gap-2.5 border-border/80 py-4 shadow-none transition-colors hover:border-border"
          >
            <CardHeader className="px-4">
              <CardDescription className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                <span>{item.label}</span>
                <Tooltip>
                  <TooltipTrigger
                    className="inline-flex text-muted-foreground/70 hover:text-foreground"
                    aria-label={`Calculation definition for ${item.label}`}
                  >
                    <InfoIcon className="size-3.5" />
                  </TooltipTrigger>
                  <TooltipContent side="top" className="max-w-xs text-xs leading-relaxed">
                    <p className="font-medium">{item.label}</p>
                    <p className="mt-0.5 opacity-90">{item.definition}</p>
                    <p className="mt-1 text-[11px] opacity-70">Period: {item.period_label}</p>
                  </TooltipContent>
                </Tooltip>
              </CardDescription>

              <CardTitle className="text-2xl font-semibold tracking-tight tabular-nums @[240px]/card:text-[28px]">
                {formatKpiValue(item)}
              </CardTitle>

              {hasDelta && (
                <CardAction>
                  <Badge
                    variant="outline"
                    className={
                      isNeutral
                        ? "gap-1 font-normal text-muted-foreground tabular-nums"
                        : isGood
                          ? "gap-1 border-emerald-500/30 bg-emerald-500/8 font-medium text-emerald-700 tabular-nums dark:text-emerald-400"
                          : "gap-1 border-rose-500/30 bg-rose-500/8 font-medium text-rose-700 tabular-nums dark:text-rose-400"
                    }
                  >
                    {isNeutral ? (
                      <MinusIcon className="size-3" />
                    ) : delta > 0 ? (
                      <TrendingUpIcon className="size-3" />
                    ) : (
                      <TrendingDownIcon className="size-3" />
                    )}
                    {delta > 0 ? "+" : ""}
                    {delta.toFixed(1)}%
                  </Badge>
                </CardAction>
              )}
            </CardHeader>
            <CardFooter className="flex-col items-start gap-0.5 px-4 text-xs">
              <span className="text-foreground/85">{item.subtitle}</span>
              <span className="text-[11px] text-muted-foreground">
                {item.period_label}
              </span>
            </CardFooter>
          </Card>
        )
      })}
    </div>
  )
}
