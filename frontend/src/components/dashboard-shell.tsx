"use client"

import * as React from "react"
import { AppSidebar } from "@/components/app-sidebar"
import { FilterBar } from "@/components/filter-bar"
import { SiteHeader } from "@/components/site-header"
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar"

export function DashboardShell({
  title,
  subtitle,
  actions,
  showFilters = true,
  children,
}: {
  title: string
  subtitle?: string
  actions?: React.ReactNode
  showFilters?: boolean
  children: React.ReactNode
}) {
  return (
    <SidebarProvider
      style={
        {
          "--sidebar-width": "calc(var(--spacing) * 64)",
          "--header-height": "calc(var(--spacing) * 14)",
        } as React.CSSProperties
      }
    >
      <AppSidebar variant="inset" />
      <SidebarInset>
        <SiteHeader title={title} subtitle={subtitle} actions={actions} />
        {showFilters && <FilterBar />}
        <div className="flex flex-1 flex-col">
          <div className="@container/main flex flex-1 flex-col gap-4 py-4 md:gap-5 md:py-5">
            {children}
          </div>
        </div>
      </SidebarInset>
    </SidebarProvider>
  )
}

