from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.cache import RedisCache
from src.core.config import Settings
from src.core.errors import AppError
from src.schemas.api import FORECAST_HISTORICAL_WARNING, OBSERVED_DEMAND_WARNING
from src.services.analytics_service import AnalyticsService
from tests.cache_fakes import (
    ACTIVE_RUN,
    ZONES,
    FailingGetRedisClient,
    FakeAnalyticsRepository,
    FakeForecastRepository,
    FakeRedisClient,
    FakeRunsRepository,
    FakeZonesRepository,
)

SETTINGS = Settings(
    mongo_uri="mongodb://127.0.0.1:1",
    mongodb_db="nyc_mobility_unit_forecast_test",
    mongo_timeout_ms=50,
    dataset_version="yellow_2025_v001",
    redis_url="",
    redis_key_prefix="nyc-mob",
)
FORECAST_ROW = {
    "target_hour": "2025-11-01T08:00:00",
    "pickup_location_id": 161,
    "predicted_pickups": 118.429,
    "horizon_hour": 9,
    "forecast_origin": "2025-10-31T23:00:00",
    "forecast_timestamp": "2026-12-31T13:01:35Z",
    "model_version": "seasonal_blend_v1",
    "model_type": "seasonal_profile_blend",
    "dataset_version": "yellow_2025_v001",
    "run_id": "run_active",
    "generated_at": "2026-12-31T13:01:35Z",
}
FORECAST_URL = (
    "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=161"
)


def make_service(forecast=None, cache=None):
    analytics = FakeAnalyticsRepository()
    runs = FakeRunsRepository(active_run=dict(ACTIVE_RUN))
    zones = FakeZonesRepository(ZONES)
    forecast = forecast or FakeForecastRepository(rows=[dict(FORECAST_ROW)])
    service = AnalyticsService(
        analytics,
        runs,
        zones,
        SETTINGS,
        cache=cache,
        forecast_repository=forecast,
    )
    return service, analytics, forecast


def test_forecast_returns_rows_warnings_and_provenance() -> None:
    service, _, forecast = make_service()
    envelope = service.forecast("2025-11-01", "2025-11-01", zone_id=161)
    assert envelope.meta.dataset_version == "yellow_2025_v001"
    assert envelope.meta.run_id == "run_active"
    assert envelope.meta.cached is False
    assert envelope.meta.warnings == [
        FORECAST_HISTORICAL_WARNING,
        OBSERVED_DEMAND_WARNING,
    ]
    assert envelope.filters == {
        "from": "2025-11-01",
        "to": "2025-11-01",
        "model_version": "seasonal_blend_v1",
        "zone_id": 161,
    }
    row = envelope.data[0]
    assert row.target_hour == "2025-11-01T08:00:00"
    assert row.predicted_pickups == 118.429
    assert row.forecast_origin == "2025-10-31T23:00:00"
    assert row.model_version == "seasonal_blend_v1"
    assert row.model_type == "seasonal_profile_blend"
    assert ("find_forecast", "yellow_2025_v001", "run_active", "seasonal_blend_v1",
            "2025-11-01T00:00:00", "2025-11-02T00:00:00", 161) in forecast.calls
    dumped = envelope.model_dump(mode="json", by_alias=True)
    assert FORECAST_HISTORICAL_WARNING in dumped["meta"]["warnings"]


def test_forecast_resolves_explicit_model_version_and_rejects_unknown() -> None:
    forecast = FakeForecastRepository(
        latest_model_version="other_v2",
        existing_model_versions={"seasonal_blend_v1", "other_v2"},
        rows=[dict(FORECAST_ROW)],
    )
    service, _, _ = make_service(forecast=forecast)
    envelope = service.forecast(
        "2025-11-01", "2025-11-01", model_version="seasonal_blend_v1"
    )
    assert envelope.filters["model_version"] == "seasonal_blend_v1"
    assert ("model_version_exists", "yellow_2025_v001", "run_active", "seasonal_blend_v1") in forecast.calls

    with pytest.raises(AppError) as exc:
        service.forecast("2025-11-01", "2025-11-01", model_version="unknown_v9")
    assert exc.value.status_code == 404
    assert exc.value.code == "FORECAST_NOT_FOUND"
    assert exc.value.details["model_version"] == "unknown_v9"

    with pytest.raises(AppError) as exc:
        service.forecast("2025-11-01", "2025-11-01", model_version="bad version!")
    assert exc.value.status_code == 400
    assert exc.value.code == "INVALID_PARAMETER"


def test_forecast_without_publication_is_explicit_404() -> None:
    service, _, _ = make_service(
        forecast=FakeForecastRepository(latest_model_version=None, rows=[])
    )
    with pytest.raises(AppError) as exc:
        service.forecast("2025-11-01", "2025-11-01")
    assert exc.value.status_code == 404
    assert exc.value.code == "FORECAST_NOT_FOUND"
    assert exc.value.details["reason"] == "NO_PUBLISHED_FORECAST"


def test_forecast_zone_validation_and_empty_period() -> None:
    service, _, _ = make_service()
    with pytest.raises(AppError) as exc:
        service.forecast("2025-11-01", "2025-11-01", zone_id=200)
    assert exc.value.status_code == 404
    assert exc.value.code == "ZONE_NOT_FOUND"
    with pytest.raises(AppError) as exc:
        service.forecast("2025-11-01", "2025-11-01", zone_id=266)
    assert exc.value.status_code == 400

    envelope = service.forecast("2025-12-01", "2025-12-01", zone_id=161)
    assert envelope.data == []
    assert envelope.meta.data_period is not None
    assert envelope.meta.data_period.from_ == "2025-12-01"

    with pytest.raises(AppError) as exc:
        service.forecast("2025-11-02", "2025-11-01")
    assert exc.value.status_code == 400


def _business_payload(body: dict) -> dict:
    meta = dict(body["meta"])
    meta.pop("cached")
    meta.pop("generated_at")
    return {"meta": meta, "filters": body["filters"], "data": body["data"]}


def test_forecast_api_cache_miss_hit_fallback_and_no_cache() -> None:
    app = create_app(SETTINGS)
    forecast = FakeForecastRepository(rows=[dict(FORECAST_ROW)])
    runs = FakeRunsRepository(active_run=dict(ACTIVE_RUN))
    zones = FakeZonesRepository(ZONES)
    analytics = FakeAnalyticsRepository()
    redis_client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=redis_client)

    with TestClient(app) as client:
        app.state.analytics_service = AnalyticsService(
            analytics, runs, zones, SETTINGS, cache=cache, forecast_repository=forecast
        )
        miss_response = client.get(FORECAST_URL)
        assert miss_response.status_code == 200, miss_response.text
        miss = miss_response.json()
        assert miss["meta"]["cached"] is False
        assert miss["data"] == [FORECAST_ROW]
        assert miss["meta"]["warnings"] == [
            FORECAST_HISTORICAL_WARNING,
            OBSERVED_DEMAND_WARNING,
        ]
        assert len(forecast.calls) == 2  # latest + find

        reordered = (
            "/api/v1/analytics/forecast?zone_id=161&to=2025-11-01"
            "&from=2025-11-01&model_version=seasonal_blend_v1"
        )
        hit_response = client.get(reordered)
        assert hit_response.status_code == 200, hit_response.text
        hit = hit_response.json()
        assert hit["meta"]["cached"] is True
        assert len(forecast.calls) == 3  # + model_version_exists, pas de find

        key = redis_client.set_calls[0]
        assert key == (
            "nyc-mob:yellow_2025_v001:run_active:forecast:"
            "from=2025-11-01:model_version=seasonal_blend_v1:to=2025-11-01:zone_id=161"
        )
        assert redis_client.ttl_calls[0][1] == 300

        fallback_forecast = FakeForecastRepository(rows=[dict(FORECAST_ROW)])
        fallback_cache = RedisCache(SETTINGS, client=FailingGetRedisClient())
        app.state.analytics_service = AnalyticsService(
            analytics,
            runs,
            zones,
            SETTINGS,
            cache=fallback_cache,
            forecast_repository=fallback_forecast,
        )
        fallback_response = client.get(FORECAST_URL)
        assert fallback_response.status_code == 200, fallback_response.text
        fallback = fallback_response.json()
        assert fallback["meta"]["cached"] is False
        assert fallback_cache.snapshot()["cache_fallback"] == 1

        no_cache_forecast = FakeForecastRepository(rows=[dict(FORECAST_ROW)])
        app.state.analytics_service = AnalyticsService(
            analytics, runs, zones, SETTINGS, cache=None, forecast_repository=no_cache_forecast
        )
        no_cache_response = client.get(FORECAST_URL)
        assert no_cache_response.status_code == 200, no_cache_response.text
        no_cache = no_cache_response.json()
        assert no_cache["meta"]["cached"] is False

        assert _business_payload(miss) == _business_payload(hit)
        assert _business_payload(miss) == _business_payload(fallback)
        assert _business_payload(miss) == _business_payload(no_cache)


def test_forecast_validation_errors_do_not_touch_cache_or_mongo() -> None:
    app = create_app(SETTINGS)
    forecast = FakeForecastRepository(rows=[dict(FORECAST_ROW)])
    runs = FakeRunsRepository(active_run=dict(ACTIVE_RUN))
    zones = FakeZonesRepository(ZONES)
    analytics = FakeAnalyticsRepository()
    redis_client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=redis_client)
    with TestClient(app) as client:
        app.state.analytics_service = AnalyticsService(
            analytics, runs, zones, SETTINGS, cache=cache, forecast_repository=forecast
        )
        invalid = client.get(
            "/api/v1/analytics/forecast?from=2025-11-02&to=2025-11-01"
        )
        assert invalid.status_code == 400
        assert redis_client.get_calls == []
        assert redis_client.set_calls == []
        assert forecast.calls == []
