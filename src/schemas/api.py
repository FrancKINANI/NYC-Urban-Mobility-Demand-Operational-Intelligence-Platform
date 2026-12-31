"""Contrats Pydantic de réponse (enveloppe commune, lignes analytiques, erreurs)."""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from src.ingestion.contracts import TIMEZONE

T = TypeVar("T")

OBSERVED_DEMAND_WARNING = (
    "Les volumes représentent les courses enregistrées (demande observée), "
    "pas la demande non satisfaite."
)

FORECAST_HISTORICAL_WARNING = (
    "Les prévisions reposent sur les données historiques disponibles de 2025. "
    "Elles ne représentent pas une estimation de la demande actuelle de 2026."
)


class DataPeriod(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_: str = Field(alias="from", serialization_alias="from")
    to: str


class Pagination(BaseModel):
    page: int
    limit: int
    total_items: int
    total_pages: int
    has_next: bool
    has_previous: bool


class Meta(BaseModel):
    dataset_version: str | None = None
    run_id: str | None = None
    generated_at: str
    cached: bool = False
    timezone: str = TIMEZONE
    data_period: DataPeriod | None = None
    warnings: list[str] = Field(default_factory=list)
    pagination: Pagination | None = None


class Envelope(BaseModel, Generic[T]):
    meta: Meta
    filters: dict[str, Any] = Field(default_factory=dict)
    data: list[T]


class RunInfo(BaseModel):
    run_id: str
    dataset_version: str
    started_at: str | None = None
    completed_at: str | None = None
    status: str
    code_version: str | None = None
    config_hash: str | None = None
    input_files: int | None = None
    raw_rows: int | None = None
    valid_rows: int | None = None
    flagged_rows: int | None = None
    rejected_rows: int | None = None
    notes: str | None = None


class ZoneInfo(BaseModel):
    location_id: int
    borough: str
    zone: str
    service_zone: str


class DemandHourlyRow(BaseModel):
    hour_start: str
    pickup_location_id: int
    pickup_count: int


class DemandDailyRow(BaseModel):
    day_start: str
    pickup_location_id: int
    pickup_count: int


class PerformanceAggregateFields(BaseModel):
    pickup_location_id: int
    trip_count: int
    sum_duration_min: float
    mean_duration_min: float | None
    median_duration_min: None = None
    sum_distance_mi: float
    mean_distance_mi: float | None
    speed_valid_count: int
    sum_speed_mph: float
    mean_speed_mph: float | None
    flagged_count: int


class PerformanceHourlyRow(PerformanceAggregateFields):
    hour_start: str


class PerformanceDailyRow(PerformanceAggregateFields):
    day_start: str


class PeriodComparison(BaseModel):
    reference_period: DataPeriod
    current_pickups: int
    previous_pickups: int
    variation_pct: float | None
    variation_pct_masked: bool
    mask_reason: str | None = None


class OverviewData(BaseModel):
    pickups_total: int
    trips_total: int
    mean_duration_min: float | None
    median_duration_min: None = None
    mean_distance_mi: float | None
    mean_speed_mph: float | None
    speed_valid_count: int
    flagged_count: int
    comparison: PeriodComparison


class OdFlowRow(BaseModel):
    period_start: str
    pickup_location_id: int
    dropoff_location_id: int
    trip_count: int


class ForecastRow(BaseModel):
    target_hour: str
    pickup_location_id: int
    predicted_pickups: float = Field(ge=0)
    horizon_hour: int = Field(ge=1)
    forecast_origin: str
    forecast_timestamp: str
    model_version: str
    model_type: str
    dataset_version: str
    run_id: str
    generated_at: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    status: str
    mongodb: str
    redis: str
