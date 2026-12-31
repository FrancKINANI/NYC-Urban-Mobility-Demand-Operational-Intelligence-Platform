from __future__ import annotations

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.cache import RedisCache
from src.core.config import Settings
from src.services.analytics_service import AnalyticsService
from src.services.catalog_service import CatalogService
from tests.cache_fakes import (
    ACTIVE_RUN,
    ZONES,
    FailingGetRedisClient,
    FakeAnalyticsRepository,
    FakeRedisClient,
    FakeRunsRepository,
    FakeZonesRepository,
)

SETTINGS = Settings(
    mongo_uri="mongodb://127.0.0.1:1",
    mongodb_db="nyc_mobility_unit_cache_test",
    mongo_timeout_ms=50,
    dataset_version="yellow_2025_v001",
    redis_url="",
    redis_key_prefix="nyc-mob",
)
DEMAND_ROW = {
    "hour_start": "2025-01-02T08:00:00",
    "pickup_location_id": 4,
    "pickup_count": 12,
}
DEMAND_URL = (
    "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
)


def _business_payload(body: dict) -> dict:
    meta = dict(body["meta"])
    meta.pop("cached")
    meta.pop("generated_at")
    return {"meta": meta, "filters": body["filters"], "data": body["data"]}


class FakeMongo:
    def ping(self) -> None:
        return None


def test_api_miss_hit_fallback_and_no_cache_have_identical_business_payloads() -> None:
    app = create_app(SETTINGS)
    analytics = FakeAnalyticsRepository(demand_hourly=[DEMAND_ROW])
    runs = FakeRunsRepository(active_run=dict(ACTIVE_RUN))
    zones = FakeZonesRepository(ZONES)
    redis_client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=redis_client)

    with TestClient(app) as client:
        app.state.analytics_service = AnalyticsService(
            analytics, runs, zones, SETTINGS, cache=cache
        )
        miss_response = client.get(DEMAND_URL)
        assert miss_response.status_code == 200, miss_response.text
        miss = miss_response.json()
        assert miss["meta"]["cached"] is False
        assert len(analytics.calls) == 1

        reordered_url = (
            "/api/v1/analytics/demand?granularity=hour&zone_id=4"
            "&to=2025-01-02&from=2025-01-02"
        )
        hit_response = client.get(reordered_url)
        assert hit_response.status_code == 200, hit_response.text
        hit = hit_response.json()
        assert hit["meta"]["cached"] is True
        assert len(analytics.calls) == 1

        fallback_analytics = FakeAnalyticsRepository(demand_hourly=[DEMAND_ROW])
        fallback_cache = RedisCache(
            SETTINGS, client=FailingGetRedisClient()
        )
        app.state.analytics_service = AnalyticsService(
            fallback_analytics,
            runs,
            zones,
            SETTINGS,
            cache=fallback_cache,
        )
        fallback_response = client.get(DEMAND_URL)
        assert fallback_response.status_code == 200, fallback_response.text
        fallback = fallback_response.json()
        assert fallback["meta"]["cached"] is False
        assert len(fallback_analytics.calls) == 1
        assert fallback_cache.snapshot()["cache_fallback"] == 1

        no_cache_analytics = FakeAnalyticsRepository(demand_hourly=[DEMAND_ROW])
        app.state.analytics_service = AnalyticsService(
            no_cache_analytics, runs, zones, SETTINGS, cache=None
        )
        no_cache_response = client.get(DEMAND_URL)
        assert no_cache_response.status_code == 200, no_cache_response.text
        no_cache = no_cache_response.json()
        assert no_cache["meta"]["cached"] is False
        assert len(no_cache_analytics.calls) == 1

        assert _business_payload(miss) == _business_payload(hit)
        assert _business_payload(miss) == _business_payload(fallback)
        assert _business_payload(miss) == _business_payload(no_cache)


def test_api_catalog_endpoints_are_not_cached() -> None:
    app = create_app(SETTINGS)
    runs = FakeRunsRepository(
        active_run=dict(ACTIVE_RUN),
        runs=[
            {
                "run_id": "run_active",
                "dataset_version": "yellow_2025_v001",
                "status": "SUCCEEDED",
                "started_at": "2026-01-01T00:00:00Z",
            }
        ],
    )
    zones = FakeZonesRepository(ZONES)
    redis_client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=redis_client)

    with TestClient(app) as client:
        app.state.cache = cache
        app.state.catalog_service = CatalogService(runs, zones, SETTINGS)
        for _ in range(2):
            runs_response = client.get("/api/v1/meta/runs?limit=5")
            assert runs_response.status_code == 200
            assert runs_response.json()["meta"]["cached"] is False
            zones_response = client.get("/api/v1/zones")
            assert zones_response.status_code == 200
            assert zones_response.json()["meta"]["cached"] is False
        assert redis_client.get_calls == []
        assert redis_client.set_calls == []
        assert cache.snapshot()["cache_hit"] == 0
        assert cache.snapshot()["cache_miss"] == 0
        assert len(runs.calls) == 2
        assert zones.calls == 2


def test_api_health_reports_redis_ok_or_unavailable_without_changing_contract() -> None:
    app = create_app(SETTINGS)
    redis_client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=redis_client)
    with TestClient(app) as client:
        app.state.mongo = FakeMongo()
        app.state.cache = cache
        ok = client.get("/health")
        assert ok.status_code == 200
        assert ok.json() == {"status": "ok", "mongodb": "ok", "redis": "ok"}

        redis_client.fail_ping = True
        unavailable = client.get("/health")
        assert unavailable.status_code == 200
        assert unavailable.json() == {
            "status": "ok", "mongodb": "ok", "redis": "unavailable"
        }

        app.state.cache = RedisCache(SETTINGS, client=None)
        disabled = client.get("/health")
        assert disabled.status_code == 200
        assert disabled.json()["redis"] == "unavailable"


def test_api_validation_errors_do_not_touch_cache() -> None:
    app = create_app(SETTINGS)
    analytics = FakeAnalyticsRepository(demand_hourly=[DEMAND_ROW])
    runs = FakeRunsRepository(active_run=dict(ACTIVE_RUN))
    zones = FakeZonesRepository(ZONES)
    redis_client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=redis_client)

    with TestClient(app) as client:
        app.state.analytics_service = AnalyticsService(
            analytics, runs, zones, SETTINGS, cache=cache
        )
        invalid = client.get(
            "/api/v1/analytics/overview?from=2025-01-02&to=2025-01-01"
        )
        assert invalid.status_code == 400
        assert redis_client.get_calls == []
        assert redis_client.set_calls == []
        assert analytics.calls == []
