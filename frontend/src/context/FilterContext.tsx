import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { apiClient } from "../api/client";
import type { AnalyticsFilters, FilterOptionsResponse } from "../types/api";
import { useAuth } from "./AuthContext";

interface FilterContextValue {
  filters: AnalyticsFilters;
  options: FilterOptionsResponse | null;
  optionsLoading: boolean;
  activeFilterCount: number;
  setFilter: (key: keyof AnalyticsFilters, value: string | undefined) => void;
  setFilters: (next: AnalyticsFilters) => void;
  resetFilters: () => void;
  reloadOptions: () => Promise<void>;
}

const FilterContext = createContext<FilterContextValue | null>(null);

export function GlobalFilterProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [filters, setFiltersState] = useState<AnalyticsFilters>({});
  const [options, setOptions] = useState<FilterOptionsResponse | null>(null);
  const [optionsLoading, setOptionsLoading] = useState(false);

  const reloadOptions = useCallback(async () => {
    if (!user) {
      setOptions(null);
      return;
    }
    setOptionsLoading(true);
    try {
      const res = await apiClient.analytics.filters();
      setOptions(res);
    } catch {
      // ignore unauthenticated option fetch failures
    } finally {
      setOptionsLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void reloadOptions();
  }, [reloadOptions]);

  const setFilter = useCallback((key: keyof AnalyticsFilters, value: string | undefined) => {
    setFiltersState((prev) => {
      const next = { ...prev };
      if (!value) {
        delete next[key];
      } else {
        next[key] = value;
      }
      return next;
    });
  }, []);

  const setFilters = useCallback((next: AnalyticsFilters) => {
    setFiltersState(next);
  }, []);

  const resetFilters = useCallback(() => {
    setFiltersState({});
  }, []);

  const activeFilterCount = useMemo(
    () => Object.values(filters).filter((v) => v !== undefined && v !== "").length,
    [filters]
  );

  return (
    <FilterContext.Provider
      value={{
        filters,
        options,
        optionsLoading,
        activeFilterCount,
        setFilter,
        setFilters,
        resetFilters,
        reloadOptions,
      }}
    >
      {children}
    </FilterContext.Provider>
  );
}

export function useGlobalFilters(): FilterContextValue {
  const ctx = useContext(FilterContext);
  if (!ctx) throw new Error("useGlobalFilters must be used inside GlobalFilterProvider");
  return ctx;
}
