import type { DemandHourlyRow, ForecastRow } from "../types/api";

export const FORECAST_HISTORICAL_WARNING =
  "Les prévisions reposent sur les données historiques disponibles de 2025. " +
  "Elles ne représentent pas une estimation de la demande actuelle de 2026.";

export interface ForecastSeriesPoint {
  targetHour: string;
  hourLabel: string;
  horizonHour: number;
  predicted: number;
  observed: number | null;
  error: number | null;
}

export interface ForecastSummary {
  predictedTotal: number;
  peakPredicted: number;
  observedHours: number;
  missingObservedHours: number;
  mae: number | null;
}

export interface ForecastMetadata {
  modelVersion: string;
  modelType: string;
  forecastOrigin: string;
  forecastTimestamp: string;
  generatedAt: string;
  horizonHours: number;
}

function hourLabel(targetHour: string): string {
  const match = /T(\d{2}):/.exec(targetHour);
  return match ? `${match[1]}h` : targetHour;
}

/**
 * Joint la série de prévision (24 h) et la demande observée de la même journée.
 * Une heure sans observation reste `null` : elle n'est jamais assimilée à zéro.
 */
export function buildForecastSeries(
  rows: ForecastRow[],
  observedRows: DemandHourlyRow[],
): ForecastSeriesPoint[] {
  const observedByHour = new Map<string, number>();
  for (const row of observedRows) {
    observedByHour.set(row.hour_start, row.pickup_count);
  }
  return [...rows]
    .sort(
      (left, right) =>
        left.target_hour.localeCompare(right.target_hour) ||
        left.horizon_hour - right.horizon_hour,
    )
    .map((row) => {
      const observed = observedByHour.get(row.target_hour);
      const hasObserved = observed !== undefined;
      return {
        targetHour: row.target_hour,
        hourLabel: hourLabel(row.target_hour),
        horizonHour: row.horizon_hour,
        predicted: row.predicted_pickups,
        observed: hasObserved ? observed : null,
        error: hasObserved ? row.predicted_pickups - observed : null,
      };
    });
}

export function forecastSummary(points: ForecastSeriesPoint[]): ForecastSummary {
  const predictedTotal = points.reduce((total, point) => total + point.predicted, 0);
  const peakPredicted = points.reduce(
    (peak, point) => Math.max(peak, point.predicted),
    0,
  );
  const observedPoints = points.filter((point) => point.observed !== null);
  const mae =
    observedPoints.length > 0
      ? observedPoints.reduce(
          (total, point) => total + Math.abs(point.error ?? 0),
          0,
        ) / observedPoints.length
      : null;
  return {
    predictedTotal,
    peakPredicted,
    observedHours: observedPoints.length,
    missingObservedHours: points.length - observedPoints.length,
    mae,
  };
}

export function forecastMetadata(rows: ForecastRow[]): ForecastMetadata | null {
  if (rows.length === 0) {
    return null;
  }
  const first = rows[0];
  return {
    modelVersion: first.model_version,
    modelType: first.model_type,
    forecastOrigin: first.forecast_origin,
    forecastTimestamp: first.forecast_timestamp,
    generatedAt: first.generated_at,
    horizonHours: Math.max(...rows.map((row) => row.horizon_hour)),
  };
}
