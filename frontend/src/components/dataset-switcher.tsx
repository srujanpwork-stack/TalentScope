"use client"

import * as React from "react"
import Link from "next/link"
import { CheckIcon, ChevronDownIcon, DatabaseIcon, Loader2Icon, Settings2Icon } from "lucide-react"
import { toast } from "sonner"

import { api } from "@/lib/api"
import type { DatasetsResponse } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

export function DatasetSwitcher() {
  const { refreshNonce, triggerRefresh, resetFilters } = useFilters()
  const [data, setData] = React.useState<DatasetsResponse | null>(null)
  const [switchingKey, setSwitchingKey] = React.useState<string | null>(null)

  React.useEffect(() => {
    let cancelled = false
    api
      .getDatasets()
      .then((res) => {
        if (!cancelled) setData(res)
      })
      .catch((err) => {
        console.error("Failed to fetch datasets:", err)
      })
    return () => {
      cancelled = true
    }
  }, [refreshNonce])

  const activeDataset = React.useMemo(
    () => data?.datasets.find((d) => d.active) ?? null,
    [data]
  )

  const handleSwitch = async (key: string, name: string) => {
    if (switchingKey || key === activeDataset?.key) return
    setSwitchingKey(key)
    const toastId = toast.loading(`Switching to ${name}…`)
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

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="outline"
            size="sm"
            disabled={Boolean(switchingKey)}
            className="gap-1.5"
            aria-label="Switch active dataset"
          />
        }
      >
        {switchingKey ? (
          <Loader2Icon className="size-3.5 animate-spin text-muted-foreground" />
        ) : (
          <DatabaseIcon className="size-3.5 text-muted-foreground" />
        )}
        <span className="hidden max-w-[140px] truncate sm:inline">
          {switchingKey
            ? "Switching…"
            : activeDataset
              ? activeDataset.short_label
              : "Dataset"}
        </span>
        <ChevronDownIcon className="size-3.5 text-muted-foreground" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80 p-1.5">
        <DropdownMenuGroup>
          <DropdownMenuLabel className="flex items-center justify-between px-2 py-1.5 text-xs">
            <span>Active Dataset</span>
            {data && (
              <span className="font-mono text-[10px] font-normal text-muted-foreground tabular-nums">
                {data.active_applications.toLocaleString()} rows
              </span>
            )}
          </DropdownMenuLabel>
          <DropdownMenuSeparator />
          {(data?.datasets ?? []).map((ds) => {
            const isActive = ds.active
            const isLoading = switchingKey === ds.key
            return (
              <DropdownMenuItem
                key={ds.key}
                disabled={!ds.available || Boolean(switchingKey)}
                onClick={() => handleSwitch(ds.key, ds.name)}
                className="flex cursor-pointer flex-col items-start gap-1 rounded-md px-2.5 py-2"
              >
                <div className="flex w-full items-center justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-1.5">
                    <span className="truncate text-xs font-medium">{ds.name}</span>
                  </div>
                  <div className="flex shrink-0 items-center gap-1.5">
                    <Badge variant="outline" className="h-4 px-1.5 text-[10px] font-normal">
                      {ds.source_label}
                    </Badge>
                    {isLoading ? (
                      <Loader2Icon className="size-3.5 animate-spin text-muted-foreground" />
                    ) : isActive ? (
                      <CheckIcon className="size-3.5 text-emerald-600" />
                    ) : null}
                  </div>
                </div>
                <div className="flex w-full items-center justify-between gap-2 text-[11px] text-muted-foreground">
                  <span className="truncate">{ds.records_label}</span>
                  <span className="shrink-0 tabular-nums">{ds.date_range}</span>
                </div>
              </DropdownMenuItem>
            )
          })}
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          render={<Link href="/ingestion" />}
          className="flex items-center gap-2 px-2.5 py-1.5 text-xs text-muted-foreground"
        >
          <Settings2Icon className="size-3.5" />
          <span>Manage datasets &amp; upload CSV/XLSX</span>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

