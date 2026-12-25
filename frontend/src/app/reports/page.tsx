"use client"

import * as React from "react"
import { FileDownIcon, FileSpreadsheetIcon, FileTextIcon } from "lucide-react"

import { api } from "@/lib/api"
import type { ReportCatalogResponse } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import { DashboardShell } from "@/components/dashboard-shell"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"

export default function ReportsPage() {
  const { filters, refreshNonce } = useFilters()
  const [catalog, setCatalog] = React.useState<ReportCatalogResponse | null>(null)

  React.useEffect(() => {
    api.getReportCatalog().then(setCatalog).catch(console.error)
  }, [refreshNonce])

  const triggerDownload = (url: string) => {
    window.open(url, "_blank", "noopener,noreferrer")
    setTimeout(() => {
      api.getReportCatalog().then(setCatalog).catch(console.error)
    }, 1500)
  }

  return (
    <DashboardShell
      title="Reports & Exports"
      subtitle="Generate downloadable CSV analytical datasets and formatted PDF business reports honoring active filters"
    >
      <div className="grid grid-cols-1 gap-4 px-4 lg:px-6 @xl/main:grid-cols-2 @5xl/main:grid-cols-3">
        {(catalog?.reports || []).map((rep) => (
          <Card key={rep.id} className="flex flex-col border-border/80 shadow-none">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base font-semibold">
                <FileTextIcon className="size-4 text-chart-1" />
                {rep.title}
              </CardTitle>
              <CardDescription className="text-xs leading-relaxed">
                {rep.description}
              </CardDescription>
            </CardHeader>
            <CardFooter className="mt-auto gap-2 pt-2">
              <Button
                variant="outline"
                size="sm"
                className="flex-1 gap-1.5"
                onClick={() => triggerDownload(api.getExportUrl(rep.id, "csv", filters))}
              >
                <FileSpreadsheetIcon className="size-3.5" />
                Export CSV
              </Button>
              <Button
                size="sm"
                className="flex-1 gap-1.5"
                onClick={() => triggerDownload(api.getExportUrl(rep.id, "pdf", filters))}
              >
                <FileDownIcon className="size-3.5" />
                Export PDF
              </Button>
            </CardFooter>
          </Card>
        ))}
      </div>

      <div className="px-4 lg:px-6">
        <Card className="border-border/80 shadow-none">
          <CardHeader>
            <CardTitle className="text-base font-semibold">Recent Export History</CardTitle>
            <CardDescription>Each report includes reporting period, metric definitions, key observations, and data limitations</CardDescription>
          </CardHeader>
          <CardContent className="px-0">
            <div className="overflow-x-auto border-t">
              <Table>
                <TableHeader>
                  <TableRow className="bg-muted/35 hover:bg-muted/35">
                    <TableHead className="pl-6 text-xs">File Name</TableHead>
                    <TableHead className="text-xs">Type</TableHead>
                    <TableHead className="text-xs">Format</TableHead>
                    <TableHead className="text-xs">Period</TableHead>
                    <TableHead className="text-right text-xs">Rows</TableHead>
                    <TableHead className="pr-6 text-right text-xs">Generated</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {catalog && catalog.recent.length > 0 ? (
                    catalog.recent.map((r) => (
                      <TableRow key={r.report_id}>
                        <TableCell className="pl-6 font-mono text-xs">{r.file_name}</TableCell>
                        <TableCell className="text-xs capitalize">{r.report_type}</TableCell>
                        <TableCell>
                          <Badge variant="outline" className="text-[10px] uppercase">{r.report_format}</Badge>
                        </TableCell>
                        <TableCell className="text-xs text-muted-foreground">{r.period_label || "—"}</TableCell>
                        <TableCell className="text-right text-xs tabular-nums">{r.row_count}</TableCell>
                        <TableCell className="pr-6 text-right text-xs text-muted-foreground">
                          {new Date(r.generated_at).toLocaleString()}
                        </TableCell>
                      </TableRow>
                    ))
                  ) : (
                    <TableRow>
                      <TableCell colSpan={6} className="py-8 text-center text-xs text-muted-foreground">
                        No reports exported yet. Choose any report above to download CSV or PDF.
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </div>
          </CardContent>
        </Card>
      </div>
    </DashboardShell>
  )
}

