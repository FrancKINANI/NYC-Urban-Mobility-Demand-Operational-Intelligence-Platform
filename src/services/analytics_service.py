"""Logique métier analytique en lecture seule (run actif, agrégations, D-07/D-12, cache D-10)."""
from __future__ import annotations

import logging
import math
import time
from datetime import date, timedelta
from typing import Any, Callable

from src.cache import RedisCache, build_cache_key
from src.core.config import Settings
from src.core.errors import AppError
from src.ingestion.contracts import TIMEZONE
from src.repositories.analytics_repository import AnalyticsRepository
from src.repositories.forecast_repository import ForecastRepository
from src.repositories.runs_repository import RunsRepository
from src.repositories.zones_repository import ZonesRepository
from src.schemas.api import (
    FORECAST_HISTORICAL_WARNING,
    OBSERVED_DEMAND_WARNING,
    DataPeriod,
    DemandDailyRow,
    DemandHourlyRow,
    Envelope,
    ForecastRow,
    Meta,
    OdFlowRow,
    OverviewData,
    Pagination,
    PeriodComparison,
    PerformanceDailyRow,
    PerformanceHourlyRow,
)
from src.services.catalog_service import generated_at_utc
from src.services.validation import (
    OD_LIMIT_DEFAULT,
    OD_LIMIT_MAX,
    compute_period_variation,
    normalize_borough,
    previous_period,
    validate_granularity,
    validate_limit,
    validate_model_version,
    validate_page,
    validate_period,
    validate_zone_id,
)

logger = logging.getLogger("nyc_mobility.services.analytics")


def _start_iso(day: date) -> str:
    return f"{day.isoformat()}T00:00:00"


def _end_exclusive_iso(day: date) -> str:
    return f"{(day + timedelta(days=1)).isoformat()}T00:00:00"


def _mean(total: float, count: int) -> float | None:
    if count <= 0:
        return None
    return round(float(total) / count, 6)


class AnalyticsService:
    def __init__(
        self,
        analytics_repository: AnalyticsRepository,
        runs_repository: RunsRepository,
        zones_repository: ZonesRepository,
        settings: Settings,
        cache: RedisCache | None = None,
        forecast_repository: ForecastRepository | None = None,
    ) -> None:
        self._analytics = analytics_repository
        self._runs = runs_repository
        self._zones = zones_repository
        self._settings = settings
        self._cache = cache
        self._forecast = forecast_repository

    def _active_run(self) -> dict:
        started = time.perf_counter()
        try:
            run = self._runs.find_active_run(self._settings.dataset_version)
        finally:
            if self._cache is not None:
                self._cache.metrics.record_mongo(
                    (time.perf_counter() - started) * 1000.0
                )
        if not run or not run.get("run_id") or not run.get("dataset_version"):
            raise AppError(
                404,
                "NO_ACTIVE_RUN",
                "Aucun run réussi disponible pour ce dataset.",
                {"dataset_version": self._settings.dataset_version},
            )
        return run

    def _zones_reference(self) -> tuple[list[dict], set[int], dict[str, str]]:
        started = time.perf_counter()
        try:
            zones = self._zones.list_zones()
        finally:
            if self._cache is not None:
                self._cache.metrics.record_mongo(
                    (time.perf_counter() - started) * 1000.0
                )
        zone_ids = {int(zone["location_id"]) for zone in zones}
        borough_map: dict[str, str] = {}
        for zone in zones:
            raw_borough = str(zone["borough"])
            borough_map[raw_borough.strip().lower()] = raw_borough
        return zones, zone_ids, borough_map

    def _resolve_zone_filter(
        self,
        zone_id: int | None,
        borough: str | None,
        zone_field: str = "zone_id",
    ) -> tuple[list[int] | None, str | None]:
        """Retourne (identifiants de zones à filtrer, borough normalisé minuscule)."""
        if zone_id is not None:
            validate_zone_id(zone_id, zone_field)
        if zone_id is None and borough is None:
            return None, None
        zones, zone_ids, borough_map = self._zones_reference()
        if zone_id is not None and zone_id not in zone_ids:
            raise AppError(
                404,
                "ZONE_NOT_FOUND",
                "Zone inexistante dans le référentiel.",
                {"field": zone_field, "zone_id": zone_id},
            )

        normalized_borough: str | None = None
        canonical_borough: str | None = None
        if borough is not None:
            canonical_borough = normalize_borough(borough, borough_map)
            normalized_borough = borough.strip().lower()

        if zone_id is None and canonical_borough is None:
            return None, None
        if zone_id is not None and canonical_borough is None:
            return [zone_id], None
        borough_zone_ids = {
            int(zone["location_id"])
            for zone in zones
            if str(zone["borough"]) == canonical_borough
        }
        if zone_id is not None:
            return ([zone_id] if zone_id in borough_zone_ids else []), normalized_borough
        return sorted(borough_zone_ids), normalized_borough

    @staticmethod
    def _meta(
        run: dict,
        from_date: date,
        to_date: date,
        pagination: Pagination | None = None,
        warnings: list[str] | None = None,
    ) -> Meta:
        return Meta(
            dataset_version=run["dataset_version"],
            run_id=run["run_id"],
            generated_at=generated_at_utc(),
            cached=False,
            timezone=TIMEZONE,
            data_period=DataPeriod(
                from_=from_date.isoformat(), to=to_date.isoformat()
            ),
            warnings=warnings if warnings is not None else [OBSERVED_DEMAND_WARNING],
            pagination=pagination,
        )

    def _cache_or_compute(
        self,
        endpoint: str,
        run: dict,
        params: dict[str, Any],
        envelope_type: Any,
        compute: Callable[[], Any],
    ) -> Any:
        if self._cache is None or not self._cache.enabled:
            started = time.perf_counter()
            envelope = compute()
            if self._cache is not None:
                self._cache.metrics.record_mongo(
                    (time.perf_counter() - started) * 1000.0
                )
            envelope.meta.cached = False
            return envelope

        dataset_version = run["dataset_version"]
        run_id = run["run_id"]
        key = build_cache_key(
            self._cache.key_prefix, dataset_version, run_id, endpoint, params
        )
        result = self._cache.get(key, dataset_version, run_id, defer_hit=True)
        skip_write = result.status == "fallback"
        if result.status == "hit" and result.payload is not None:
            try:
                envelope = envelope_type.model_validate(result.payload)
                envelope.meta.cached = True
                self._cache.metrics.record_hit()
                logger.info("cache_hit endpoint=%s source=redis", endpoint)
                return envelope
            except Exception as exc:
                self._cache.metrics.record_error("deserialize_schema")
                self._cache.metrics.record_miss()
                logger.warning(
                    "cache_error operation=deserialize_schema endpoint=%s "
                    "error_type=%s; invalid entry deleted and recovered from MongoDB",
                    endpoint,
                    type(exc).__name__,
                )
                self._cache.delete(key)
                result_status = "invalid"
        else:
            result_status = result.status

        if result_status == "fallback":
            logger.info(
                "cache_fallback endpoint=%s source=mongodb (Redis unavailable)",
                endpoint,
            )
        elif result_status == "invalid":
            logger.info(
                "cache_miss endpoint=%s source=mongodb (invalid entry replaced)",
                endpoint,
            )
        else:
            logger.info("cache_miss endpoint=%s source=mongodb (computed)", endpoint)

        started = time.perf_counter()
        envelope = compute()
        self._cache.metrics.record_mongo(
            (time.perf_counter() - started) * 1000.0
        )
        envelope.meta.cached = False
        if not skip_write:
            self._cache.set(
                key,
                dataset_version,
                run_id,
                envelope.model_dump(mode="json", by_alias=True),
            )
        return envelope

    def overview(
        self, from_raw: str, to_raw: str, borough: str | None = None
    ) -> Envelope[OverviewData]:
        from_date, to_date = validate_period(from_raw, to_raw)
        zone_ids, normalized_borough = self._resolve_zone_filter(None, borough)
        run = self._active_run()
        params: dict[str, Any] = {
            "from": from_date.isoformat(),
            "to": to_date.isoformat(),
        }
        if normalized_borough is not None:
            params["borough"] = normalized_borough

        def compute() -> Envelope[OverviewData]:
            dataset_version = run["dataset_version"]
            run_id = run["run_id"]
            start_iso = _start_iso(from_date)
            end_exclusive_iso = _end_exclusive_iso(to_date)

            demand_totals = self._analytics.aggregate_demand_totals(
                dataset_version, run_id, start_iso, end_exclusive_iso, zone_ids
            )
            performance_totals = self._analytics.aggregate_performance_totals(
                dataset_version, run_id, start_iso, end_exclusive_iso, zone_ids
            )

            previous_from, previous_to = previous_period(from_date, to_date)
            previous_totals = self._analytics.aggregate_demand_totals(
                dataset_version,
                run_id,
                _start_iso(previous_from),
                _end_exclusive_iso(previous_to),
                zone_ids,
            )

            pickups_total = int(demand_totals.get("pickups_total", 0))
            previous_pickups = int(previous_totals.get("pickups_total", 0))
            trips_total = int(performance_totals.get("trips_total", 0))
            speed_valid_count = int(performance_totals.get("speed_valid_count", 0))
            variation = compute_period_variation(pickups_total, previous_pickups)

            comparison = PeriodComparison(
                reference_period=DataPeriod(
                    from_=previous_from.isoformat(), to=previous_to.isoformat()
                ),
                current_pickups=pickups_total,
                previous_pickups=previous_pickups,
                variation_pct=variation["variation_pct"],
                variation_pct_masked=variation["variation_pct_masked"],
                mask_reason=variation["mask_reason"],
            )
            data = OverviewData(
                pickups_total=pickups_total,
                trips_total=trips_total,
                mean_duration_min=_mean(
                    performance_totals.get("sum_duration_min", 0.0), trips_total
                ),
                median_duration_min=None,
                mean_distance_mi=_mean(
                    performance_totals.get("sum_distance_mi", 0.0), trips_total
                ),
                mean_speed_mph=_mean(
                    performance_totals.get("sum_speed_mph", 0.0), speed_valid_count
                ),
                speed_valid_count=speed_valid_count,
                flagged_count=int(performance_totals.get("flagged_count", 0)),
                comparison=comparison,
            )
            filters: dict = {
                "from": from_date.isoformat(),
                "to": to_date.isoformat(),
            }
            if normalized_borough is not None:
                filters["borough"] = normalized_borough
            return Envelope[OverviewData](
                meta=self._meta(run, from_date, to_date),
                filters=filters,
                data=[data],
            )

        return self._cache_or_compute(
            "overview", run, params, Envelope[OverviewData], compute
        )

    def demand(
        self,
        from_raw: str,
        to_raw: str,
        zone_id: int | None = None,
        borough: str | None = None,
        granularity: str = "hour",
    ) -> Envelope[DemandHourlyRow | DemandDailyRow]:
        from_date, to_date = validate_period(from_raw, to_raw)
        granularity = validate_granularity(granularity)
        zone_ids, normalized_borough = self._resolve_zone_filter(zone_id, borough)
        run = self._active_run()
        params: dict[str, Any] = {
            "from": from_date.isoformat(),
            "to": to_date.isoformat(),
            "granularity": granularity,
        }
        if zone_id is not None:
            params["zone_id"] = zone_id
        if normalized_borough is not None:
            params["borough"] = normalized_borough

        def compute() -> Envelope[DemandHourlyRow | DemandDailyRow]:
            dataset_version = run["dataset_version"]
            run_id = run["run_id"]
            start_iso = _start_iso(from_date)
            end_exclusive_iso = _end_exclusive_iso(to_date)

            if granularity == "hour":
                raw_rows = self._analytics.find_demand_hourly(
                    dataset_version, run_id, start_iso, end_exclusive_iso, zone_ids
                )
                data = [DemandHourlyRow(**row) for row in raw_rows]
            else:
                raw_rows = self._analytics.aggregate_demand_daily(
                    dataset_version, run_id, start_iso, end_exclusive_iso, zone_ids
                )
                data = [DemandDailyRow(**row) for row in raw_rows]
            filters: dict = {
                "from": from_date.isoformat(),
                "to": to_date.isoformat(),
                "granularity": granularity,
            }
            if zone_id is not None:
                filters["zone_id"] = zone_id
            if normalized_borough is not None:
                filters["borough"] = normalized_borough
            return Envelope[DemandHourlyRow | DemandDailyRow](
                meta=self._meta(run, from_date, to_date),
                filters=filters,
                data=data,
            )

        return self._cache_or_compute(
            "demand",
            run,
            params,
            Envelope[DemandHourlyRow | DemandDailyRow],
            compute,
        )

    @staticmethod
    def _performance_model(row: dict, bucket_field: str) -> dict:
        trip_count = int(row["trip_count"])
        speed_valid_count = int(row["speed_valid_count"])
        return {
            bucket_field: row[bucket_field],
            "pickup_location_id": int(row["pickup_location_id"]),
            "trip_count": trip_count,
            "sum_duration_min": float(row["sum_duration_min"]),
            "mean_duration_min": _mean(row["sum_duration_min"], trip_count),
            "median_duration_min": None,
            "sum_distance_mi": float(row["sum_distance_mi"]),
            "mean_distance_mi": _mean(row["sum_distance_mi"], trip_count),
            "speed_valid_count": speed_valid_count,
            "sum_speed_mph": float(row["sum_speed_mph"]),
            "mean_speed_mph": _mean(row["sum_speed_mph"], speed_valid_count),
            "flagged_count": int(row["flagged_count"]),
        }

    def performance(
        self,
        from_raw: str,
        to_raw: str,
        zone_id: int | None = None,
        borough: str | None = None,
        granularity: str = "hour",
    ) -> Envelope[PerformanceHourlyRow | PerformanceDailyRow]:
        from_date, to_date = validate_period(from_raw, to_raw)
        granularity = validate_granularity(granularity)
        zone_ids, normalized_borough = self._resolve_zone_filter(zone_id, borough)
        run = self._active_run()
        params: dict[str, Any] = {
            "from": from_date.isoformat(),
            "to": to_date.isoformat(),
            "granularity": granularity,
        }
        if zone_id is not None:
            params["zone_id"] = zone_id
        if normalized_borough is not None:
            params["borough"] = normalized_borough

        def compute() -> Envelope[PerformanceHourlyRow | PerformanceDailyRow]:
            dataset_version = run["dataset_version"]
            run_id = run["run_id"]
            start_iso = _start_iso(from_date)
            end_exclusive_iso = _end_exclusive_iso(to_date)

            if granularity == "hour":
                raw_rows = self._analytics.find_performance_hourly(
                    dataset_version, run_id, start_iso, end_exclusive_iso, zone_ids
                )
                data = [
                    PerformanceHourlyRow(
                        **self._performance_model(row, "hour_start")
                    )
                    for row in raw_rows
                ]
            else:
                raw_rows = self._analytics.aggregate_performance_daily(
                    dataset_version, run_id, start_iso, end_exclusive_iso, zone_ids
                )
                data = [
                    PerformanceDailyRow(
                        **self._performance_model(row, "day_start")
                    )
                    for row in raw_rows
                ]
            filters: dict = {
                "from": from_date.isoformat(),
                "to": to_date.isoformat(),
                "granularity": granularity,
            }
            if zone_id is not None:
                filters["zone_id"] = zone_id
            if normalized_borough is not None:
                filters["borough"] = normalized_borough
            return Envelope[PerformanceHourlyRow | PerformanceDailyRow](
                meta=self._meta(run, from_date, to_date),
                filters=filters,
                data=data,
            )

        return self._cache_or_compute(
            "performance",
            run,
            params,
            Envelope[PerformanceHourlyRow | PerformanceDailyRow],
            compute,
        )

    def od_flows(
        self,
        from_raw: str,
        to_raw: str,
        origin_zone_id: int | None = None,
        dest_zone_id: int | None = None,
        limit: int = OD_LIMIT_DEFAULT,
        page: int = 1,
    ) -> Envelope[OdFlowRow]:
        from_date, to_date = validate_period(from_raw, to_raw)
        limit = validate_limit(limit, OD_LIMIT_MAX)
        page = validate_page(page)
        if origin_zone_id is not None:
            validate_zone_id(origin_zone_id, "origin_zone_id")
        if dest_zone_id is not None:
            validate_zone_id(dest_zone_id, "dest_zone_id")
        run = self._active_run()
        _, zone_ids, _ = self._zones_reference()
        if origin_zone_id is not None and origin_zone_id not in zone_ids:
            raise AppError(
                404,
                "ZONE_NOT_FOUND",
                "Zone inexistante dans le référentiel.",
                {"field": "origin_zone_id", "zone_id": origin_zone_id},
            )
        if dest_zone_id is not None and dest_zone_id not in zone_ids:
            raise AppError(
                404,
                "ZONE_NOT_FOUND",
                "Zone inexistante dans le référentiel.",
                {"field": "dest_zone_id", "zone_id": dest_zone_id},
            )
        params: dict[str, Any] = {
            "from": from_date.isoformat(),
            "to": to_date.isoformat(),
            "limit": limit,
            "page": page,
        }
        if origin_zone_id is not None:
            params["origin_zone_id"] = origin_zone_id
        if dest_zone_id is not None:
            params["dest_zone_id"] = dest_zone_id

        def compute() -> Envelope[OdFlowRow]:
            rows, total = self._analytics.find_od_page(
                run["dataset_version"],
                run["run_id"],
                _start_iso(from_date),
                _end_exclusive_iso(to_date),
                origin_zone_id,
                dest_zone_id,
                limit,
                page,
            )
            total_pages = math.ceil(total / limit) if total > 0 else 0
            pagination = Pagination(
                page=page,
                limit=limit,
                total_items=total,
                total_pages=total_pages,
                has_next=page < total_pages,
                has_previous=page > 1,
            )
            filters: dict = {
                "from": from_date.isoformat(),
                "to": to_date.isoformat(),
                "limit": limit,
                "page": page,
            }
            if origin_zone_id is not None:
                filters["origin_zone_id"] = origin_zone_id
            if dest_zone_id is not None:
                filters["dest_zone_id"] = dest_zone_id
            return Envelope[OdFlowRow](
                meta=self._meta(run, from_date, to_date, pagination=pagination),
                filters=filters,
                data=[OdFlowRow(**row) for row in rows],
            )

        return self._cache_or_compute(
            "od-flows", run, params, Envelope[OdFlowRow], compute
        )

    def forecast(
        self,
        from_raw: str,
        to_raw: str,
        zone_id: int | None = None,
        model_version: str | None = None,
    ) -> Envelope[ForecastRow]:
        from_date, to_date = validate_period(from_raw, to_raw)
        if model_version is not None:
            model_version = validate_model_version(model_version)
        zone_ids, _ = self._resolve_zone_filter(zone_id, None)
        if self._forecast is None:
            raise AppError(
                503,
                "FORECAST_UNAVAILABLE",
                "Dépôt de prévisions non configuré.",
                {},
            )
        run = self._active_run()
        dataset_version = run["dataset_version"]
        run_id = run["run_id"]
        if model_version is None:
            started = time.perf_counter()
            try:
                model_version = self._forecast.find_latest_model_version(
                    dataset_version, run_id
                )
            finally:
                if self._cache is not None:
                    self._cache.metrics.record_mongo(
                        (time.perf_counter() - started) * 1000.0
                    )
            if model_version is None:
                raise AppError(
                    404,
                    "FORECAST_NOT_FOUND",
                    "Aucune prévision publiée pour ce dataset et ce run.",
                    {
                        "dataset_version": dataset_version,
                        "run_id": run_id,
                        "reason": "NO_PUBLISHED_FORECAST",
                    },
                )
        else:
            started = time.perf_counter()
            try:
                exists = self._forecast.model_version_exists(
                    dataset_version, run_id, model_version
                )
            finally:
                if self._cache is not None:
                    self._cache.metrics.record_mongo(
                        (time.perf_counter() - started) * 1000.0
                    )
            if not exists:
                raise AppError(
                    404,
                    "FORECAST_NOT_FOUND",
                    "Version de modèle de prévision introuvable pour ce run.",
                    {
                        "dataset_version": dataset_version,
                        "run_id": run_id,
                        "model_version": model_version,
                        "field": "model_version",
                    },
                )
        resolved_model_version = model_version
        params: dict[str, Any] = {
            "from": from_date.isoformat(),
            "to": to_date.isoformat(),
            "model_version": resolved_model_version,
        }
        if zone_id is not None:
            params["zone_id"] = zone_id

        def compute() -> Envelope[ForecastRow]:
            rows = self._forecast.find_forecast(
                dataset_version,
                run_id,
                resolved_model_version,
                _start_iso(from_date),
                _end_exclusive_iso(to_date),
                zone_id,
            )
            filters: dict = {
                "from": from_date.isoformat(),
                "to": to_date.isoformat(),
                "model_version": resolved_model_version,
            }
            if zone_id is not None:
                filters["zone_id"] = zone_id
            return Envelope[ForecastRow](
                meta=self._meta(
                    run,
                    from_date,
                    to_date,
                    warnings=[FORECAST_HISTORICAL_WARNING, OBSERVED_DEMAND_WARNING],
                ),
                filters=filters,
                data=[ForecastRow(**row) for row in rows],
            )

        return self._cache_or_compute(
            "forecast", run, params, Envelope[ForecastRow], compute
        )
