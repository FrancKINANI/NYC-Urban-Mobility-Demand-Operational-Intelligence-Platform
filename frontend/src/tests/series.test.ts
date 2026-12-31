import { describe, expect, it } from "vitest";

import type { DemandRow, PerformanceRow, ZoneInfo } from "../types/api";
import {
  aggregatePerformance,
  buildDemandByBorough,
  buildDemandByZone,
  buildDemandHeatmap,
  buildDemandSeries,
  buildPerformanceByZone,
  buildPerformanceSeries,
  buildZoneLookup,
  countActiveZones,
  metricDelta,
} from "../utils/series";

const zones: ZoneInfo[] = [
  { location_id: 1, borough: "Manhattan", zone: "Midtown", service_zone: "Yellow Zone" },
  { location_id: 2, borough: "Queens", zone: "Astoria", service_zone: "Boro Zone" },
];

const zoneLookup = buildZoneLookup(zones);

describe("agrégations demande", () => {
  const rows: DemandRow[] = [
    { hour_start: "2025-01-01T08:00:00-05:00", pickup_location_id: 1, pickup_count: 10 },
    { hour_start: "2025-01-01T08:00:00-05:00", pickup_location_id: 2, pickup_count: 5 },
    { hour_start: "2025-01-01T09:00:00-05:00", pickup_location_id: 1, pickup_count: 7 },
  ];

  it("somme la série par bucket trié", () => {
    expect(buildDemandSeries(rows, "hour")).toEqual([
      { bucket: "2025-01-01T08:00:00-05:00", value: 15 },
      { bucket: "2025-01-01T09:00:00-05:00", value: 7 },
    ]);
  });

  it("agrège par zone et par borough avec le référentiel", () => {
    expect(buildDemandByZone(rows, zoneLookup)).toEqual([
      { zoneId: 1, zoneName: "Midtown", value: 17 },
      { zoneId: 2, zoneName: "Astoria", value: 5 },
    ]);
    expect(buildDemandByBorough(rows, zoneLookup)).toEqual([
      { borough: "Manhattan", value: 17 },
      { borough: "Queens", value: 5 },
    ]);
    expect(countActiveZones(rows)).toBe(2);
  });

  it("construit la heatmap date × heure sans inventer les heures manquantes", () => {
    const heatmap = buildDemandHeatmap(rows, "hour");
    expect(heatmap).toHaveLength(1);
    expect(heatmap[0].date).toBe("2025-01-01");
    expect(heatmap[0].values[8]).toBe(15);
    expect(heatmap[0].values[9]).toBe(7);
    expect(heatmap[0].values[0]).toBeNull();
    expect(buildDemandHeatmap(rows, "day")).toEqual([]);
  });
});

describe("agrégations performance — dénominateurs", () => {
  const rows: PerformanceRow[] = [
    {
      hour_start: "2025-01-01T08:00:00-05:00",
      pickup_location_id: 1,
      trip_count: 10,
      sum_duration_min: 100,
      mean_duration_min: 10,
      median_duration_min: null,
      sum_distance_mi: 50,
      mean_distance_mi: 5,
      speed_valid_count: 8,
      sum_speed_mph: 120,
      mean_speed_mph: 15,
      flagged_count: 1,
    },
    {
      hour_start: "2025-01-01T08:00:00-05:00",
      pickup_location_id: 2,
      trip_count: 30,
      sum_duration_min: 600,
      mean_duration_min: 20,
      median_duration_min: null,
      sum_distance_mi: 180,
      mean_distance_mi: 6,
      speed_valid_count: 6,
      sum_speed_mph: 108,
      mean_speed_mph: 18,
      flagged_count: 2,
    },
  ];

  it("recalcule les moyennes depuis les sommes, jamais comme moyenne de moyennes", () => {
    const aggregate = aggregatePerformance(rows);
    expect(aggregate.tripCount).toBe(40);
    expect(aggregate.speedValidCount).toBe(14);
    expect(aggregate.flaggedCount).toBe(3);
    expect(aggregate.meanDurationMin).toBeCloseTo(700 / 40, 5);
    expect(aggregate.meanDistanceMi).toBeCloseTo(230 / 40, 5);
    expect(aggregate.meanSpeedMph).toBeCloseTo(228 / 14, 5);
    // Une moyenne de moyennes donnerait 15 mph pour la durée, valeur différente.
    expect(aggregate.meanDurationMin).not.toBe(15);
  });

  it("retourne null quand le dénominateur est nul", () => {
    const aggregate = aggregatePerformance([
      { ...rows[0], trip_count: 0, speed_valid_count: 0 },
    ]);
    expect(aggregate.meanDurationMin).toBeNull();
    expect(aggregate.meanDistanceMi).toBeNull();
    expect(aggregate.meanSpeedMph).toBeNull();
  });

  it("regroupe par bucket et par zone avec les bons dénominateurs", () => {
    const series = buildPerformanceSeries(rows, "hour");
    expect(series).toHaveLength(1);
    expect(series[0].meanDurationMin).toBeCloseTo(17.5, 5);
    expect(series[0].meanSpeedMph).toBeCloseTo(228 / 14, 5);

    const byZone = buildPerformanceByZone(rows, zoneLookup);
    expect(byZone[0].zoneId).toBe(2);
    expect(byZone[0].tripCount).toBe(30);
    expect(byZone[0].meanDurationMin).toBe(20);
    expect(byZone[1].meanSpeedMph).toBe(15);
  });

  it("calcule un écart descriptif sans division par zéro", () => {
    expect(metricDelta(120, 100)).toBe(20);
    expect(metricDelta(100, 0)).toBeNull();
    expect(metricDelta(null, 10)).toBeNull();
  });
});
