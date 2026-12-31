from __future__ import annotations

import json

import pytest

from src.cache import RedisCache, build_cache_key
from src.core.config import Settings
from src.core.errors import AppError
from src.services.analytics_service import AnalyticsService
from tests.cache_fakes import (
    ACTIVE_RUN,
    ZONES,
    FailingGetRedisClient,
    FailingSetRedisClient,
    FakeAnalyticsRepository,
    FakeRedisClient,
    FakeRunsRepository,
    FakeZonesRepository,
)

SETTINGS = Settings(
    dataset_version="yellow_2025_v001",
    redis_url="",
    redis_key_prefix="nyc-mob",
    redis_cache_ttl_seconds=300,
)
DEMAND_ROW = {
    "hour_start": "2025-01-02T08:00:00",
    "pickup_location_id": 4,
    "pickup_count": 12,
}


def make_service(cache, analytics=None, runs=None, settings=None):
    analytics = analytics or FakeAnalyticsRepository(demand_hourly=[DEMAND_ROW])
    runs = runs or FakeRunsRepository(active_run=dict(ACTIVE_RUN))
    service = AnalyticsService(
        analytics,
        runs,
        FakeZonesRepository(ZONES),
        settings or SETTINGS,
        cache=cache,
    )
    return service, analytics, runs


def test_miss_then_hit_calls_mongodb_once_and_meta_cached_is_dynamic() -> None:
    client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=client)
    service, analytics, _ = make_service(cache)

    first = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert first.meta.cached is False
    assert first.data[0].pickup_count == 12
    assert len(analytics.calls) == 1
    key = (
        "nyc-mob:yellow_2025_v001:run_active:demand:"
        "from=2025-01-02:granularity=hour:to=2025-01-02:zone_id=4"
    )
    assert list(client.data) == [key]
    stored = json.loads(client.data[key])
    assert stored["payload"]["meta"]["cached"] is False
    assert stored["dataset_version"] == "yellow_2025_v001"
    assert stored["run_id"] == "run_active"

    second = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert second.meta.cached is True
    assert second.model_dump(mode="json", by_alias=True)["data"] == (
        first.model_dump(mode="json", by_alias=True)["data"]
    )
    assert second.filters == first.filters
    assert len(analytics.calls) == 1
    assert json.loads(client.data[key])["payload"]["meta"]["cached"] is False
    snapshot = cache.snapshot()
    assert snapshot["cache_miss"] == 1
    assert snapshot["cache_hit"] == 1
    assert snapshot["redis_write_count"] == 1


def test_defaults_are_applied_before_key_and_url_equivalent_hits() -> None:
    client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=client)
    service, analytics, _ = make_service(cache)

    first = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    second = service.demand(
        "2025-01-02", "2025-01-02", zone_id=4, granularity="hour"
    )
    assert first.meta.cached is False
    assert second.meta.cached is True
    assert len(analytics.calls) == 1
    assert list(client.data) == [
        "nyc-mob:yellow_2025_v001:run_active:demand:"
        "from=2025-01-02:granularity=hour:to=2025-01-02:zone_id=4"
    ]

    od_first = service.od_flows("2025-01-02", "2025-01-02")
    od_second = service.od_flows("2025-01-02", "2025-01-02", limit=100, page=1)
    assert od_first.meta.cached is False
    assert od_second.meta.cached is True
    assert (
        "nyc-mob:yellow_2025_v001:run_active:od-flows:"
        "from=2025-01-02:limit=100:page=1:to=2025-01-02"
    ) in client.data


def test_different_parameters_run_and_dataset_never_share_cache_keys() -> None:
    client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=client)
    analytics = FakeAnalyticsRepository(demand_hourly=[DEMAND_ROW])
    runs = FakeRunsRepository(active_run=dict(ACTIVE_RUN))
    service, analytics, runs = make_service(cache, analytics=analytics, runs=runs)

    first = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert first.meta.cached is False

    other_param = service.demand("2025-01-02", "2025-01-02", zone_id=161)
    assert other_param.meta.cached is False
    assert len(analytics.calls) == 2

    runs.active_run = {
        "run_id": "run_next",
        "dataset_version": "yellow_2025_v001",
        "status": "SUCCEEDED",
    }
    other_run = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert other_run.meta.cached is False
    assert other_run.meta.run_id == "run_next"
    assert len(analytics.calls) == 3
    assert analytics.calls[-1][2] == "run_next"

    other_settings = Settings(
        dataset_version="other_v001",
        redis_url="",
        redis_key_prefix="nyc-mob",
    )
    other_runs = FakeRunsRepository(
        active_run={
            "run_id": "run_other",
            "dataset_version": "other_v001",
            "status": "SUCCEEDED",
        }
    )
    other_service, other_analytics, _ = make_service(
        cache,
        analytics=FakeAnalyticsRepository(demand_hourly=[DEMAND_ROW]),
        runs=other_runs,
        settings=other_settings,
    )
    other_dataset = other_service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert other_dataset.meta.cached is False
    assert other_dataset.meta.dataset_version == "other_v001"
    assert len(other_analytics.calls) == 1

    keys = set(client.data)
    assert len(keys) == 4
    assert any(":run_next:" in key for key in keys)
    assert any(":other_v001:run_other:" in key for key in keys)


def test_redis_unavailable_falls_back_to_mongodb_without_writing() -> None:
    client = FailingGetRedisClient()
    cache = RedisCache(SETTINGS, client=client)
    service, analytics, _ = make_service(cache)

    response = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert response.meta.cached is False
    assert response.data[0].pickup_count == 12
    assert len(analytics.calls) == 1
    assert client.set_calls == []
    snapshot = cache.snapshot()
    assert snapshot["cache_error"] == 1
    assert snapshot["cache_fallback"] == 1
    assert snapshot["cache_miss"] == 0


def test_redis_write_failure_keeps_response_and_next_request_retries() -> None:
    client = FailingSetRedisClient()
    cache = RedisCache(SETTINGS, client=client)
    service, analytics, _ = make_service(cache)

    first = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert first.meta.cached is False
    assert first.data[0].pickup_count == 12
    assert len(analytics.calls) == 1
    assert len(client.set_calls) == 1
    assert cache.snapshot()["cache_error"] == 1
    assert cache.snapshot()["cache_fallback"] == 0

    second = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert second.meta.cached is False
    assert len(analytics.calls) == 2


def test_corrupted_entry_is_recovered_and_replaced_from_mongodb() -> None:
    client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=client)
    service, analytics, _ = make_service(cache)
    key = build_cache_key(
        "nyc-mob",
        "yellow_2025_v001",
        "run_active",
        "demand",
        {
            "from": "2025-01-02",
            "to": "2025-01-02",
            "granularity": "hour",
            "zone_id": 4,
        },
    )
    client.data[key] = "{corrupted"

    recovered = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert recovered.meta.cached is False
    assert recovered.data[0].pickup_count == 12
    assert len(analytics.calls) == 1
    assert key in client.data
    assert json.loads(client.data[key])["payload"]["meta"]["cached"] is False

    hit = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert hit.meta.cached is True
    assert len(analytics.calls) == 1
    snapshot = cache.snapshot()
    assert snapshot["cache_error"] == 1
    assert snapshot["cache_miss"] == 1
    assert snapshot["cache_hit"] == 1


def test_schema_invalid_cached_payload_is_deleted_and_replaced() -> None:
    client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=client)
    service, analytics, _ = make_service(cache)
    key = build_cache_key(
        "nyc-mob",
        "yellow_2025_v001",
        "run_active",
        "demand",
        {
            "from": "2025-01-02",
            "to": "2025-01-02",
            "granularity": "hour",
            "zone_id": 4,
        },
    )
    client.data[key] = json.dumps(
        {
            "cached_at": "2026-12-31T10:00:00Z",
            "dataset_version": "yellow_2025_v001",
            "run_id": "run_active",
            "payload": {
                "meta": {
                    "dataset_version": "yellow_2025_v001",
                    "run_id": "run_active",
                    "generated_at": "2026-12-31T10:00:00Z",
                    "cached": False,
                    "warnings": [],
                },
                "filters": {},
                "data": [{"hour_start": "2025-01-02T08:00:00"}],
            },
        }
    )

    recovered = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert recovered.meta.cached is False
    assert recovered.data[0].pickup_count == 12
    assert len(analytics.calls) == 1
    assert json.loads(client.data[key])["payload"]["data"][0]["pickup_count"] == 12
    hit = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert hit.meta.cached is True
    assert len(analytics.calls) == 1
    snapshot = cache.snapshot()
    assert snapshot["cache_error"] == 1
    assert snapshot["cache_miss"] == 1
    assert snapshot["cache_hit"] == 1


def test_errors_are_never_cached() -> None:
    client = FakeRedisClient()
    cache = RedisCache(SETTINGS, client=client)
    service, analytics, runs = make_service(cache)

    with pytest.raises(AppError) as exc:
        service.demand("2025-01-02", "2025-01-01", zone_id=4)
    assert exc.value.status_code == 400
    assert client.get_calls == []
    assert client.set_calls == []
    assert analytics.calls == []

    runs.active_run = None
    with pytest.raises(AppError) as exc:
        service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert exc.value.code == "NO_ACTIVE_RUN"
    assert client.get_calls == []
    assert client.set_calls == []

    failing_analytics = FakeAnalyticsRepository(fail_demand=True)
    failing_service, _, _ = make_service(
        cache,
        analytics=failing_analytics,
        runs=FakeRunsRepository(active_run=dict(ACTIVE_RUN)),
    )
    with pytest.raises(RuntimeError):
        failing_service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert client.data == {}
    assert client.set_calls == []


def test_cache_disabled_by_config_reads_mongodb_directly() -> None:
    cache = RedisCache(SETTINGS, client=None)
    assert cache.enabled is False
    service, analytics, _ = make_service(cache)
    response = service.demand("2025-01-02", "2025-01-02", zone_id=4)
    assert response.meta.cached is False
    assert len(analytics.calls) == 1
    assert cache.snapshot()["cache_hit"] == 0
    assert cache.snapshot()["cache_miss"] == 0
