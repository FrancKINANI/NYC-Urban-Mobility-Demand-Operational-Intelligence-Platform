import { describe, expect, it } from "vitest";

import type { DemandHourlyRow, ForecastRow } from "../types/api";
import {
  FORECAST_HISTORICAL_WARNING,
  buildForecastSeries,
  forecastMetadata,
  forecastSummary,
} from "../utils/forecast";

function forecastRow(hour: number, zone = 1, predicted = 100 + hour): ForecastRow {
  return {
    target_hour: `2025-11-01T${String(hour).padStart(2, "0")}:00:00`,
    pickup_location_id: zone,
    predicted_pickups: predicted,
    horizon_hour: hour + 1,
    forecast_origin: "2025-10-31T23:00:00",
    forecast_timestamp: "2026-12-31T13:01:35Z",
    model_version: "seasonal_blend_v1",
    model_type: "seasonal_profile_blend",
    dataset_version: "yellow_2025_v001",
    run_id: "run_active",
    generated_at: "2026-12-31T13:01:35Z",
  };
}

function observedRow(hour: number, count: number, zone = 1): DemandHourlyRow {
  return {
    hour_start: `2025-11-01T${String(hour).padStart(2, "0")}:00:00`,
    pickup_location_id: zone,
    pickup_count: count,
  };
}

describe("forecast utils", () => {
  it("expose la mention obligatoire 2025/2026", () => {
    expect(FORECAST_HISTORICAL_WARNING).toBe(
      "Les prévisions reposent sur les données historiques disponibles de 2025. " +
        "Elles ne représentent pas une estimation de la demande actuelle de 2026.",
    );
  });

  it("joint la prévision et la demande observée sans assimiler une heure absente à zéro", () => {
    const rows = [forecastRow(2, 1, 102), forecastRow(0, 1, 100), forecastRow(1, 1, 101)];
    const observed = [observedRow(0, 90), observedRow(2, 130)];
    const points = buildForecastSeries(rows, observed);

    expect(points.map((point) => point.hourLabel)).toEqual(["00h", "01h", "02h"]);
    expect(points[0]).toMatchObject({ predicted: 100, observed: 90, error: 10 });
    expect(points[1]).toMatchObject({ predicted: 101, observed: null, error: null });
    expect(points[2]).toMatchObject({ predicted: 102, observed: 130, error: -28 });
  });

  it("calcule les indicateurs sur les seules heures observées", () => {
    const rows = [forecastRow(0, 1, 100), forecastRow(1, 1, 110), forecastRow(2, 1, 120)];
    const observed = [observedRow(0, 90), observedRow(2, 140)];
    const summary = forecastSummary(buildForecastSeries(rows, observed));

    expect(summary.predictedTotal).toBe(330);
    expect(summary.peakPredicted).toBe(120);
    expect(summary.observedHours).toBe(2);
    expect(summary.missingObservedHours).toBe(1);
    expect(summary.mae).toBe(15);
  });

  it("retourne une MAE indisponible sans observation", () => {
    const summary = forecastSummary(buildForecastSeries([forecastRow(0)], []));
    expect(summary.mae).toBeNull();
    expect(summary.observedHours).toBe(0);
    expect(summary.missingObservedHours).toBe(1);
  });

  it("extrait les métadonnées de provenance de la première ligne", () => {
    expect(forecastMetadata([])).toBeNull();
    expect(forecastMetadata([forecastRow(0), forecastRow(23)])).toEqual({
      modelVersion: "seasonal_blend_v1",
      modelType: "seasonal_profile_blend",
      forecastOrigin: "2025-10-31T23:00:00",
      forecastTimestamp: "2026-12-31T13:01:35Z",
      generatedAt: "2026-12-31T13:01:35Z",
      horizonHours: 24,
    });
  });
});
