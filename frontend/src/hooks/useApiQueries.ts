import { useQuery } from "@tanstack/react-query";

import { ApiError, api } from "../services/api";
import type {
  DemandParams,
  ForecastParams,
  OdFlowParams,
  OverviewParams,
  PerformanceParams,
} from "../types/api";

function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof ApiError) {
    if (error.status >= 400 && error.status < 500) {
      return false;
    }
  }
  return failureCount < 1;
}

const SHARED_QUERY_OPTIONS = {
  retry: shouldRetry,
  refetchOnWindowFocus: false,
} as const;

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: ({ signal }) => api.health(signal),
    staleTime: 30_000,
    ...SHARED_QUERY_OPTIONS,
  });
}

export function useRuns(limit = 20) {
  return useQuery({
    queryKey: ["runs", limit],
    queryFn: ({ signal }) => api.runs(limit, signal),
    staleTime: 60_000,
    ...SHARED_QUERY_OPTIONS,
  });
}

export function useZones() {
  return useQuery({
    queryKey: ["zones"],
    queryFn: ({ signal }) => api.zones(signal),
    staleTime: 5 * 60_000,
    ...SHARED_QUERY_OPTIONS,
  });
}

export function useOverview(params: OverviewParams) {
  return useQuery({
    queryKey: ["overview", params],
    queryFn: ({ signal }) => api.overview(params, signal),
    staleTime: 60_000,
    ...SHARED_QUERY_OPTIONS,
  });
}

export function useDemand(params: DemandParams, enabled = true) {
  return useQuery({
    queryKey: ["demand", params],
    queryFn: ({ signal }) => api.demand(params, signal),
    staleTime: 60_000,
    enabled,
    ...SHARED_QUERY_OPTIONS,
  });
}

export function usePerformance(params: PerformanceParams, enabled = true) {
  return useQuery({
    queryKey: ["performance", params],
    queryFn: ({ signal }) => api.performance(params, signal),
    staleTime: 60_000,
    enabled,
    ...SHARED_QUERY_OPTIONS,
  });
}

export function useOdFlows(params: OdFlowParams, enabled = true) {
  return useQuery({
    queryKey: ["od-flows", params],
    queryFn: ({ signal }) => api.odFlows(params, signal),
    staleTime: 60_000,
    enabled,
    ...SHARED_QUERY_OPTIONS,
  });
}

export function useForecast(params: ForecastParams, enabled = true) {
  return useQuery({
    queryKey: ["forecast", params],
    queryFn: ({ signal }) => api.forecast(params, signal),
    staleTime: 60_000,
    enabled,
    ...SHARED_QUERY_OPTIONS,
  });
}
