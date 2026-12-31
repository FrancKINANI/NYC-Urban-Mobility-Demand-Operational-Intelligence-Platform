import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  api,
  describeApiError,
  isAbortError,
  toQueryParams,
} from "../services/api";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("toQueryParams", () => {
  it("sérialise de façon déterministe et omet les valeurs absentes", () => {
    const params = toQueryParams({
      to: "2025-01-07",
      from: "2025-01-01",
      zone_id: undefined,
      borough: "",
      page: 2,
      limit: 100,
      empty: null,
    });
    expect(params.toString()).toBe(
      "from=2025-01-01&limit=100&page=2&to=2025-01-07",
    );
  });

  it("conserve les booléens et les zéros", () => {
    expect(toQueryParams({ flag: false, count: 0 }).toString()).toBe(
      "count=0&flag=false",
    );
  });
});

describe("api client", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it("construit l'URL et transmet les paramètres", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        meta: {},
        filters: {},
        data: [],
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await api.demand({
      from: "2025-01-01",
      to: "2025-01-07",
      granularity: "day",
      borough: "Manhattan",
    });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe(
      "http://127.0.0.1:8000/api/v1/analytics/demand?borough=Manhattan&from=2025-01-01&granularity=day&to=2025-01-07",
    );
    expect(init.method).toBe("GET");
    expect(init.headers).toEqual({ Accept: "application/json" });
    expect(init.signal).toBeInstanceOf(AbortSignal);
  });

  it("construit l'URL forecast avec zone et modèle optionnels", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ meta: {}, filters: {}, data: [] }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await api.forecast({
      from: "2025-11-01",
      to: "2025-11-01",
      zone_id: 161,
      model_version: "seasonal_blend_v1",
    });

    const [url] = fetchMock.mock.calls[0] as [string];
    expect(url).toBe(
      "http://127.0.0.1:8000/api/v1/analytics/forecast?from=2025-11-01&model_version=seasonal_blend_v1&to=2025-11-01&zone_id=161",
    );
  });

  it("mappe les erreurs HTTP structurées de l'API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse(
          {
            error: {
              code: "ZONE_NOT_FOUND",
              message: "Zone inconnue",
              details: { zone_id: 999 },
            },
          },
          404,
        ),
      ),
    );

    await expect(
      api.demand({
        from: "2025-01-01",
        to: "2025-01-07",
        granularity: "day",
        zone_id: 999,
      }),
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
      code: "ZONE_NOT_FOUND",
      message: "Zone inconnue",
      details: { zone_id: 999 },
    });
  });

  it("gère une réponse non JSON", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("not-json", { status: 200 })),
    );
    await expect(api.health()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  });

  it("convertit une erreur réseau en ApiError NETWORK_ERROR", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    );
    await expect(api.health()).rejects.toMatchObject({
      status: 0,
      code: "NETWORK_ERROR",
    });
  });

  it("gère le timeout", async () => {
    vi.useFakeTimers();
    const fetchMock = vi.fn().mockImplementation(
      (_url: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const promise = api.health();
    const assertion = expect(promise).rejects.toMatchObject({ code: "TIMEOUT" });
    await vi.advanceTimersByTimeAsync(15_000);
    await assertion;
  });

  it("propage l'annulation externe sans la transformer en timeout", async () => {
    const fetchMock = vi.fn().mockImplementation(
      (_url: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();
    const promise = api.health(controller.signal);
    controller.abort();
    await expect(promise).rejects.toSatisfy(isAbortError);
  });
});

describe("describeApiError", () => {
  it("traduit les codes connus en messages compréhensibles", () => {
    expect(
      describeApiError(new ApiError(503, "MONGODB_UNAVAILABLE", "raw")),
    ).toContain("MongoDB");
    expect(describeApiError(new ApiError(404, "NO_ACTIVE_RUN", "raw"))).toContain(
      "run",
    );
    expect(
      describeApiError(new ApiError(404, "FORECAST_NOT_FOUND", "raw")),
    ).toContain("Aucune prévision publiée");
    expect(describeApiError(new ApiError(400, "INVALID_PARAMETER", "Paramètre invalide"))).toBe(
      "Paramètre invalide",
    );
  });
});
