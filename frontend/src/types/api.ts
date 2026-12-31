export interface DataPeriod {
  from: string;
  to: string;
}

export interface Pagination {
  page: number;
  limit: number;
  total_items: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface Meta {
  dataset_version: string | null;
  run_id: string | null;
  generated_at: string;
  cached: boolean;
  timezone: string;
  data_period: DataPeriod | null;
  warnings: string[];
  pagination: Pagination | null;
}

export interface Envelope<T> {
  meta: Meta;
  filters: Record<string, string | number>;
  data: T[];
}

export interface RunInfo {
  run_id: string;
  dataset_version: string;
  started_at: string | null;
  completed_at: string | null;
  status: string;
  code_version: string | null;
  config_hash: string | null;
  input_files: number | null;
  raw_rows: number | null;
  valid_rows: number | null;
  flagged_rows: number | null;
  rejected_rows: number | null;
  notes: string | null;
}

export interface ZoneInfo {
  location_id: number;
  borough: string;
  zone: string;
  service_zone: string;
}

export interface DemandHourlyRow {
  hour_start: string;
  pickup_location_id: number;
  pickup_count: number;
}

export interface DemandDailyRow {
  day_start: string;
  pickup_location_id: number;
  pickup_count: number;
}

export type DemandRow = DemandHourlyRow | DemandDailyRow;

export interface PerformanceAggregateFields {
  pickup_location_id: number;
  trip_count: number;
  sum_duration_min: number;
  mean_duration_min: number | null;
  median_duration_min: null;
  sum_distance_mi: number;
  mean_distance_mi: number | null;
  speed_valid_count: number;
  sum_speed_mph: number;
  mean_speed_mph: number | null;
  flagged_count: number;
}

export interface PerformanceHourlyRow extends PerformanceAggregateFields {
  hour_start: string;
}

export interface PerformanceDailyRow extends PerformanceAggregateFields {
  day_start: string;
}

export type PerformanceRow = PerformanceHourlyRow | PerformanceDailyRow;

export interface PeriodComparison {
  reference_period: DataPeriod;
  current_pickups: number;
  previous_pickups: number;
  variation_pct: number | null;
  variation_pct_masked: boolean;
  mask_reason: string | null;
}

export interface OverviewData {
  pickups_total: number;
  trips_total: number;
  mean_duration_min: number | null;
  median_duration_min: null;
  mean_distance_mi: number | null;
  mean_speed_mph: number | null;
  speed_valid_count: number;
  flagged_count: number;
  comparison: PeriodComparison;
}

export interface OdFlowRow {
  period_start: string;
  pickup_location_id: number;
  dropoff_location_id: number;
  trip_count: number;
}

export interface ForecastRow {
  target_hour: string;
  pickup_location_id: number;
  predicted_pickups: number;
  horizon_hour: number;
  forecast_origin: string;
  forecast_timestamp: string;
  model_version: string;
  model_type: string;
  dataset_version: string;
  run_id: string;
  generated_at: string;
}

export interface ErrorDetail {
  code: string;
  message: string;
  details: Record<string, unknown>;
}

export interface ErrorResponse {
  error: ErrorDetail;
}

export interface HealthResponse {
  status: string;
  mongodb: string;
  redis: "ok" | "unavailable";
}

export type Granularity = "hour" | "day";

export interface PeriodParams {
  from: string;
  to: string;
}

export interface OverviewParams extends PeriodParams {
  borough?: string;
}

export interface DemandParams extends PeriodParams {
  zone_id?: number;
  borough?: string;
  granularity: Granularity;
}

export interface PerformanceParams extends PeriodParams {
  zone_id?: number;
  borough?: string;
  granularity: Granularity;
}

export interface OdFlowParams extends PeriodParams {
  origin_zone_id?: number;
  dest_zone_id?: number;
  limit: number;
  page: number;
}

export interface ForecastParams extends PeriodParams {
  zone_id?: number;
  model_version?: string;
}

export type OverviewEnvelope = Envelope<OverviewData>;
export type DemandEnvelope = Envelope<DemandRow>;
export type PerformanceEnvelope = Envelope<PerformanceRow>;
export type OdFlowEnvelope = Envelope<OdFlowRow>;
export type ForecastEnvelope = Envelope<ForecastRow>;
export type RunsEnvelope = Envelope<RunInfo>;
export type ZonesEnvelope = Envelope<ZoneInfo>;
