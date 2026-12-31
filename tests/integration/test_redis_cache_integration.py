"""Tests d'intégration Redis réel + MongoDB éphémère + API (opt-in).

Exécution :

    NYC_RUN_REDIS_INTEGRATION=1 .venv/bin/python -m pytest \
        tests/integration/test_redis_cache_integration.py -q -m integration

Redis réel local (`NYC_REDIS_URL`, défaut redis://127.0.0.1:6379/0) et MongoDB
local (`NYC_MONGO_TEST_URI`) sont requis. Chaque test utilise un préfixe Redis
unique supprimé clé par clé (`SCAN` + `DEL` limité au préfixe, jamais FLUSHDB)
et une base éphémère `nyc_mobility_it_redis_<uuid>` supprimée en fin de module.
La base analytique `nyc_mobility` n'est jamais lue ni modifiée.
"""
from __future__ import annotations

import json
import os
import time
import uuid

import pytest
import redis
from fastapi.testclient import TestClient
from pymongo import MongoClient

from src.api.app import create_app
from src.cache import build_cache_key
from src.core.config import Settings

MONGO_URI = os.environ.get("NYC_MONGO_TEST_URI", "mongodb://127.0.0.1:27017")
REDIS_URI = os.environ.get("NYC_REDIS_URL", "redis://127.0.0.1:6379/0")
DATASET_VERSION = "yellow_redis_it_v001"
OTHER_DATASET_VERSION = "other_redis_it_v001"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("NYC_RUN_REDIS_INTEGRATION") != "1",
        reason="Tests d'intégration Redis désactivés (définir NYC_RUN_REDIS_INTEGRATION=1)",
    ),
]

ZONES = [
    {"_id": 1, "location_id": 1, "borough": "EWR", "zone": "Newark Airport", "service_zone": "EWR"},
    {"_id": 4, "location_id": 4, "borough": "Manhattan", "zone": "Alphabet City", "service_zone": "Yellow Zone"},
    {"_id": 161, "location_id": 161, "borough": "Manhattan", "zone": "Midtown Center", "service_zone": "Yellow Zone"},
]


def _demand(dv: str, run_id: str, hour: str, zone: int, count: int) -> dict:
    return {
        "_id": f"{dv}|{hour}|{zone}",
        "dataset_version": dv,
        "run_id": run_id,
        "hour_start": hour,
        "timezone": "America/New_York",
        "pickup_location_id": zone,
        "pickup_count": count,
    }


def _perf(dv: str, run_id: str, hour: str, zone: int) -> dict:
    return {
        "_id": f"{dv}|{hour}|{zone}",
        "dataset_version": dv,
        "run_id": run_id,
        "hour_start": hour,
        "timezone": "America/New_York",
        "pickup_location_id": zone,
        "trip_count": 10,
        "sum_duration_min": 100.0,
        "mean_duration_min": 10.0,
        "median_duration_min": None,
        "sum_distance_mi": 20.0,
        "mean_distance_mi": 2.0,
        "speed_valid_count": 5,
        "sum_speed_mph": 50.0,
        "mean_speed_mph": 10.0,
        "flagged_count": 1,
    }


def _od(dv: str, run_id: str, day: str, origin: int, dest: int, count: int) -> dict:
    return {
        "_id": f"{dv}|{day}|{origin}|{dest}",
        "dataset_version": dv,
        "run_id": run_id,
        "period_start": day,
        "period_grain": "day",
        "timezone": "America/New_York",
        "pickup_location_id": origin,
        "dropoff_location_id": dest,
        "trip_count": count,
    }


def _seed(db) -> None:
    db.zones.insert_many(ZONES)
    db.pipeline_runs.insert_many(
        [
            {
                "_id": "run_active",
                "run_id": "run_active",
                "dataset_version": DATASET_VERSION,
                "status": "SUCCEEDED",
                "started_at": "2026-01-02T00:00:00Z",
                "completed_at": "2026-01-02T00:01:00Z",
            },
            {
                "_id": "run_other",
                "run_id": "run_other",
                "dataset_version": OTHER_DATASET_VERSION,
                "status": "SUCCEEDED",
                "started_at": "2026-01-01T00:00:00Z",
                "completed_at": "2026-01-01T00:01:00Z",
            },
        ]
    )
    db.demand_hourly_zone.insert_many(
        [
            _demand(DATASET_VERSION, "run_active", "2025-01-02T08:00:00", 4, 10),
            _demand(DATASET_VERSION, "run_active", "2025-01-02T09:00:00", 161, 20),
            _demand(OTHER_DATASET_VERSION, "run_other", "2025-01-02T08:00:00", 4, 99),
        ]
    )
    db.performance_hourly_zone.insert_many(
        [
            _perf(DATASET_VERSION, "run_active", "2025-01-02T08:00:00", 4),
            _perf(OTHER_DATASET_VERSION, "run_other", "2025-01-02T08:00:00", 4),
        ]
    )
    db.od_flows.insert_many(
        [
            _od(DATASET_VERSION, "run_active", "2025-01-02T00:00:00", 4, 161, 5),
            _od(OTHER_DATASET_VERSION, "run_other", "2025-01-02T00:00:00", 4, 161, 88),
        ]
    )


@pytest.fixture(scope="module")
def seeded_db():
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    db_name = f"nyc_mobility_it_redis_{uuid.uuid4().hex[:10]}"
    assert db_name.startswith("nyc_mobility_it_redis_")
    _seed(client[db_name])
    try:
        yield db_name
    finally:
        assert db_name.startswith("nyc_mobility_it_redis_")
        client.drop_database(db_name)
        client.close()


@pytest.fixture(scope="module")
def redis_client():
    client = redis.Redis.from_url(
        REDIS_URI,
        decode_responses=True,
        socket_connect_timeout=1.0,
        socket_timeout=1.0,
    )
    try:
        assert client.ping() is True, f"Redis réel requis sur {REDIS_URI}"
    except redis.RedisError as exc:
        client.close()
        pytest.fail(f"Redis réel requis sur {REDIS_URI}: {type(exc).__name__}")
    try:
        yield client
    finally:
        client.close()


@pytest.fixture()
def redis_prefix(redis_client):
    prefix = f"nyc-mob-it-redis-{uuid.uuid4().hex[:10]}"
    try:
        yield prefix
    finally:
        keys = list(redis_client.scan_iter(match=f"{prefix}:*"))
        if keys:
            redis_client.delete(*keys)


def _settings(db_name: str, prefix: str, **overrides) -> Settings:
    values = {
        "mongo_uri": MONGO_URI,
        "mongodb_db": db_name,
        "dataset_version": DATASET_VERSION,
        "mongo_timeout_ms": 3000,
        "redis_url": REDIS_URI,
        "redis_cache_ttl_seconds": 300,
        "redis_timeout_ms": 500,
        "redis_key_prefix": prefix,
    }
    values.update(overrides)
    return Settings(**values)


def _business(body: dict) -> dict:
    meta = dict(body["meta"])
    meta.pop("cached")
    meta.pop("generated_at")
    return {"meta": meta, "filters": body["filters"], "data": body["data"]}


def test_all_cached_endpoints_miss_then_hit_with_real_redis_and_mongo(
    seeded_db, redis_prefix, redis_client
) -> None:
    settings = _settings(seeded_db, redis_prefix)
    urls = [
        "/api/v1/analytics/overview?from=2025-01-02&to=2025-01-02",
        "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4",
        "/api/v1/analytics/performance?from=2025-01-02&to=2025-01-02&zone_id=4",
        "/api/v1/analytics/od-flows?from=2025-01-02&to=2025-01-02&limit=2&page=1",
    ]
    app = create_app(settings)
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["redis"] == "ok"
        for url in urls:
            first = client.get(url)
            assert first.status_code == 200, (url, first.text)
            miss = first.json()
            assert miss["meta"]["cached"] is False
            second = client.get(url)
            assert second.status_code == 200, (url, second.text)
            hit = second.json()
            assert hit["meta"]["cached"] is True
            assert _business(miss) == _business(hit)
        snapshot = app.state.cache.snapshot()
        assert snapshot["cache_miss"] == 4
        assert snapshot["cache_hit"] == 4
        assert snapshot["cache_error"] == 0
        assert snapshot["redis_write_count"] == 4

    keys = list(redis_client.scan_iter(match=f"{redis_prefix}:*"))
    assert len(keys) == 4
    for key in keys:
        assert key.startswith(f"{redis_prefix}:{DATASET_VERSION}:run_active:")
        ttl = redis_client.ttl(key)
        assert 0 < ttl <= 300
        record = json.loads(redis_client.get(key))
        assert record["payload"]["meta"]["cached"] is False
    demand_key = build_cache_key(
        redis_prefix,
        DATASET_VERSION,
        "run_active",
        "demand",
        {
            "from": "2025-01-02",
            "to": "2025-01-02",
            "granularity": "hour",
            "zone_id": 4,
        },
    )
    assert redis_client.exists(demand_key) == 1


def test_different_parameters_and_other_dataset_are_misses(
    seeded_db, redis_prefix, redis_client
) -> None:
    settings = _settings(seeded_db, redis_prefix)
    app = create_app(settings)
    with TestClient(app) as client:
        zone4 = client.get(
            "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
        ).json()
        assert zone4["meta"]["cached"] is False
        assert zone4["data"][0]["pickup_count"] == 10

        zone161 = client.get(
            "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=161"
        ).json()
        assert zone161["meta"]["cached"] is False
        assert zone161["data"][0]["pickup_count"] == 20
        snapshot = app.state.cache.snapshot()
        assert snapshot["cache_miss"] == 2
        assert snapshot["cache_hit"] == 0

    other_settings = _settings(
        seeded_db, redis_prefix, dataset_version=OTHER_DATASET_VERSION
    )
    with TestClient(create_app(other_settings)) as client:
        first = client.get(
            "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
        ).json()
        assert first["meta"]["cached"] is False
        assert first["meta"]["dataset_version"] == OTHER_DATASET_VERSION
        assert first["meta"]["run_id"] == "run_other"
        assert first["data"][0]["pickup_count"] == 99
        second = client.get(
            "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
        ).json()
        assert second["meta"]["cached"] is True
        assert _business(first) == _business(second)

    keys = list(redis_client.scan_iter(match=f"{redis_prefix}:*"))
    assert len(keys) == 3
    assert any(f":{OTHER_DATASET_VERSION}:run_other:" in key for key in keys)


def test_new_active_run_creates_new_keys_and_misses(
    seeded_db, redis_prefix, redis_client
) -> None:
    settings = _settings(seeded_db, redis_prefix)
    mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    db = mongo[seeded_db]
    try:
        app = create_app(settings)
        with TestClient(app) as client:
            old = client.get(
                "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
            ).json()
            assert old["meta"]["cached"] is False
            assert old["meta"]["run_id"] == "run_active"
            assert old["data"][0]["pickup_count"] == 10

            db.pipeline_runs.insert_one(
                {
                    "_id": "run_new",
                    "run_id": "run_new",
                    "dataset_version": DATASET_VERSION,
                    "status": "SUCCEEDED",
                    "started_at": "2026-01-03T00:00:00Z",
                    "completed_at": "2026-01-03T00:01:00Z",
                }
            )
            db.demand_hourly_zone.insert_one(
                _demand(DATASET_VERSION, "run_new", "2025-01-02T10:00:00", 4, 77)
            )
            new_first = client.get(
                "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
            ).json()
            assert new_first["meta"]["cached"] is False
            assert new_first["meta"]["run_id"] == "run_new"
            assert new_first["data"][0]["pickup_count"] == 77
            new_second = client.get(
                "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
            ).json()
            assert new_second["meta"]["cached"] is True
            assert _business(new_first) == _business(new_second)

            old_key = build_cache_key(
                redis_prefix,
                DATASET_VERSION,
                "run_active",
                "demand",
                {
                    "from": "2025-01-02",
                    "to": "2025-01-02",
                    "granularity": "hour",
                    "zone_id": 4,
                },
            )
            new_key = build_cache_key(
                redis_prefix,
                DATASET_VERSION,
                "run_new",
                "demand",
                {
                    "from": "2025-01-02",
                    "to": "2025-01-02",
                    "granularity": "hour",
                    "zone_id": 4,
                },
            )
            assert redis_client.exists(old_key) == 1
            assert redis_client.exists(new_key) == 1
            assert old_key != new_key
    finally:
        db.pipeline_runs.delete_one({"_id": "run_new"})
        db.demand_hourly_zone.delete_many({"run_id": "run_new"})
        mongo.close()


def test_ttl_expiration_on_real_redis(seeded_db, redis_prefix, redis_client) -> None:
    settings = _settings(seeded_db, redis_prefix, redis_cache_ttl_seconds=2)
    url = "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
    key = build_cache_key(
        redis_prefix,
        DATASET_VERSION,
        "run_active",
        "demand",
        {
            "from": "2025-01-02",
            "to": "2025-01-02",
            "granularity": "hour",
            "zone_id": 4,
        },
    )
    app = create_app(settings)
    with TestClient(app) as client:
        first = client.get(url).json()
        assert first["meta"]["cached"] is False
        assert 0 < redis_client.ttl(key) <= 2
        hit = client.get(url).json()
        assert hit["meta"]["cached"] is True

        time.sleep(2.3)
        expired = client.get(url)
        assert expired.status_code == 200
        expired_body = expired.json()
        assert expired_body["meta"]["cached"] is False
        assert _business(expired_body) == _business(first)
        again = client.get(url).json()
        assert again["meta"]["cached"] is True
        snapshot = app.state.cache.snapshot()
        assert snapshot["cache_miss"] == 2
        assert snapshot["cache_hit"] == 2


def test_corrupted_entry_is_recovered_and_replaced(
    seeded_db, redis_prefix, redis_client
) -> None:
    settings = _settings(seeded_db, redis_prefix)
    url = "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
    key = build_cache_key(
        redis_prefix,
        DATASET_VERSION,
        "run_active",
        "demand",
        {
            "from": "2025-01-02",
            "to": "2025-01-02",
            "granularity": "hour",
            "zone_id": 4,
        },
    )
    app = create_app(settings)
    with TestClient(app) as client:
        first = client.get(url).json()
        assert first["meta"]["cached"] is False
        redis_client.set(key, "{not-json", ex=300)

        recovered_response = client.get(url)
        assert recovered_response.status_code == 200
        recovered = recovered_response.json()
        assert recovered["meta"]["cached"] is False
        assert _business(recovered) == _business(first)
        replacement = json.loads(redis_client.get(key))
        assert replacement["dataset_version"] == DATASET_VERSION
        assert replacement["run_id"] == "run_active"
        assert replacement["payload"]["data"][0]["pickup_count"] == 10
        assert replacement["payload"]["meta"]["cached"] is False
        assert redis_client.ttl(key) > 0

        hit = client.get(url).json()
        assert hit["meta"]["cached"] is True
        snapshot = app.state.cache.snapshot()
        assert snapshot["cache_error"] == 1
        assert snapshot["cache_miss"] == 2
        assert snapshot["cache_hit"] == 1


def test_redis_unavailable_falls_back_then_recovers(
    seeded_db, redis_prefix, redis_client
) -> None:
    url = "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
    fallback_settings = _settings(
        seeded_db,
        redis_prefix,
        redis_url="redis://127.0.0.1:1",
        redis_timeout_ms=100,
    )
    fallback_app = create_app(fallback_settings)
    with TestClient(fallback_app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["redis"] == "unavailable"
        response = client.get(url)
        assert response.status_code == 200
        fallback = response.json()
        assert fallback["meta"]["cached"] is False
        assert fallback["data"][0]["pickup_count"] == 10
        snapshot = fallback_app.state.cache.snapshot()
        assert snapshot["cache_error"] == 1
        assert snapshot["cache_fallback"] == 1
        assert snapshot["redis_write_count"] == 0
    assert list(redis_client.scan_iter(match=f"{redis_prefix}:*")) == []

    recovered_settings = _settings(seeded_db, redis_prefix)
    recovered_app = create_app(recovered_settings)
    with TestClient(recovered_app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["redis"] == "ok"
        first = client.get(url).json()
        assert first["meta"]["cached"] is False
        assert _business(first) == _business(fallback)
        second = client.get(url).json()
        assert second["meta"]["cached"] is True
        assert _business(second) == _business(fallback)
        snapshot = recovered_app.state.cache.snapshot()
        assert snapshot["cache_miss"] == 1
        assert snapshot["cache_hit"] == 1
