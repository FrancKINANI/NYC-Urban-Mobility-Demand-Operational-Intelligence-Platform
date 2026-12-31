from __future__ import annotations

import json

import pytest

from src.cache import RedisCache, build_cache_key, normalize_cache_value
from src.core.config import Settings
from tests.cache_fakes import (
    FailingGetRedisClient,
    FailingSetRedisClient,
    FakeRedisClient,
)


def _settings(**overrides) -> Settings:
    base = {
        "redis_url": "",
        "redis_cache_ttl_seconds": 300,
        "redis_timeout_ms": 500,
        "redis_key_prefix": "nyc-mob",
    }
    base.update(overrides)
    return Settings(**base)


def _payload() -> dict:
    return {
        "meta": {
            "dataset_version": "yellow_2025_v001",
            "run_id": "run_1",
            "generated_at": "2026-12-31T10:00:00Z",
            "cached": False,
            "timezone": "America/New_York",
            "warnings": [],
        },
        "filters": {"from": "2025-01-01", "to": "2025-01-02"},
        "data": [{"hour_start": "2025-01-01T00:00:00", "pickup_location_id": 4, "pickup_count": 2}],
    }


def test_key_is_deterministic_sorted_normalized_and_isolated() -> None:
    params = {"to": "2025-01-31", "borough": "  MANHATTAN ", "from": "2025-01-01"}
    key = build_cache_key("nyc-mob:", "yellow_2025_v001", "run_1", "OVERVIEW", params)
    assert key == (
        "nyc-mob:yellow_2025_v001:run_1:overview:"
        "borough=manhattan:from=2025-01-01:to=2025-01-31"
    )
    reordered = {"from": "2025-01-01", "borough": "manhattan", "to": "2025-01-31"}
    assert build_cache_key("nyc-mob", "yellow_2025_v001", "run_1", "overview", reordered) == key

    with_absent = dict(params, dest_zone_id=None)
    assert build_cache_key("nyc-mob", "yellow_2025_v001", "run_1", "overview", with_absent) == key
    assert build_cache_key("nyc-mob", "yellow_2025_v001", "run_2", "overview", params) != key
    assert build_cache_key("nyc-mob", "other_v001", "run_1", "overview", params) != key
    assert build_cache_key("nyc-mob", "yellow_2025_v001", "run_1", "demand", params) != key

    spaced = build_cache_key(
        "nyc-mob", "yellow_2025_v001", "run_1", "overview",
        {"from": "2025-01-01", "to": "2025-01-31", "borough": "Staten Island"},
    )
    assert " " not in spaced
    assert "borough=staten%20island" in spaced


def test_key_normalizes_numeric_ids_booleans_and_defaults_ordering() -> None:
    assert normalize_cache_value("00161") == "161"
    assert normalize_cache_value(161) == "161"
    assert normalize_cache_value("0") == "0"
    assert normalize_cache_value(True) == "true"
    assert normalize_cache_value(False) == "false"
    with pytest.raises(ValueError):
        normalize_cache_value("   ")

    demand_key = build_cache_key(
        "nyc-mob", "yellow_2025_v001", "run_1", "demand",
        {"to": "2025-01-02", "zone_id": "0004", "granularity": "hour", "from": "2025-01-02"},
    )
    assert demand_key == (
        "nyc-mob:yellow_2025_v001:run_1:demand:"
        "from=2025-01-02:granularity=hour:to=2025-01-02:zone_id=4"
    )
    od_key = build_cache_key(
        "nyc-mob", "yellow_2025_v001", "run_1", "od-flows",
        {"page": 1, "limit": 100, "to": "2025-01-02", "from": "2025-01-02"},
    )
    assert od_key == (
        "nyc-mob:yellow_2025_v001:run_1:od-flows:"
        "from=2025-01-02:limit=100:page=1:to=2025-01-02"
    )
    with pytest.raises(ValueError):
        build_cache_key("", "dv", "run", "overview", {})


def test_redis_set_serializes_record_with_ttl_and_get_hits() -> None:
    client = FakeRedisClient()
    cache = RedisCache(_settings(), client=client)
    assert cache.enabled is True
    key = "nyc-mob:yellow_2025_v001:run_1:overview:from=2025-01-01:to=2025-01-02"

    assert cache.set(key, "yellow_2025_v001", "run_1", _payload()) is True
    assert client.ttl_calls[-1] == (key, 300)
    record = json.loads(client.data[key])
    assert set(record) == {"cached_at", "dataset_version", "run_id", "payload"}
    assert record["cached_at"].endswith("Z")
    assert record["dataset_version"] == "yellow_2025_v001"
    assert record["run_id"] == "run_1"
    assert record["payload"]["meta"]["cached"] is False

    result = cache.get(key, "yellow_2025_v001", "run_1")
    assert result.status == "hit"
    assert result.payload == _payload()
    assert result.elapsed_ms >= 0.0
    snapshot = cache.snapshot()
    assert snapshot["cache_hit"] == 1
    assert snapshot["cache_miss"] == 0
    assert snapshot["redis_read_count"] == 1
    assert snapshot["redis_write_count"] == 1

    assert cache.set(
        key, "yellow_2025_v001", "run_1", _payload(), ttl_seconds=7
    ) is True
    assert client.ttl_calls[-1] == (key, 7)


def test_redis_ttl_expiration_is_a_miss_and_configurable() -> None:
    client = FakeRedisClient()
    cache = RedisCache(_settings(redis_cache_ttl_seconds=300), client=client)
    key = "nyc-mob:yellow_2025_v001:run_1:overview:from=2025-01-01:to=2025-01-02"
    cache.set(key, "yellow_2025_v001", "run_1", _payload())

    client.now = 299.0
    assert cache.get(key, "yellow_2025_v001", "run_1").status == "hit"
    client.now = 300.0
    expired = cache.get(key, "yellow_2025_v001", "run_1")
    assert expired.status == "miss"
    assert expired.payload is None
    assert cache.snapshot()["cache_hit"] == 1
    assert cache.snapshot()["cache_miss"] == 1


def test_redis_corrupted_or_mismatched_entry_is_invalidated() -> None:
    client = FakeRedisClient()
    cache = RedisCache(_settings(), client=client)
    key = "nyc-mob:yellow_2025_v001:run_1:overview:from=2025-01-01:to=2025-01-02"

    client.data[key] = "{not-json"
    result = cache.get(key, "yellow_2025_v001", "run_1")
    assert result.status == "invalid"
    assert result.payload is None
    assert client.delete_calls == [key]
    assert key not in client.data
    snapshot = cache.snapshot()
    assert snapshot["cache_error"] == 1
    assert snapshot["cache_miss"] == 1

    wrong_run = {
        "cached_at": "2026-12-31T10:00:00Z",
        "dataset_version": "yellow_2025_v001",
        "run_id": "run_other",
        "payload": _payload(),
    }
    client.data[key] = json.dumps(wrong_run)
    assert cache.get(key, "yellow_2025_v001", "run_1").status == "invalid"
    assert key not in client.data

    wrong_shape = {
        "cached_at": "2026-12-31T10:00:00Z",
        "dataset_version": "yellow_2025_v001",
        "run_id": "run_1",
        "payload": {"meta": {"dataset_version": "yellow_2025_v001", "run_id": "run_1"}},
    }
    client.data[key] = json.dumps(wrong_shape)
    assert cache.get(key, "yellow_2025_v001", "run_1").status == "invalid"
    assert cache.snapshot()["cache_error"] == 3


def test_redis_read_error_falls_back_without_exception_and_metrics() -> None:
    client = FailingGetRedisClient()
    cache = RedisCache(_settings(), client=client)
    result = cache.get("key", "yellow_2025_v001", "run_1")
    assert result.status == "fallback"
    assert result.payload is None
    assert result.elapsed_ms >= 0.0
    snapshot = cache.snapshot()
    assert snapshot["cache_error"] == 1
    assert snapshot["cache_fallback"] == 1
    assert snapshot["cache_miss"] == 0
    assert snapshot["cache_hit"] == 0
    assert snapshot["redis_read_count"] == 1


def test_redis_write_error_is_non_blocking_and_counted() -> None:
    client = FailingSetRedisClient()
    cache = RedisCache(_settings(), client=client)
    key = "nyc-mob:yellow_2025_v001:run_1:overview:from=2025-01-01:to=2025-01-02"
    assert cache.set(key, "yellow_2025_v001", "run_1", _payload()) is False
    snapshot = cache.snapshot()
    assert snapshot["cache_error"] == 1
    assert snapshot["redis_write_count"] == 1
    assert snapshot["cache_fallback"] == 0


def test_redis_disabled_config_and_ping_close_behaviour() -> None:
    disabled = RedisCache(_settings(redis_url=""))
    assert disabled.enabled is False
    assert disabled.ping() is False
    disabled.close()

    client = FakeRedisClient()
    cache = RedisCache(_settings(), client=client)
    assert cache.ping() is True
    client.fail_ping = True
    assert cache.ping() is False
    assert cache.delete("absent") is False
    client.fail_delete = True
    assert cache.delete("absent") is False
    assert cache.snapshot()["cache_error"] == 1
    cache.close()
    assert client.closed is True
