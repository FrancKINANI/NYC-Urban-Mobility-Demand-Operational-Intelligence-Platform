import type {
  DemandEnvelope,
  DemandParams,
  ErrorResponse,
  ForecastEnvelope,
  ForecastParams,
  HealthResponse,
  OdFlowEnvelope,
  OdFlowParams,
  OverviewEnvelope,
  OverviewParams,
  PerformanceEnvelope,
  PerformanceParams,
  RunsEnvelope,
  ZonesEnvelope,
} from "../types/api";

const DEFAULT_TIMEOUT_MS = 15_000;

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export type QueryValue = string | number | boolean | null | undefined;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function toQueryParams(
  params: Record<string, QueryValue>,
): URLSearchParams {
  const search = new URLSearchParams();
  const entries = Object.entries(params)
    .filter(([, value]) => value !== undefined && value !== null && value !== "")
    .sort(([left], [right]) => left.localeCompare(right));
  for (const [key, value] of entries) {
    search.set(key, String(value));
  }
  return search;
}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "MONGODB_UNAVAILABLE") {
      return "MongoDB est indisponible. Réessayez lorsque le service est rétabli.";
    }
    if (error.code === "NO_ACTIVE_RUN") {
      return "Aucun run analytique réussi n'est disponible pour ce dataset.";
    }
    if (error.code === "ZONE_NOT_FOUND") {
      return "La zone demandée n'existe pas dans le référentiel.";
    }
    if (error.code === "FORECAST_NOT_FOUND") {
      return "Aucune prévision publiée n'est disponible pour ce dataset, ce run ou cette version de modèle.";
    }
    if (error.code === "FORECAST_UNAVAILABLE") {
      return "Le service de prévision n'est pas configuré sur cette instance de l'API.";
    }
    if (error.code === "TIMEOUT") {
      return "L'API n'a pas répondu dans le délai imparti. Réessayez.";
    }
    if (error.code === "NETWORK_ERROR") {
      return `Impossible de joindre l'API à ${API_BASE_URL}. Vérifiez que le backend est démarré.`;
    }
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Une erreur inattendue est survenue.";
}

async function parseErrorResponse(response: Response): Promise<ApiError> {
  let payload: Partial<ErrorResponse> | null = null;
  try {
    payload = (await response.json()) as Partial<ErrorResponse>;
  } catch {
    payload = null;
  }
  const detail = payload?.error;
  return new ApiError(
    response.status,
    detail?.code ?? `HTTP_${response.status}`,
    detail?.message ?? `L'API a répondu avec le statut ${response.status}.`,
    detail?.details ?? {},
  );
}

async function request<T>(
  path: string,
  params: Record<string, QueryValue> = {},
  signal?: AbortSignal,
  timeoutMs = DEFAULT_TIMEOUT_MS,
): Promise<T> {
  const query = toQueryParams(params);
  const url = `${API_BASE_URL}${path}${query.size > 0 ? `?${query.toString()}` : ""}`;
  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  const timeoutId = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    const response = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    if (!response.ok) {
      throw await parseErrorResponse(response);
    }
    try {
      return (await response.json()) as T;
    } catch {
      throw new ApiError(
        0,
        "INVALID_RESPONSE",
        "La réponse de l'API n'est pas un JSON valide.",
      );
    }
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    if (isAbortError(error)) {
      if (timedOut) {
        throw new ApiError(
          0,
          "TIMEOUT",
          "L'API n'a pas répondu dans le délai imparti.",
        );
      }
      throw error;
    }
    throw new ApiError(
      0,
      "NETWORK_ERROR",
      "Impossible de joindre l'API.",
    );
  } finally {
    window.clearTimeout(timeoutId);
    signal?.removeEventListener("abort", onExternalAbort);
  }
}

export const api = {
  health: (signal?: AbortSignal) => request<HealthResponse>("/health", {}, signal),
  runs: (limit = 20, signal?: AbortSignal) =>
    request<RunsEnvelope>("/api/v1/meta/runs", { limit }, signal),
  zones: (signal?: AbortSignal) =>
    request<ZonesEnvelope>("/api/v1/zones", {}, signal),
  overview: (params: OverviewParams, signal?: AbortSignal) =>
    request<OverviewEnvelope>(
      "/api/v1/analytics/overview",
      { ...params },
      signal,
    ),
  demand: (params: DemandParams, signal?: AbortSignal) =>
    request<DemandEnvelope>(
      "/api/v1/analytics/demand",
      { ...params },
      signal,
    ),
  performance: (params: PerformanceParams, signal?: AbortSignal) =>
    request<PerformanceEnvelope>(
      "/api/v1/analytics/performance",
      { ...params },
      signal,
    ),
  odFlows: (params: OdFlowParams, signal?: AbortSignal) =>
    request<OdFlowEnvelope>(
      "/api/v1/analytics/od-flows",
      { ...params },
      signal,
    ),
  forecast: (params: ForecastParams, signal?: AbortSignal) =>
    request<ForecastEnvelope>(
      "/api/v1/analytics/forecast",
      { ...params },
      signal,
    ),
};
