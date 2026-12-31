import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../app/App";
import { createQueryClient } from "../app/queryClient";
import type {
  DemandEnvelope,
  ForecastEnvelope,
  Meta,
  OdFlowEnvelope,
  OverviewEnvelope,
  PerformanceEnvelope,
  RunsEnvelope,
  ZonesEnvelope,
} from "../types/api";

const baseMeta: Meta = {
  dataset_version: "yellow_2025_v001",
  run_id: "run_test_001",
  generated_at: "2026-12-31T10:00:00Z",
  cached: true,
  timezone: "America/New_York",
  data_period: { from: "2025-01-01", to: "2025-01-07" },
  warnings: [
    "Les volumes représentent la demande observée, pas la demande non satisfaite.",
  ],
  pagination: null,
};

function envelope<T>(data: T[], overrides: Partial<Meta> = {}) {
  return {
    meta: { ...baseMeta, ...overrides },
    filters: {},
    data,
  };
}

const zones: ZonesEnvelope = envelope([
  { location_id: 1, borough: "Manhattan", zone: "Midtown", service_zone: "Yellow Zone" },
  { location_id: 2, borough: "Queens", zone: "Astoria", service_zone: "Boro Zone" },
]);

const runs: RunsEnvelope = envelope([
  {
    run_id: "run_test_001",
    dataset_version: "yellow_2025_v001",
    started_at: "2026-12-29T18:42:00Z",
    completed_at: "2026-12-29T18:50:00Z",
    status: "SUCCEEDED",
    code_version: "abc123",
    config_hash: "hash",
    input_files: 12,
    raw_rows: 48700000,
    valid_rows: 48000000,
    flagged_rows: 100,
    rejected_rows: 50,
    notes: null,
  },
]);

function overviewEnvelope(masked = true): OverviewEnvelope {
  return envelope([
    {
      pickups_total: 1500,
      trips_total: 1490,
      mean_duration_min: 14.25,
      median_duration_min: null,
      mean_distance_mi: 3.5,
      mean_speed_mph: 12.75,
      speed_valid_count: 1400,
      flagged_count: 12,
      comparison: {
        reference_period: { from: "2024-12-25", to: "2024-12-31" },
        current_pickups: 1500,
        previous_pickups: masked ? 12 : 1200,
        variation_pct: masked ? null : 25,
        variation_pct_masked: masked,
        mask_reason: masked ? "REFERENCE_BELOW_THRESHOLD_20" : null,
      },
    },
  ]);
}

const demandEnvelope: DemandEnvelope = envelope([
  { day_start: "2025-01-01", pickup_location_id: 1, pickup_count: 100 },
  { day_start: "2025-01-02", pickup_location_id: 2, pickup_count: 50 },
]);

const performanceEnvelope: PerformanceEnvelope = envelope([
  {
    day_start: "2025-01-01",
    pickup_location_id: 1,
    trip_count: 10,
    sum_duration_min: 100,
    mean_duration_min: 10,
    median_duration_min: null,
    sum_distance_mi: 30,
    mean_distance_mi: 3,
    speed_valid_count: 8,
    sum_speed_mph: 96,
    mean_speed_mph: 12,
    flagged_count: 1,
  },
]);

function forecastEnvelope(zoneId = 1, date = "2025-11-01"): ForecastEnvelope {
  const data = Array.from({ length: 24 }, (_, hour) => ({
    target_hour: `${date}T${String(hour).padStart(2, "0")}:00:00`,
    pickup_location_id: zoneId,
    predicted_pickups: 50 + hour,
    horizon_hour: hour + 1,
    forecast_origin: "2025-10-31T23:00:00",
    forecast_timestamp: "2026-12-31T13:01:35Z",
    model_version: "seasonal_blend_v1",
    model_type: "seasonal_profile_blend",
    dataset_version: "yellow_2025_v001",
    run_id: "run_test_001",
    generated_at: "2026-12-31T13:01:35Z",
  }));
  return envelope(data, {
    data_period: { from: date, to: date },
    warnings: [
      "Les prévisions reposent sur les données historiques disponibles de 2025. Elles ne représentent pas une estimation de la demande actuelle de 2026.",
      "Les volumes représentent la demande observée, pas la demande non satisfaite.",
    ],
  });
}

function odEnvelope(page: number): OdFlowEnvelope {
  const limit = 100;
  const totalItems = 150;
  const totalPages = 2;
  return envelope(
    [
      {
        period_start: "2025-01-01",
        pickup_location_id: 1,
        dropoff_location_id: 2,
        trip_count: page === 1 ? 40 : 25,
      },
    ],
    {
      pagination: {
        page,
        limit,
        total_items: totalItems,
        total_pages: totalPages,
        has_next: page < totalPages,
        has_previous: page > 1,
      },
    },
  );
}

type Handler = (url: URL) => { status: number; body: unknown };

function defaultHandler(url: URL): { status: number; body: unknown } {
  if (url.pathname === "/health") {
    return { status: 200, body: { status: "ok", mongodb: "ok", redis: "ok" } };
  }
  if (url.pathname === "/api/v1/meta/runs") {
    return { status: 200, body: runs };
  }
  if (url.pathname === "/api/v1/zones") {
    return { status: 200, body: zones };
  }
  if (url.pathname === "/api/v1/analytics/overview") {
    return { status: 200, body: overviewEnvelope() };
  }
  if (url.pathname === "/api/v1/analytics/demand") {
    return { status: 200, body: demandEnvelope };
  }
  if (url.pathname === "/api/v1/analytics/performance") {
    return { status: 200, body: performanceEnvelope };
  }
  if (url.pathname === "/api/v1/analytics/od-flows") {
    const page = Number(url.searchParams.get("page") ?? "1");
    return { status: 200, body: odEnvelope(page) };
  }
  if (url.pathname === "/api/v1/analytics/forecast") {
    const zone = Number(url.searchParams.get("zone_id") ?? "1");
    const date = url.searchParams.get("from") ?? "2025-11-01";
    return { status: 200, body: forecastEnvelope(zone, date) };
  }
  return {
    status: 404,
    body: { error: { code: "NOT_FOUND", message: "Not found", details: {} } },
  };
}

function stubFetch(handler: Handler = defaultHandler) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = new URL(String(input));
    const { status, body } = handler(url);
    return Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
    );
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderApp(path = "/overview") {
  window.history.pushState({}, "", path);
  return render(<App client={createQueryClient()} />);
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.pushState({}, "", "/");
});

describe("dashboard — parcours et états", () => {
  it("affiche Overview avec métadonnées, avertissement, D-12 et médiane indisponible", async () => {
    stubFetch();
    renderApp("/overview");

    expect(await screen.findByText("Courses observées", {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getByText("Demande observée")).toBeInTheDocument();
    expect(screen.getAllByText(/run_test_001/).length).toBeGreaterThan(0);
    expect(screen.getByText("Cache Redis · hit")).toBeInTheDocument();
    expect(screen.getByText("Pourcentage masqué")).toBeInTheDocument();
    expect(screen.getByText(/référence < 20 pickups/i)).toBeInTheDocument();
    expect(screen.getAllByText("Indisponible").length).toBeGreaterThan(0);
    expect(screen.getByText("Trajets flaggés")).toBeInTheDocument();
  });

  it("navigue entre les 5 vues et transmet les filtres à l'API", async () => {
    const fetchMock = stubFetch();
    const user = userEvent.setup();
    renderApp("/overview");

    await screen.findByText("Courses observées", {}, { timeout: 5000 });

    await user.click(screen.getByRole("link", { name: "Demand Intelligence" }));
    expect(await screen.findByText("Série temporelle des pickups observés", {}, { timeout: 5000 })).toBeInTheDocument();

    await user.selectOptions(
      screen.getByLabelText("Filtrer par borough"),
      "Manhattan",
    );
    await user.selectOptions(screen.getByLabelText("Granularité"), "hour");

    await waitFor(() => {
      const demandCall = fetchMock.mock.calls
        .map(([input]) => new URL(String(input)))
        .filter((url) => url.pathname === "/api/v1/analytics/demand")
        .at(-1);
      expect(demandCall?.searchParams.get("borough")).toBe("Manhattan");
      expect(demandCall?.searchParams.get("granularity")).toBe("hour");
      expect(demandCall?.searchParams.get("from")).toBe("2025-01-01");
      expect(demandCall?.searchParams.get("to")).toBe("2025-01-07");
    });

    await user.click(screen.getByRole("link", { name: "Operational Performance" }));
    expect(await screen.findByText("Trajets flaggés", {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getAllByText("Durée moyenne").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("link", { name: "OD Flows" }));
    expect(
      await screen.findByText("Tableau des flux origine → destination", {}, { timeout: 5000 }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: "Forecast" }));
    expect(
      await screen.findByText("Prévision horaire sur 24 h", {}, { timeout: 5000 }),
    ).toBeInTheDocument();
  });

  it("affiche la vue Forecast avec mention 2025, provenance, série 24 h et comparaison observée", async () => {
    const fetchMock = stubFetch((url) => {
      if (url.pathname === "/api/v1/analytics/forecast") {
        const zone = Number(url.searchParams.get("zone_id") ?? "1");
        return { status: 200, body: forecastEnvelope(zone) };
      }
      if (url.pathname === "/api/v1/analytics/demand") {
        const zone = Number(url.searchParams.get("zone_id") ?? "1");
        return {
          status: 200,
          body: envelope([
            {
              hour_start: "2025-11-01T00:00:00",
              pickup_location_id: zone,
              pickup_count: 60,
            },
            {
              hour_start: "2025-11-01T01:00:00",
              pickup_location_id: zone,
              pickup_count: 45,
            },
          ]),
        };
      }
      return defaultHandler(url);
    });
    const user = userEvent.setup();
    renderApp("/forecast");

    expect(
      await screen.findByText(
        "Les prévisions reposent sur les données historiques disponibles de 2025. Elles ne représentent pas une estimation de la demande actuelle de 2026.",
        {},
        { timeout: 5000 },
      ),
    ).toBeInTheDocument();
    expect(await screen.findByText("Prévision horaire sur 24 h", {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getAllByText("seasonal_blend_v1").length).toBeGreaterThan(0);
    expect(screen.getAllByText("seasonal_profile_blend").length).toBeGreaterThan(0);
    expect(screen.getByText("Origine de prévision")).toBeInTheDocument();
    expect(screen.getByText("2025-10-31 23:00")).toBeInTheDocument();
    expect(screen.getByText("Pickups prédits (24 h)")).toBeInTheDocument();
    expect(screen.getByText("MAE rétrospective")).toBeInTheDocument();
    expect(screen.getByText("8,00")).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(within(table).getAllByText("Aucune observation").length).toBe(22);
    expect(within(table).getByText("60")).toBeInTheDocument();
    expect(within(table).getByText("45")).toBeInTheDocument();

    const forecastCalls = () =>
      fetchMock.mock.calls
        .map(([input]) => new URL(String(input)))
        .filter((url) => url.pathname === "/api/v1/analytics/forecast");
    expect(forecastCalls()[0].searchParams.get("from")).toBe("2025-11-01");
    expect(forecastCalls()[0].searchParams.get("to")).toBe("2025-11-01");
    expect(forecastCalls()[0].searchParams.get("zone_id")).toBe("1");
    const demandCall = fetchMock.mock.calls
      .map(([input]) => new URL(String(input)))
      .filter((url) => url.pathname === "/api/v1/analytics/demand")
      .at(-1);
    expect(demandCall?.searchParams.get("granularity")).toBe("hour");
    expect(demandCall?.searchParams.get("from")).toBe("2025-11-01");

    await user.selectOptions(
      screen.getByLabelText("Sélectionner la zone de prévision"),
      "2",
    );
    await waitFor(() => {
      expect(forecastCalls().at(-1)?.searchParams.get("zone_id")).toBe("2");
    });
  });

  it("affiche un état vide explicite quand aucune prévision n'est publiée pour la journée", async () => {
    stubFetch((url) => {
      if (url.pathname === "/api/v1/analytics/forecast") {
        return {
          status: 200,
          body: envelope([], {
            data_period: { from: "2025-12-01", to: "2025-12-01" },
          }),
        };
      }
      return defaultHandler(url);
    });
    const user = userEvent.setup();
    renderApp("/forecast");

    expect(
      await screen.findByText("Aucune prévision publiée pour cette journée", {}, { timeout: 5000 }),
    ).toBeInTheDocument();
    const dateInput = screen.getByLabelText("Journée cible de la prévision");
    await user.clear(dateInput);
    await user.type(dateInput, "2025-12-01");
    expect(
      await screen.findByText(/ne contient aucune prévision/i, {}, { timeout: 5000 }),
    ).toBeInTheDocument();
  });

  it("affiche l'erreur forecast et permet de réessayer", async () => {
    let failuresLeft = 1;
    stubFetch((url) => {
      if (url.pathname === "/api/v1/analytics/forecast" && failuresLeft > 0) {
        failuresLeft -= 1;
        return {
          status: 404,
          body: {
            error: {
              code: "FORECAST_NOT_FOUND",
              message: "Aucune prévision publiée",
              details: {},
            },
          },
        };
      }
      return defaultHandler(url);
    });
    const user = userEvent.setup();
    renderApp("/forecast");

    expect(
      await screen.findByText(/Aucune prévision publiée n'est disponible/i, {}, { timeout: 5000 }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(
      await screen.findByText("Prévision horaire sur 24 h", {}, { timeout: 5000 }),
    ).toBeInTheDocument();
  });

  it("pagine les OD flows sans charger toutes les lignes", async () => {
    const fetchMock = stubFetch();
    const user = userEvent.setup();
    renderApp("/od-flows");

    expect(await screen.findByText("1 — Midtown", {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getAllByText("1 / 2").length).toBeGreaterThan(0);

    const odCalls = () =>
      fetchMock.mock.calls
        .map(([input]) => new URL(String(input)))
        .filter((url) => url.pathname === "/api/v1/analytics/od-flows");

    expect(odCalls()[0].searchParams.get("limit")).toBe("100");
    expect(odCalls()[0].searchParams.get("page")).toBe("1");

    await user.click(screen.getByRole("button", { name: "Suivant" }));

    await waitFor(() => {
      expect(odCalls().at(-1)?.searchParams.get("page")).toBe("2");
    });
    expect((await screen.findAllByText("2 / 2", {}, { timeout: 5000 })).length).toBeGreaterThan(0);
    const table = screen.getByRole("table");
    expect(within(table).getByText("25")).toBeInTheDocument();
  });

  it("affiche une erreur compréhensible et permet de réessayer", async () => {
    let failuresLeft = 2;
    stubFetch((url) => {
      if (url.pathname === "/api/v1/analytics/overview" && failuresLeft > 0) {
        failuresLeft -= 1;
        return {
          status: 503,
          body: {
            error: {
              code: "MONGODB_UNAVAILABLE",
              message: "MongoDB indisponible",
              details: {},
            },
          },
        };
      }
      return defaultHandler(url);
    });
    const user = userEvent.setup();
    renderApp("/overview");

    expect(
      await screen.findByText(/MongoDB est indisponible/i, {}, { timeout: 4000 }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(await screen.findByText("Courses observées", {}, { timeout: 5000 })).toBeInTheDocument();
  });

  it("affiche un état vide explicite sans inventer de zéro", async () => {
    stubFetch((url) => {
      if (url.pathname === "/api/v1/analytics/demand") {
        return { status: 200, body: envelope([]) };
      }
      return defaultHandler(url);
    });
    renderApp("/demand");

    expect(
      await screen.findByText("Aucun pickup observé", {}, { timeout: 4000 }),
    ).toBeInTheDocument();
    expect(screen.getByText(/ne retournent aucune donnée/i)).toBeInTheDocument();
  });

  it("signale une période globale invalide avant tout appel", async () => {
    const fetchMock = stubFetch();
    const user = userEvent.setup();
    renderApp("/overview");
    await screen.findByText("Courses observées", {}, { timeout: 5000 });

    const dateInputs = screen.getAllByDisplayValue("2025-01-01");
    const fromInput = dateInputs[0];
    await user.clear(fromInput);
    await user.type(fromInput, "2025-01-20");
    await user.click(screen.getByRole("button", { name: "Appliquer" }));

    expect(
      await screen.findByText(/date de début doit précéder/i, {}, { timeout: 5000 }),
    ).toBeInTheDocument();
    const overviewCalls = fetchMock.mock.calls
      .map(([input]) => new URL(String(input)))
      .filter((url) => url.pathname === "/api/v1/analytics/overview");
    expect(overviewCalls.every((url) => url.searchParams.get("from") === "2025-01-01")).toBe(true);
  });
});
