"use client"

import * as React from "react"
import { FilterXIcon, SlidersHorizontalIcon } from "lucide-react"

import { useFilters } from "@/components/filters-context"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

export function FilterBar() {
  const { filters, setFilter, resetFilters, activeCount, options } = useFilters()

  const filteredJobs = React.useMemo(() => {
    if (!options) return []
    if (!filters.department || filters.department === "all") return options.jobs
    return options.jobs.filter((j) => j.department === filters.department)
  }, [options, filters.department])

  return (
    <div className="flex flex-wrap items-center gap-2 border-b bg-muted/25 px-4 py-2.5 lg:px-6">
      <div className="mr-1 flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
        <SlidersHorizontalIcon className="size-3.5" />
        <span>Filters</span>
        {activeCount > 0 && (
          <Badge variant="secondary" className="h-4 px-1.5 text-[10px] tabular-nums">
            {activeCount}
          </Badge>
        )}
      </div>

      {/* Date Range */}
      <div className="flex items-center gap-1.5">
        <Input
          type="date"
          aria-label="Start date"
          value={filters.start_date || ""}
          min={options?.min_date || undefined}
          max={filters.end_date || options?.max_date || undefined}
          onChange={(e) => setFilter("start_date", e.target.value)}
          className="h-8 w-[120px] bg-background text-xs tabular-nums"
        />
        <span className="text-xs text-muted-foreground">to</span>
        <Input
          type="date"
          aria-label="End date"
          value={filters.end_date || ""}
          min={filters.start_date || options?.min_date || undefined}
          max={options?.max_date || undefined}
          onChange={(e) => setFilter("end_date", e.target.value)}
          className="h-8 w-[120px] bg-background text-xs tabular-nums"
        />
      </div>

      {/* Department */}
      <Select
        value={filters.department || "all"}
        onValueChange={(v) => setFilter("department", v || "all")}
      >
          <SelectTrigger size="sm" className="h-8 w-[136px] bg-background text-xs">
            <SelectValue placeholder="Department">
              {filters.department === "all" ? "All departments" : filters.department}
            </SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All departments</SelectItem>
            {options?.departments.map((d) => (
              <SelectItem key={d} value={d}>
                {d}
              </SelectItem>
            ))}
          </SelectContent>
      </Select>

      {/* Job Opening */}
      <Select
        value={filters.job_id || "all"}
        onValueChange={(v) => setFilter("job_id", v || "all")}
      >
          <SelectTrigger size="sm" className="h-8 w-[152px] bg-background text-xs">
            <SelectValue placeholder="Job opening">
              {filters.job_id === "all"
                ? "All job openings"
                : options?.jobs.find((j) => j.job_code === filters.job_id)?.title || filters.job_id}
            </SelectValue>
          </SelectTrigger>
          <SelectContent className="max-h-72">
            <SelectItem value="all">All job openings</SelectItem>
            {filteredJobs.map((j) => (
              <SelectItem key={j.job_code} value={j.job_code}>
                {j.title}
              </SelectItem>
            ))}
          </SelectContent>
      </Select>

      {/* Recruitment Source */}
      <Select
        value={filters.source || "all"}
        onValueChange={(v) => setFilter("source", v || "all")}
      >
          <SelectTrigger size="sm" className="h-8 w-[136px] bg-background text-xs">
            <SelectValue placeholder="Source">
              {filters.source === "all" ? "All sources" : filters.source}
            </SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All sources</SelectItem>
            {options?.sources.map((s) => (
              <SelectItem key={s} value={s}>
                {s}
              </SelectItem>
            ))}
          </SelectContent>
      </Select>

      {/* Stage */}
      <Select
        value={filters.stage || "all"}
        onValueChange={(v) => setFilter("stage", v || "all")}
      >
          <SelectTrigger size="sm" className="h-8 w-[126px] bg-background text-xs">
            <SelectValue placeholder="Stage">
              {filters.stage === "all" ? "All stages" : filters.stage}
            </SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All stages</SelectItem>
            {options?.stages.map((st) => (
              <SelectItem key={st} value={st}>
                {st}
              </SelectItem>
            ))}
          </SelectContent>
      </Select>

      {/* Outcome */}
      <Select
        value={filters.outcome || "all"}
        onValueChange={(v) => setFilter("outcome", v || "all")}
      >
          <SelectTrigger size="sm" className="h-8 w-[122px] bg-background text-xs">
            <SelectValue placeholder="Outcome">
              {filters.outcome === "all" ? "All outcomes" : filters.outcome}
            </SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All outcomes</SelectItem>
            {options?.outcomes.map((o) => (
              <SelectItem key={o} value={o}>
                {o}
              </SelectItem>
            ))}
          </SelectContent>
      </Select>

      {activeCount > 0 && (
        <Button
          variant="ghost"
          size="sm"
          onClick={resetFilters}
          className="h-8 gap-1 px-2 text-xs text-muted-foreground hover:text-foreground"
        >
          <FilterXIcon className="size-3.5" />
          Reset
        </Button>
      )}
    </div>
  )
}

