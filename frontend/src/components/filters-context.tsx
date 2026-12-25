"use client"

import * as React from "react"
import { api } from "@/lib/api"
import type { DashboardFilters, FilterOptions } from "@/lib/types"

interface FiltersContextValue {
  filters: DashboardFilters
  setFilter: <K extends keyof DashboardFilters>(key: K, value: DashboardFilters[K]) => void
  resetFilters: () => void
  activeCount: number
  options: FilterOptions | null
  refreshNonce: number
  triggerRefresh: () => void
  darkMode: boolean
  toggleDarkMode: () => void
}

const FiltersContext = React.createContext<FiltersContextValue | null>(null)

const EMPTY_FILTERS: DashboardFilters = {
  start_date: "",
  end_date: "",
  department: "all",
  job_id: "all",
  source: "all",
  stage: "all",
  outcome: "all",
}

export function FiltersProvider({ children }: { children: React.ReactNode }) {
  const [filters, setFilters] = React.useState<DashboardFilters>(EMPTY_FILTERS)
  const [options, setOptions] = React.useState<FilterOptions | null>(null)
  const [refreshNonce, setRefreshNonce] = React.useState(0)
  const [darkMode, setDarkMode] = React.useState(false)

  React.useEffect(() => {
    api
      .getFilters()
      .then((opts) => {
        setOptions(opts)
      })
      .catch((err) => {
        console.error("Failed to load filter options:", err)
      })
  }, [refreshNonce])

  React.useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("talentscope-theme") : null
    if (saved === "dark") {
      document.documentElement.classList.add("dark")
      setDarkMode(true)
    }
  }, [])

  const setFilter = React.useCallback(
    <K extends keyof DashboardFilters>(key: K, value: DashboardFilters[K]) => {
      setFilters((prev) => {
        const next = { ...prev, [key]: value }
        if (key === "department" && value !== prev.department) {
          next.job_id = "all"
        }
        return next
      })
    },
    []
  )

  const resetFilters = React.useCallback(() => {
    setFilters(EMPTY_FILTERS)
  }, [])

  const triggerRefresh = React.useCallback(() => {
    setRefreshNonce((n) => n + 1)
  }, [])

  const toggleDarkMode = React.useCallback(() => {
    setDarkMode((prev) => {
      const next = !prev
      document.documentElement.classList.toggle("dark", next)
      try {
        localStorage.setItem("talentscope-theme", next ? "dark" : "light")
      } catch {
        // ignore storage errors
      }
      return next
    })
  }, [])

  const activeCount = React.useMemo(() => {
    return Object.entries(filters).filter(
      ([, v]) => v && v !== "all"
    ).length
  }, [filters])

  return (
    <FiltersContext.Provider
      value={{
        filters,
        setFilter,
        resetFilters,
        activeCount,
        options,
        refreshNonce,
        triggerRefresh,
        darkMode,
        toggleDarkMode,
      }}
    >
      {children}
    </FiltersContext.Provider>
  )
}

export function useFilters() {
  const ctx = React.useContext(FiltersContext)
  if (!ctx) throw new Error("useFilters must be used inside FiltersProvider")
  return ctx
}

