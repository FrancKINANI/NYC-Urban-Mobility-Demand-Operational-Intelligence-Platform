"""Tests d'intégration MongoDB/API sur une base de test isolée et éphémère.

Exécution opt-in (jamais contre la base analytique réelle) :

    NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest \
        tests/integration/test_mongodb_api_integration.py -q -m integration

La base créée s'appelle `nyc_mobility_it_<uuid>` sur MongoDB local ; elle est
supprimée en fin de module. La base `nyc_mobility` n'est jamais écrite ni lue.
"""
from __future__ import annotations

import os
import uuid

import pytest
import redis
from fastapi.testclient import TestClient
from pymongo import MongoClient

from src.api.app import create_app
from src.core.config import Settings

DATASET_VERSION = "yellow_test_v001"
MONGO_URI = os.environ.get("NYC_MONGO_TEST_URI", "mongodb://127.0.0.1:27017")
REDIS_URI = os.environ.get("NYC_REDIS_URL", "redis://127.0.0.1:6379/0")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("NYC_RUN_MONGO_INTEGRATION") != "1",
        reason="Tests d'intégration MongoDB désactivés (définir NYC_RUN_MONGO_INTEGRATION=1)",
    ),
]

ZONES = [
    {"_id": 1, "location_id": 1, "borough": "EWR", "zone": "Newark Airport", "service_zone": "EWR"},
    {"_id": 4, "location_id": 4, "borough": "Manhattan", "zone": "Alphabet City", "service_zone": "Yellow Zone"},
    {"_id": 10, "location_id": 10, "borough": "Queens", "zone": "Astoria", "service_zone": "Boro Zone"},
    {"_id": 161, "location_id": 161, "borough": "Manhattan", "zone": "Midtown Center", "service_zone": "Yellow Zone"},
]


def _seed(db) -> None:
    db.zones.insert_many(ZONES)
    db.pipeline_runs.insert_many([
        {
            "_id": "run_old", "run_id": "run_old", "dataset_version": DATASET_VERSION,
            "status": "SUCCEEDED", "started_at": "2026-01-01T00:00:00Z",
            "completed_at": "2026-01-01T00:01:00Z",
        },
        {
            "_id": "run_active", "run_id": "run_active", "dataset_version": DATASET_VERSION,
            "status": "SUCCEEDED", "started_at": "2026-01-02T00:00:00Z",
            "completed_at": "2026-01-02T00:02:00Z", "raw_rows": 100, "valid_rows": 100,
            "flagged_rows": 5, "rejected_rows": 0, "input_files": 1,
            "stage_metrics": {"huge": "x" * 10000},
        },
        {
            "_id": "run_failed", "run_id": "run_failed", "dataset_version": DATASET_VERSION,
            "status": "FAILED", "started_at": "2026-01-03T00:00:00Z",
        },
        {
            "_id": "run_other", "run_id": "run_other", "dataset_version": "other_v001",
            "status": "SUCCEEDED", "started_at": "2026-01-04T00:00:00Z",
        },
    ])
    db.demand_hourly_zone.create_index(
        [("dataset_version", 1), ("pickup_location_id", 1), ("hour_start", 1)], unique=True
    )
    db.demand_hourly_zone.create_index([("dataset_version", 1), ("hour_start", 1)])
    db.performance_hourly_zone.create_index(
        [("dataset_version", 1), ("pickup_location_id", 1), ("hour_start", 1)], unique=True
    )
    db.performance_hourly_zone.create_index([("dataset_version", 1), ("hour_start", 1)])
    db.od_flows.create_index(
        [
            ("dataset_version", 1), ("period_grain", 1), ("period_start", 1),
            ("pickup_location_id", 1), ("dropoff_location_id", 1),
        ],
        unique=True,
    )
    db.pipeline_runs.create_index([("status", 1), ("started_at", -1)])
    db.zones.create_index([("borough", 1)])

    def demand(dv, run_id, hour, zone, count):
        return {
            "_id": f"{dv}|{hour}|{zone}", "dataset_version": dv, "run_id": run_id,
            "hour_start": hour, "timezone": "America/New_York",
            "pickup_location_id": zone, "pickup_count": count,
        }

    db.demand_hourly_zone.insert_many([
        demand(DATASET_VERSION, "run_active", "2025-01-01T00:00:00", 4, 10),
        demand(DATASET_VERSION, "run_active", "2025-01-01T01:00:00", 161, 15),
        demand(DATASET_VERSION, "run_active", "2025-01-02T00:00:00", 4, 20),
        demand(DATASET_VERSION, "run_active", "2025-01-02T08:00:00", 4, 30),
        demand(DATASET_VERSION, "run_active", "2025-01-02T08:00:00", 161, 50),
        demand(DATASET_VERSION, "run_active", "2025-01-02T09:00:00", 10, 5),
        demand(DATASET_VERSION, "run_old", "2025-01-05T00:00:00", 4, 999),
        demand("other_v001", "run_other", "2025-01-02T00:00:00", 4, 888),
    ])

    def perf(dv, run_id, hour, zone, trip_count, dur, dist, speed_n, speed_sum, flagged):
        return {
            "_id": f"{dv}|{hour}|{zone}", "dataset_version": dv, "run_id": run_id,
            "hour_start": hour, "timezone": "America/New_York",
            "pickup_location_id": zone, "trip_count": trip_count,
            "sum_duration_min": dur, "mean_duration_min": dur / trip_count,
            "median_duration_min": None, "sum_distance_mi": dist,
            "mean_distance_mi": dist / trip_count,
            "speed_valid_count": speed_n, "sum_speed_mph": speed_sum,
            "mean_speed_mph": (speed_sum / speed_n) if speed_n else None,
            "flagged_count": flagged,
        }

    db.performance_hourly_zone.insert_many([
        perf(DATASET_VERSION, "run_active", "2025-01-02T00:00:00", 4, 20, 200.0, 40.0, 10, 120.0, 2),
        perf(DATASET_VERSION, "run_active", "2025-01-02T08:00:00", 4, 30, 450.0, 90.0, 30, 450.0, 3),
        perf(DATASET_VERSION, "run_active", "2025-01-02T08:00:00", 161, 50, 500.0, 80.0, 25, 150.0, 5),
        perf(DATASET_VERSION, "run_active", "2025-01-02T09:00:00", 10, 5, 60.0, 12.0, 0, 0.0, 0),
        perf(DATASET_VERSION, "run_old", "2025-01-05T00:00:00", 4, 999, 9999.0, 9999.0, 999, 9999.0, 999),
        perf("other_v001", "run_other", "2025-01-02T00:00:00", 4, 888, 8888.0, 8888.0, 888, 8888.0, 888),
    ])

    def od(dv, run_id, day, origin, dest, count):
        return {
            "_id": f"{dv}|{day}|{origin}|{dest}", "dataset_version": dv, "run_id": run_id,
            "period_start": day, "period_grain": "day", "timezone": "America/New_York",
            "pickup_location_id": origin, "dropoff_location_id": dest,
            "trip_count": count,
        }

    db.od_flows.insert_many([
        od(DATASET_VERSION, "run_active", "2025-01-02T00:00:00", 4, 10, 2),
        od(DATASET_VERSION, "run_active", "2025-01-02T00:00:00", 4, 161, 5),
        od(DATASET_VERSION, "run_active", "2025-01-02T00:00:00", 161, 4, 3),
        od(DATASET_VERSION, "run_active", "2025-01-02T00:00:00", 10, 4, 1),
        od(DATASET_VERSION, "run_old", "2025-01-05T00:00:00", 4, 161, 999),
        od("other_v001", "run_other", "2025-01-02T00:00:00", 4, 161, 888),
    ])


@pytest.fixture(scope="module")
def seeded_db():
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    db_name = f"nyc_mobility_it_{uuid.uuid4().hex[:10]}"
    assert db_name.startswith("nyc_mobility_it_")
    db = client[db_name]
    _seed(db)
    try:
        yield db_name
    finally:
        assert db_name.startswith("nyc_mobility_it_")
        client.drop_database(db_name)
        client.close()


@pytest.fixture(scope="module")
def settings(seeded_db):
    prefix = f"nyc-mob-it-{uuid.uuid4().hex[:10]}"
    resolved = Settings(
        mongo_uri=MONGO_URI,
        mongodb_db=seeded_db,
        dataset_version=DATASET_VERSION,
        mongo_timeout_ms=3000,
        redis_url=REDIS_URI,
        redis_key_prefix=prefix,
        redis_timeout_ms=300,
    )
    try:
        yield resolved
    finally:
        # Nettoyage strictement limité aux clés de ce préfixe de test (jamais FLUSHDB).
        try:
            client = redis.Redis.from_url(
                REDIS_URI,
                decode_responses=True,
                socket_connect_timeout=0.3,
                socket_timeout=0.3,
            )
            keys = list(client.scan_iter(match=f"{prefix}:*"))
            if keys:
                client.delete(*keys)
            client.close()
        except redis.RedisError:
            pass


@pytest.fixture(scope="module")
def api_client(settings):
    with TestClient(create_app(settings)) as client:
        yield client


def _stages(plan_node: dict) -> set[str]:
    stages: set[str] = set()
    if "stage" in plan_node:
        stages.add(plan_node["stage"])
    for key in ("inputStage", "winningPlan"):
        child = plan_node.get(key)
        if isinstance(child, dict):
            stages |= _stages(child)
    for key in ("inputStages", "shards"):
        children = plan_node.get(key) or []
        for child in children:
            if isinstance(child, dict):
                stages |= _stages(child)
    return stages


def test_health_connection_and_redis_status(api_client) -> None:
    response = api_client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["mongodb"] == "ok"
    assert body["redis"] in {"ok", "unavailable"}


def test_meta_runs_projection_excludes_internal_stage_metrics(api_client) -> None:
    response = api_client.get("/api/v1/meta/runs?limit=2")
    assert response.status_code == 200
    body = response.json()
    assert body["filters"] == {"limit": 2}
    assert [row["run_id"] for row in body["data"]] == ["run_other", "run_failed"]
    full = api_client.get("/api/v1/meta/runs?limit=10").json()
    active = next(row for row in full["data"] if row["run_id"] == "run_active")
    assert "stage_metrics" not in active
    assert "_id" not in active
    assert active["raw_rows"] == 100


def test_zones_reference_is_sorted_and_complete(api_client) -> None:
    response = api_client.get("/api/v1/zones")
    assert response.status_code == 200
    body = response.json()
    assert [zone["location_id"] for zone in body["data"]] == [1, 4, 10, 161]
    assert set(body["data"][0]) == {"location_id", "borough", "zone", "service_zone"}
    assert body["meta"]["warnings"]


def test_overview_uses_latest_succeeded_run_for_dataset_and_previous_period(api_client) -> None:
    response = api_client.get(
        "/api/v1/analytics/overview?from=2025-01-02&to=2025-01-02"
    )
    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["run_id"] == "run_active"
    assert body["meta"]["dataset_version"] == DATASET_VERSION
    assert body["meta"]["cached"] is False
    assert body["meta"]["data_period"] == {"from": "2025-01-02", "to": "2025-01-02"}
    row = body["data"][0]
    assert row["pickups_total"] == 105
    assert row["trips_total"] == 105
    assert row["mean_duration_min"] == pytest.approx(1210 / 105, abs=1e-6)
    assert row["mean_distance_mi"] == pytest.approx(222 / 105, abs=1e-6)
    assert row["mean_speed_mph"] == pytest.approx(720 / 65, abs=1e-6)
    assert row["median_duration_min"] is None
    assert row["speed_valid_count"] == 65
    assert row["flagged_count"] == 10
    comparison = row["comparison"]
    assert comparison["reference_period"] == {"from": "2025-01-01", "to": "2025-01-01"}
    assert comparison["previous_pickups"] == 25
    assert comparison["variation_pct"] == 320.0
    assert comparison["variation_pct_masked"] is False


def test_overview_borough_filter_and_no_mixing_with_other_runs(api_client) -> None:
    response = api_client.get(
        "/api/v1/analytics/overview?from=2025-01-02&to=2025-01-02&borough=MANHATTAN"
    )
    assert response.status_code == 200
    body = response.json()
    assert body["filters"] == {
        "from": "2025-01-02", "to": "2025-01-02", "borough": "manhattan"
    }
    assert body["data"][0]["pickups_total"] == 100


def test_other_dataset_version_resolves_own_active_run_without_mixing(seeded_db) -> None:
    """Un autre dataset_version résout son propre run et isole les lectures (R-034)."""
    other_settings = Settings(
        mongo_uri=MONGO_URI,
        mongodb_db=seeded_db,
        dataset_version="other_v001",
        mongo_timeout_ms=3000,
        redis_url="",
    )
    with TestClient(create_app(other_settings)) as client:
        overview = client.get(
            "/api/v1/analytics/overview?from=2025-01-02&to=2025-01-02"
        )
        assert overview.status_code == 200
        body = overview.json()
        assert body["meta"]["run_id"] == "run_other"
        assert body["meta"]["dataset_version"] == "other_v001"
        assert body["data"][0]["pickups_total"] == 888
        demand = client.get(
            "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
        )
        assert demand.status_code == 200
        demand_body = demand.json()
        assert demand_body["meta"]["run_id"] == "run_other"
        assert demand_body["data"][0]["pickup_count"] == 888
        # Les données du dataset actif (yellow_test_v001) ne fuient pas.
        assert all(row["pickup_count"] != 20 for row in demand_body["data"])


def test_demand_hourly_day_zone_borough_and_run_isolation(api_client) -> None:
    hourly = api_client.get(
        "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4"
    )
    assert hourly.status_code == 200
    body = hourly.json()
    assert body["meta"]["run_id"] == "run_active"
    assert body["data"] == [
        {"hour_start": "2025-01-02T00:00:00", "pickup_location_id": 4, "pickup_count": 20},
        {"hour_start": "2025-01-02T08:00:00", "pickup_location_id": 4, "pickup_count": 30},
    ]
    assert body["filters"]["zone_id"] == 4

    daily = api_client.get(
        "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=4&granularity=day"
    )
    assert daily.status_code == 200
    assert daily.json()["data"] == [
        {"day_start": "2025-01-02", "pickup_location_id": 4, "pickup_count": 50}
    ]

    borough = api_client.get(
        "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&borough=manhattan"
    )
    assert borough.status_code == 200
    pairs = [
        (row["hour_start"], row["pickup_location_id"], row["pickup_count"])
        for row in borough.json()["data"]
    ]
    assert pairs == [
        ("2025-01-02T00:00:00", 4, 20),
        ("2025-01-02T08:00:00", 4, 30),
        ("2025-01-02T08:00:00", 161, 50),
    ]

    empty = api_client.get(
        "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&borough=queens"
    )
    assert empty.status_code == 200
    assert empty.json()["data"] == [
        {"hour_start": "2025-01-02T09:00:00", "pickup_location_id": 10, "pickup_count": 5}
    ]


def test_performance_hourly_and_daily_recompute_means_without_averaging_means(api_client) -> None:
    daily = api_client.get(
        "/api/v1/analytics/performance"
        "?from=2025-01-02&to=2025-01-02&zone_id=4&granularity=day"
    )
    assert daily.status_code == 200
    row = daily.json()["data"][0]
    assert row["pickup_location_id"] == 4
    assert row["day_start"] == "2025-01-02"
    assert row["trip_count"] == 50
    assert row["sum_duration_min"] == 650.0
    assert row["mean_duration_min"] == 13.0
    assert row["sum_distance_mi"] == 130.0
    assert row["mean_distance_mi"] == 2.6
    assert row["speed_valid_count"] == 40
    assert row["sum_speed_mph"] == 570.0
    assert row["mean_speed_mph"] == 14.25
    assert row["median_duration_min"] is None
    assert row["flagged_count"] == 5

    hourly = api_client.get(
        "/api/v1/analytics/performance"
        "?from=2025-01-02&to=2025-01-02&zone_id=10&granularity=hour"
    )
    assert hourly.status_code == 200
    speed_null = hourly.json()["data"][0]
    assert speed_null["speed_valid_count"] == 0
    assert speed_null["mean_speed_mph"] is None
    assert speed_null["median_duration_min"] is None
    assert speed_null["hour_start"] == "2025-01-02T09:00:00"


def test_missing_data_is_returned_without_fabrication(api_client) -> None:
    demand = api_client.get(
        "/api/v1/analytics/demand?from=2025-03-01&to=2025-03-01&zone_id=4"
    )
    assert demand.status_code == 200
    assert demand.json()["data"] == []
    assert demand.json()["meta"]["run_id"] == "run_active"

    overview = api_client.get(
        "/api/v1/analytics/overview?from=2025-03-01&to=2025-03-01"
    )
    assert overview.status_code == 200
    row = overview.json()["data"][0]
    assert row["pickups_total"] == 0
    assert row["trips_total"] == 0
    assert row["mean_duration_min"] is None
    assert row["mean_distance_mi"] is None
    assert row["mean_speed_mph"] is None
    assert row["median_duration_min"] is None
    assert row["comparison"]["variation_pct"] is None
    assert row["comparison"]["mask_reason"] == "REFERENCE_ZERO"


def test_od_flows_filter_pagination_deterministic_sort_and_no_full_scan(api_client) -> None:
    page1 = api_client.get(
        "/api/v1/analytics/od-flows?from=2025-01-02&to=2025-01-02&limit=2&page=1"
    )
    assert page1.status_code == 200
    body = page1.json()
    assert body["meta"]["pagination"] == {
        "page": 1, "limit": 2, "total_items": 4, "total_pages": 2,
        "has_next": True, "has_previous": False,
    }
    assert [(r["pickup_location_id"], r["dropoff_location_id"], r["trip_count"])
            for r in body["data"]] == [(4, 10, 2), (4, 161, 5)]

    page2 = api_client.get(
        "/api/v1/analytics/od-flows?from=2025-01-02&to=2025-01-02&limit=2&page=2"
    )
    assert page2.status_code == 200
    assert page2.json()["meta"]["pagination"]["has_next"] is False
    assert page2.json()["meta"]["pagination"]["has_previous"] is True
    assert [(r["pickup_location_id"], r["dropoff_location_id"], r["trip_count"])
            for r in page2.json()["data"]] == [(10, 4, 1), (161, 4, 3)]

    filtered = api_client.get(
        "/api/v1/analytics/od-flows"
        "?from=2025-01-02&to=2025-01-02&origin_zone_id=4&dest_zone_id=161"
    )
    assert filtered.status_code == 200
    rows = filtered.json()["data"]
    assert len(rows) == 1
    assert rows[0]["trip_count"] == 5


def test_zone_not_found_missing_run_and_invalid_params_through_http(api_client, seeded_db) -> None:
    missing_zone = api_client.get(
        "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02&zone_id=200"
    )
    assert missing_zone.status_code == 404
    assert missing_zone.json()["error"]["code"] == "ZONE_NOT_FOUND"

    missing_origin = api_client.get(
        "/api/v1/analytics/od-flows?from=2025-01-02&to=2025-01-02&origin_zone_id=200"
    )
    assert missing_origin.status_code == 404
    assert missing_origin.json()["error"]["code"] == "ZONE_NOT_FOUND"

    invalid = api_client.get(
        "/api/v1/analytics/performance?from=2025-01-02&to=2025-01-02&granularity=week"
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "INVALID_PARAMETER"

    no_run_settings = Settings(
        mongo_uri=MONGO_URI,
        mongodb_db=seeded_db,
        dataset_version="dataset_without_run",
        mongo_timeout_ms=3000,
    )
    with TestClient(create_app(no_run_settings)) as client:
        response = client.get(
            "/api/v1/analytics/overview?from=2025-01-02&to=2025-01-02"
        )
        assert response.status_code == 404
        body = response.json()
        assert body["error"]["code"] == "NO_ACTIVE_RUN"
        assert body["error"]["details"] == {"dataset_version": "dataset_without_run"}


def test_representative_queries_use_existing_indexes(seeded_db) -> None:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        db = client[seeded_db]
        demand_explain = db.demand_hourly_zone.find({
            "dataset_version": DATASET_VERSION, "run_id": "run_active",
            "pickup_location_id": 4,
            "hour_start": {"$gte": "2025-01-02T00:00:00", "$lt": "2025-01-03T00:00:00"},
        }).sort([("hour_start", 1)]).explain()
        assert "IXSCAN" in _stages(
            demand_explain["queryPlanner"]["winningPlan"]
        )
        demand_stats = demand_explain["executionStats"]
        assert demand_stats["nReturned"] == 2
        assert demand_stats["totalDocsExamined"] <= 2

        od_explain = db.od_flows.find({
            "dataset_version": DATASET_VERSION, "run_id": "run_active",
            "period_grain": "day",
            "period_start": {"$gte": "2025-01-02T00:00:00", "$lt": "2025-01-03T00:00:00"},
        }).sort([
            ("period_start", 1), ("pickup_location_id", 1), ("dropoff_location_id", 1)
        ]).limit(2).explain()
        assert "IXSCAN" in _stages(od_explain["queryPlanner"]["winningPlan"])
        od_stats = od_explain["executionStats"]
        assert od_stats["nReturned"] == 2
        assert od_stats["totalDocsExamined"] <= 4
    finally:
        client.close()
