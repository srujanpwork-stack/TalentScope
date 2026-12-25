"use client"

import * as React from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  ActivityIcon,
  BarChart3Icon,
  ClockIcon,
  CompassIcon,
  FileDownIcon,
  FilterIcon,
  LayoutDashboardIcon,
  ShieldAlertIcon,
  UploadCloudIcon,
  GraduationCapIcon,
} from "lucide-react"

import { api } from "@/lib/api"
import type { DatasetsResponse } from "@/lib/types"
import { useFilters } from "@/components/filters-context"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"
import { Badge } from "@/components/ui/badge"

const ANALYTICS_NAV = [
  { title: "Overview", url: "/", icon: LayoutDashboardIcon },
  { title: "Hiring Funnel", url: "/funnel", icon: FilterIcon },
  { title: "Channels", url: "/channels", icon: BarChart3Icon },
  { title: "Assessments", url: "/assessments", icon: GraduationCapIcon },
  { title: "Time to Hire", url: "/efficiency", icon: ClockIcon },
]

const OPERATIONS_NAV = [
  { title: "Data Quality & Anomalies", url: "/quality", icon: ShieldAlertIcon },
  { title: "Data Ingestion", url: "/ingestion", icon: UploadCloudIcon },
  { title: "Reports & Exports", url: "/reports", icon: FileDownIcon },
]

export function AppSidebar({ ...props }: React.ComponentProps<typeof Sidebar>) {
  const pathname = usePathname()
  const { refreshNonce } = useFilters()
  const [dsInfo, setDsInfo] = React.useState<DatasetsResponse | null>(null)

  React.useEffect(() => {
    let active = true
    api.getDatasets().then((res) => active && setDsInfo(res)).catch(() => { })
    return () => {
      active = false
    }
  }, [refreshNonce])

  const activeDs = dsInfo?.datasets.find((d) => d.active)

  const isActive = (url: string) =>
    url === "/" ? pathname === "/" : pathname?.startsWith(url)

  return (
    <Sidebar collapsible="offcanvas" {...props}>
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              size="lg"
              render={<Link href="/" />}
              className="data-[slot=sidebar-menu-button]:p-2"
            >
              <div className="flex size-8 items-center justify-center rounded-md bg-primary text-primary-foreground">
                <CompassIcon className="size-4" />
              </div>
              <div className="grid flex-1 text-left leading-tight">
                <span className="truncate text-sm font-semibold tracking-tight">
                  TalentScope
                </span>
                <span className="truncate text-xs text-muted-foreground">
                  Recruitment Analytics
                </span>
              </div>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>Analytics</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {ANALYTICS_NAV.map((item) => {
                const Icon = item.icon
                return (
                  <SidebarMenuItem key={item.url}>
                    <SidebarMenuButton
                      isActive={isActive(item.url)}
                      tooltip={item.title}
                      render={<Link href={item.url} />}
                    >
                      <Icon className="size-4" />
                      <span>{item.title}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                )
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>

        <SidebarGroup>
          <SidebarGroupLabel>Data & Reporting</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {OPERATIONS_NAV.map((item) => {
                const Icon = item.icon
                return (
                  <SidebarMenuItem key={item.url}>
                    <SidebarMenuButton
                      isActive={isActive(item.url)}
                      tooltip={item.title}
                      render={<Link href={item.url} />}
                    >
                      <Icon className="size-4" />
                      <span>{item.title}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                )
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <div className="rounded-lg border border-sidebar-border bg-card p-3 text-xs">
          <div className="flex items-center justify-between gap-2 font-medium text-foreground">
            <span className="inline-flex items-center gap-1.5">
              <ActivityIcon className="size-3.5 text-chart-2" />
              PostgreSQL Live
            </span>
            <Badge variant="outline" className="px-1.5 py-0 text-[10px] font-normal">
              {activeDs ? activeDs.license : "Live"}
            </Badge>
          </div>
          <p className="mt-1.5 leading-relaxed text-muted-foreground">
            {activeDs
              ? `${activeDs.name} (${dsInfo?.active_applications.toLocaleString()} rows).`
              : "Connected to live PostgreSQL analytics database."}
          </p>
        </div>
      </SidebarFooter>
    </Sidebar>
  )
}
