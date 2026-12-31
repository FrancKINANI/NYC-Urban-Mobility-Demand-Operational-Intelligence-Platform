import type {
  DemandRow,
  Granularity,
  PerformanceRow,
  ZoneInfo,
} from "../types/api";

export interface BucketValue {
  bucket: string;
  value: number;
}

export interface ZoneValue {
  zoneId: number;
  zoneName: string;
  value: number;
}

export interface BoroughValue {
  borough: string;
  value: number;
}

export interface PerformanceAggregate {
  tripCount: number;
  speedValidCount: number;
  flaggedCount: number;
  meanDurationMin: number | null;
  meanDistanceMi: number | null;
  meanSpeedMph: number | null;
}

export interface PerformanceBucketPoint {
  bucket: string;
  tripCount: number;
  speedValidCount: number;
  meanDurationMin: number | null;
  meanDistanceMi: number | null;
  meanSpeedMph: number | null;
}

export interface PerformanceZonePoint {
  zoneId: number;
  zoneName: string;
  tripCount: number;
  meanDurationMin: number | null;
  meanDistanceMi: number | null;
  meanSpeedMph: number | null;
}

export interface HeatmapRow {
  date: string;
  values: Array<number | null>;
}

function mean(total: number, count: number): number | null {
  if (count <= 0) {
    return null;
  }
  return Number((total / count).toFixed(6));
}

export function demandBucketField(granularity: Granularity): "hour_start" | "day_start" {
  return granularity === "hour" ? "hour_start" : "day_start";
}

export function performanceBucketField(
  granularity: Granularity,
): "hour_start" | "day_start" {
  return granularity === "hour" ? "hour_start" : "day_start";
}

export function demandBucketKey(
  row: DemandRow,
  granularity: Granularity,
): string {
  return granularity === "hour" && "hour_start" in row
    ? row.hour_start
    : "day_start" in row
      ? row.day_start
      : row.hour_start;
}

export function performanceBucketKey(
  row: PerformanceRow,
  granularity: Granularity,
): string {
  return granularity === "hour" && "hour_start" in row
    ? row.hour_start
    : "day_start" in row
      ? row.day_start
      : row.hour_start;
}

export function buildZoneLookup(zones: ZoneInfo[]): Map<number, ZoneInfo> {
  return new Map(zones.map((zone) => [zone.location_id, zone]));
}

export function zoneLabel(zoneId: number, lookup: Map<number, ZoneInfo>): string {
  const zone = lookup.get(zoneId);
  return zone ? `${zoneId} — ${zone.zone}` : `Zone ${zoneId}`;
}

export function buildDemandSeries(
  rows: DemandRow[],
  granularity: Granularity,
): BucketValue[] {
  const totals = new Map<string, number>();
  for (const row of rows) {
    const key = demandBucketKey(row, granularity);
    totals.set(key, (totals.get(key) ?? 0) + row.pickup_count);
  }
  return [...totals.entries()]
    .map(([bucket, value]) => ({ bucket, value }))
    .sort((a, b) => a.bucket.localeCompare(b.bucket));
}

export function buildDemandByZone(
  rows: DemandRow[],
  zones: Map<number, ZoneInfo>,
): ZoneValue[] {
  const totals = new Map<number, number>();
  for (const row of rows) {
    totals.set(
      row.pickup_location_id,
      (totals.get(row.pickup_location_id) ?? 0) + row.pickup_count,
    );
  }
  return [...totals.entries()]
    .map(([zoneId, value]) => ({
      zoneId,
      zoneName: zones.get(zoneId)?.zone ?? `Zone ${zoneId}`,
      value,
    }))
    .sort((a, b) => b.value - a.value || a.zoneId - b.zoneId);
}

export function buildDemandByBorough(
  rows: DemandRow[],
  zones: Map<number, ZoneInfo>,
): BoroughValue[] {
  const totals = new Map<string, number>();
  for (const row of rows) {
    const borough = zones.get(row.pickup_location_id)?.borough ?? "Inconnu";
    totals.set(borough, (totals.get(borough) ?? 0) + row.pickup_count);
  }
  return [...totals.entries()]
    .map(([borough, value]) => ({ borough, value }))
    .sort((a, b) => b.value - a.value || a.borough.localeCompare(b.borough));
}

export function countActiveZones(rows: DemandRow[]): number {
  return new Set(rows.map((row) => row.pickup_location_id)).size;
}

export function buildDemandHeatmap(
  rows: DemandRow[],
  granularity: Granularity,
): HeatmapRow[] {
  if (granularity !== "hour") {
    return [];
  }
  const matrix = new Map<string, Array<number | null>>();
  for (const row of rows) {
    if (!("hour_start" in row)) {
      continue;
    }
    const date = row.hour_start.slice(0, 10);
    const hour = Number(row.hour_start.slice(11, 13));
    if (!Number.isInteger(hour) || hour < 0 || hour > 23) {
      continue;
    }
    let values = matrix.get(date);
    if (!values) {
      values = Array<number | null>(24).fill(null);
      matrix.set(date, values);
    }
    values[hour] = (values[hour] ?? 0) + row.pickup_count;
  }
  return [...matrix.entries()]
    .map(([date, values]) => ({ date, values }))
    .sort((a, b) => a.date.localeCompare(b.date));
}

export function aggregatePerformance(rows: PerformanceRow[]): PerformanceAggregate {
  let tripCount = 0;
  let speedValidCount = 0;
  let flaggedCount = 0;
  let sumDuration = 0;
  let sumDistance = 0;
  let sumSpeed = 0;
  for (const row of rows) {
    tripCount += row.trip_count;
    speedValidCount += row.speed_valid_count;
    flaggedCount += row.flagged_count;
    sumDuration += row.sum_duration_min;
    sumDistance += row.sum_distance_mi;
    sumSpeed += row.sum_speed_mph;
  }
  return {
    tripCount,
    speedValidCount,
    flaggedCount,
    meanDurationMin: mean(sumDuration, tripCount),
    meanDistanceMi: mean(sumDistance, tripCount),
    meanSpeedMph: mean(sumSpeed, speedValidCount),
  };
}

export function buildPerformanceSeries(
  rows: PerformanceRow[],
  granularity: Granularity,
): PerformanceBucketPoint[] {
  const buckets = new Map<
    string,
    {
      tripCount: number;
      speedValidCount: number;
      sumDuration: number;
      sumDistance: number;
      sumSpeed: number;
    }
  >();
  for (const row of rows) {
    const key = performanceBucketKey(row, granularity);
    const current = buckets.get(key) ?? {
      tripCount: 0,
      speedValidCount: 0,
      sumDuration: 0,
      sumDistance: 0,
      sumSpeed: 0,
    };
    current.tripCount += row.trip_count;
    current.speedValidCount += row.speed_valid_count;
    current.sumDuration += row.sum_duration_min;
    current.sumDistance += row.sum_distance_mi;
    current.sumSpeed += row.sum_speed_mph;
    buckets.set(key, current);
  }
  return [...buckets.entries()]
    .map(([bucket, value]) => ({
      bucket,
      tripCount: value.tripCount,
      speedValidCount: value.speedValidCount,
      meanDurationMin: mean(value.sumDuration, value.tripCount),
      meanDistanceMi: mean(value.sumDistance, value.tripCount),
      meanSpeedMph: mean(value.sumSpeed, value.speedValidCount),
    }))
    .sort((a, b) => a.bucket.localeCompare(b.bucket));
}

export function buildPerformanceByZone(
  rows: PerformanceRow[],
  zones: Map<number, ZoneInfo>,
): PerformanceZonePoint[] {
  const grouped = new Map<number, PerformanceRow[]>();
  for (const row of rows) {
    const current = grouped.get(row.pickup_location_id) ?? [];
    current.push(row);
    grouped.set(row.pickup_location_id, current);
  }
  return [...grouped.entries()]
    .map(([zoneId, zoneRows]) => {
      const aggregate = aggregatePerformance(zoneRows);
      return {
        zoneId,
        zoneName: zones.get(zoneId)?.zone ?? `Zone ${zoneId}`,
        tripCount: aggregate.tripCount,
        meanDurationMin: aggregate.meanDurationMin,
        meanDistanceMi: aggregate.meanDistanceMi,
        meanSpeedMph: aggregate.meanSpeedMph,
      };
    })
    .sort((a, b) => b.tripCount - a.tripCount || a.zoneId - b.zoneId);
}

export function metricDelta(
  current: number | null,
  previous: number | null,
): number | null {
  if (current === null || previous === null || previous === 0) {
    return null;
  }
  return Number((((current - previous) / previous) * 100).toFixed(2));
}
