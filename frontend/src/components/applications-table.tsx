"use client"

import * as React from "react"
import { AlertTriangleIcon, ChevronLeftIcon, ChevronRightIcon, SearchIcon } from "lucide-react"

import { api } from "@/lib/api"
import type { ApplicationsTableResponse, DashboardFilters } from "@/lib/types"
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
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"

const OUTCOME_STYLE: Record<string, string> = {
  Hired: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
  "In Pipeline": "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-400",
  Rejected: "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-400",
  Withdrawn: "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-400",
  "Offer Declined": "border-orange-500/30 bg-orange-500/10 text-orange-700 dark:text-orange-400",
}

export function ApplicationsTable({
  filters,
  refreshNonce,
}: {
  filters: DashboardFilters
  refreshNonce: number
}) {
  const [search, setSearch] = React.useState("")
  const [debounced, setDebounced] = React.useState("")
  const [page, setPage] = React.useState(0)
  const [data, setData] = React.useState<ApplicationsTableResponse | null>(null)
  const [loading, setLoading] = React.useState(true)
  const pageSize = 12

  React.useEffect(() => {
    const t = setTimeout(() => {
      setDebounced(search)
      setPage(0)
    }, 250)
    return () => clearTimeout(t)
  }, [search])

  React.useEffect(() => {
    setPage(0)
  }, [filters])

  React.useEffect(() => {
    let active = true
    setLoading(true)
    api
      .getApplications(filters, debounced, pageSize, page * pageSize)
      .then((res) => {
        if (active) setData(res)
      })
      .catch((err) => console.error(err))
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [filters, debounced, page, refreshNonce])

  const totalPages = data ? Math.max(1, Math.ceil(data.total / pageSize)) : 1

  return (
    <Card className="border-border/80 shadow-none">
      <CardHeader className="gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <CardTitle className="text-base font-semibold">
            Application Records
          </CardTitle>
          <CardDescription className="tabular-nums">
            {data ? `${data.total.toLocaleString()} matching applications` : "Loading recruitment records..."}
          </CardDescription>
        </div>
        <CardAction className="w-full sm:w-auto">
          <div className="relative w-full sm:w-64">
            <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search candidate, role, source..."
              className="h-8 pl-8 text-xs"
            />
          </div>
        </CardAction>
      </CardHeader>

      <CardContent className="px-0">
        <div className="overflow-x-auto border-y">
          <Table>
            <TableHeader>
              <TableRow className="bg-muted/35 hover:bg-muted/35">
                <TableHead className="pl-6 text-xs">Application</TableHead>
                <TableHead className="text-xs">Candidate</TableHead>
                <TableHead className="text-xs">Role & Dept</TableHead>
                <TableHead className="text-xs">Source</TableHead>
                <TableHead className="text-xs">Stage</TableHead>
                <TableHead className="text-right text-xs">Score</TableHead>
                <TableHead className="text-right text-xs">TTH</TableHead>
                <TableHead className="pr-6 text-xs">Outcome</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {loading ? (
                Array.from({ length: 6 }).map((_, i) => (
                  <TableRow key={i}>
                    <TableCell colSpan={8} className="px-6 py-3">
                      <Skeleton className="h-4 w-full" />
                    </TableCell>
                  </TableRow>
                ))
              ) : data && data.rows.length > 0 ? (
                data.rows.map((row) => (
                  <TableRow key={row.application_code}>
                    <TableCell className="pl-6 font-mono text-xs text-muted-foreground tabular-nums">
                      <div className="flex items-center gap-1.5">
                        {row.application_code}
                        {(row.has_data_warning || row.is_score_flagged) && (
                          <span title="Record contains a data quality warning">
                            <AlertTriangleIcon className="size-3.5 text-amber-500" />
                          </span>
                        )}
                      </div>
                      <div className="text-[11px]">{row.application_date}</div>
                    </TableCell>
                    <TableCell className="text-sm font-medium">
                      <div>{row.full_name}</div>
                      <div className="text-xs font-normal text-muted-foreground tabular-nums">
                        {row.experience_years !== null ? `${row.experience_years} yrs exp` : "—"}
                      </div>
                    </TableCell>
                    <TableCell className="text-xs">
                      <div className="font-medium text-foreground">{row.job_title}</div>
                      <div className="text-muted-foreground">{row.department}</div>
                    </TableCell>
                    <TableCell className="text-xs">{row.source_name}</TableCell>
                    <TableCell className="text-xs">{row.current_stage}</TableCell>
                    <TableCell className="text-right text-xs tabular-nums">
                      {row.assessment_score !== null ? (
                        <span className={row.is_score_flagged ? "font-medium text-rose-600" : ""}>
                          {row.assessment_score.toFixed(1)}
                          {row.is_score_flagged ? " *" : ""}
                        </span>
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </TableCell>
                    <TableCell className="text-right text-xs tabular-nums">
                      {row.time_to_hire_days !== null ? (
                        `${row.time_to_hire_days.toFixed(0)} d`
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </TableCell>
                    <TableCell className="pr-6">
                      <Badge
                        variant="outline"
                        className={`text-[11px] font-medium ${OUTCOME_STYLE[row.final_outcome] || ""}`}
                      >
                        {row.final_outcome}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={8} className="py-10 text-center text-sm text-muted-foreground">
                    No applications match the active filters or search query.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>

        <div className="flex items-center justify-between px-6 pt-3 text-xs text-muted-foreground">
          <span className="tabular-nums">
            Page {page + 1} of {totalPages}
          </span>
          <div className="flex items-center gap-1.5">
            <Button
              variant="outline"
              size="sm"
              className="h-7 px-2"
              disabled={page === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
            >
              <ChevronLeftIcon className="size-3.5" />
              Prev
            </Button>
            <Button
              variant="outline"
              size="sm"
              className="h-7 px-2"
              disabled={page + 1 >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
              <ChevronRightIcon className="size-3.5" />
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

