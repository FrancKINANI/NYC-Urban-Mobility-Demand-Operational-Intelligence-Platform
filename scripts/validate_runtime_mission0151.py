#!/usr/bin/env python3
"""Validation runtime Missions 015.1 Lots B (Redis) et C (API) sur backend réel.

Démarre des serveurs uvicorn réels sur des ports loopback dédiés :
- serveur principal : MongoDB `nyc_mobility` + Redis réel + préfixe `nyc-mob` ;
- serveur MongoDB indisponible : URI injoignable (timeout court) ;
- serveur Redis indisponible : Redis injoignable (fallback MongoDB).

Produit `reports/evidence/mission015-1/redis-version-coherence.json` (7 scénarios)
et `reports/evidence/mission015-1/api-version-validation.json`.
N'utilise jamais FLUSHDB/FLUSHALL ; les invalidations sont ciblées SCAN+DEL.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import redis
from pymongo import MongoClient

from src.cache.maintenance import (
    forecast_cache_pattern,
    invalidate_forecast_cache,
)
from src.forecasting.publish import FORECAST_COLLECTION
from src.schemas.api import FORECAST_HISTORICAL_WARNING, OBSERVED_DEMAND_WARNING, ForecastRow

MONGO_URI = os.environ.get("NYC_MONGO_TEST_URI", "mongodb://127.0.0.1:27017")
REDIS_URI = os.environ.get("NYC_REDIS_URL", "redis://127.0.0.1:6379/0")
DATASET_VERSION = "yellow_2025_v001"
RUN_ID = "run_20261229T1842Z_m009_c"
PREFIX = "nyc-mob"
MAIN_PORT = 18081
BAD_MONGO_PORT = 18082
BAD_REDIS_PORT = 18083
EVIDENCE_DIR = ROOT / "reports" / "evidence" / "mission015-1"
PYTHON = str(ROOT / ".venv" / "bin" / "python")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_json(name: str, payload: dict[str, Any]) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_DIR / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True, default=str)
        + "\n",
        encoding="utf-8",
    )


def wait_port(port: int, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.15)
    raise RuntimeError(f"Serveur non démarré sur le port {port}")


def start_server(port: int, extra_env: dict[str, str] | None = None) -> subprocess.Popen:
    env = os.environ.copy()
    env.update(
        {
            "PYTHONPATH": str(ROOT),
            "NYC_MONGODB_URI": MONGO_URI,
            "NYC_MONGODB_DB": "nyc_mobility",
            "NYC_DATASET_VERSION": DATASET_VERSION,
            "NYC_REDIS_URL": REDIS_URI,
            "NYC_REDIS_KEY_PREFIX": PREFIX,
        }
    )
    if extra_env:
        env.update(extra_env)
    process = subprocess.Popen(
        [
            PYTHON,
            "-m",
            "uvicorn",
            "src.api.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    wait_port(port)
    return process


def get(port: int, path: str) -> dict[str, Any]:
    url = f"http://127.0.0.1:{port}{path}"
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            body = json.loads(response.read().decode("utf-8"))
            return {"status": response.status, "body": body, "url": path}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"raw": raw}
        return {"status": exc.code, "body": body, "url": path}


def business_rows(rows: list[dict]) -> list[dict]:
    return rows


def cache_keys(client: redis.Redis) -> list[str]:
    return sorted(str(key) for key in client.scan_iter(match=f"{PREFIX}:*"))


def raw_payload(client: redis.Redis, key: str) -> dict:
    value = client.get(key)
    return json.loads(value) if value else {}


def validate_redis_scenarios(client: redis.Redis, db: Any) -> dict[str, Any]:
    scenarios: list[dict[str, Any]] = []
    # Nettoyage initial ciblé (état de départ déterministe).
    initial_cleanup = invalidate_forecast_cache(
        client, prefix=PREFIX, dataset_version=DATASET_VERSION, run_id=RUN_ID
    )
    base = "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=161"

    # 1. Miss V2 (défaut sans model_version)
    first = get(MAIN_PORT, base)
    body = first["body"]
    keys_after_miss = cache_keys(client)
    v2_keys = [k for k in keys_after_miss if ":forecast:" in k]
    scenario1 = {
        "name": "1_miss_v2_default",
        "passed": first["status"] == 200
        and body["meta"]["cached"] is False
        and body["filters"]["model_version"] == "seasonal_blend_v2"
        and len(body["data"]) == 24
        and all(row["model_version"] == "seasonal_blend_v2" for row in body["data"])
        and len(v2_keys) == 1
        and "model_version=seasonal_blend_v2" in v2_keys[0]
        and body["data"][0]["model_version"] == "seasonal_blend_v2",
        "status": first["status"],
        "cached": body["meta"]["cached"],
        "resolved_model_version": body["filters"]["model_version"],
        "rows": len(body["data"]),
        "keys_after": keys_after_miss,
        "first_prediction": body["data"][0]["predicted_pickups"],
    }
    scenarios.append(scenario1)
    v2_key = v2_keys[0]
    ttl = client.ttl(v2_key)

    # 2. Lecture MongoDB lors du miss (comparaison réponse ↔ collection)
    mongo_docs = list(
        db[FORECAST_COLLECTION]
        .find(
            {
                "dataset_version": DATASET_VERSION,
                "run_id": RUN_ID,
                "model_version": "seasonal_blend_v2",
                "pickup_location_id": 161,
                "target_hour": {"$gte": "2025-11-01T00:00:00", "$lt": "2025-11-02T00:00:00"},
            },
            {"_id": 0, "target_hour": 1, "pickup_location_id": 1, "predicted_pickups": 1, "horizon_hour": 1},
        )
        .sort("target_hour", 1)
    )
    default_resolution_doc = db[FORECAST_COLLECTION].find_one(
        {"dataset_version": DATASET_VERSION, "run_id": RUN_ID},
        {"_id": 0, "model_version": 1},
        sort=[("forecast_timestamp", -1), ("model_version", -1)],
    )
    response_view = [
        {
            "target_hour": row["target_hour"],
            "pickup_location_id": row["pickup_location_id"],
            "predicted_pickups": row["predicted_pickups"],
            "horizon_hour": row["horizon_hour"],
        }
        for row in body["data"]
    ]
    scenario2 = {
        "name": "2_mongodb_read_on_miss",
        "passed": response_view == mongo_docs
        and len(mongo_docs) == 24
        and default_resolution_doc["model_version"] == "seasonal_blend_v2",
        "response_cached": body["meta"]["cached"],
        "mongodb_rows_matched": len(mongo_docs),
        "mongodb_collection": FORECAST_COLLECTION,
        "default_resolution_mongodb": default_resolution_doc["model_version"],
        "sample_mongodb": mongo_docs[0],
        "sample_response": response_view[0],
    }
    scenarios.append(scenario2)

    # 3. Hit V2
    second = get(MAIN_PORT, base)
    second_body = second["body"]
    scenario3 = {
        "name": "3_hit_v2",
        "passed": second["status"] == 200
        and second_body["meta"]["cached"] is True
        and second_body["data"] == body["data"]
        and second_body["filters"] == body["filters"],
        "cached": second_body["meta"]["cached"],
        "same_data_as_scenario_1": second_body["data"] == body["data"],
        "ttl_seconds_observed": ttl,
        "ttl_within_300s": 0 < ttl <= 300,
        "key": v2_key,
    }
    scenarios.append(scenario3)

    # 4. V1 explicite (distincte de V2)
    v1_url = base + "&model_version=seasonal_blend_v1"
    v1_first = get(MAIN_PORT, v1_url)
    v1_second = get(MAIN_PORT, v1_url)
    v1_body = v1_first["body"]
    keys_after_v1 = cache_keys(client)
    v1_keys = [k for k in keys_after_v1 if ":forecast:" in k and "seasonal_blend_v1" in k]
    scenario4 = {
        "name": "4_explicit_v1",
        "passed": v1_first["status"] == 200
        and v1_second["status"] == 200
        and v1_body["meta"]["cached"] is False
        and v1_second["body"]["meta"]["cached"] is True
        and v1_body["filters"]["model_version"] == "seasonal_blend_v1"
        and len(v1_body["data"]) == 24
        and all(row["model_version"] == "seasonal_blend_v1" for row in v1_body["data"])
        and v1_body["data"][0]["model_type"] == "seasonal_profile_blend"
        and v1_body["data"][0]["predicted_pickups"] != body["data"][0]["predicted_pickups"]
        and len(v1_keys) == 1,
        "status": v1_first["status"],
        "first_cached": v1_body["meta"]["cached"],
        "second_cached": v1_second["body"]["meta"]["cached"],
        "resolved_model_version": v1_body["filters"]["model_version"],
        "model_type": v1_body["data"][0]["model_type"],
        "first_prediction": v1_body["data"][0]["predicted_pickups"],
        "v2_first_prediction": body["data"][0]["predicted_pickups"],
        "keys": keys_after_v1,
    }
    scenarios.append(scenario4)
    v1_key = v1_keys[0]

    # 5. Invalidation ciblée (forecast dataset/run uniquement)
    overview_url = "/api/v1/analytics/overview?from=2025-11-01&to=2025-11-01"
    overview = get(MAIN_PORT, overview_url)
    overview_keys = [k for k in cache_keys(client) if ":overview:" in k]
    sentinel_key = f"{PREFIX}-sentinel-mission0151:guard"
    client.set(sentinel_key, "keep", ex=120)
    invalidation = invalidate_forecast_cache(
        client, prefix=PREFIX, dataset_version=DATASET_VERSION, run_id=RUN_ID
    )
    remaining_forecast = [
        k for k in cache_keys(client) if ":forecast:" in k and DATASET_VERSION in k and RUN_ID in k
    ]
    overview_still = [k for k in cache_keys(client) if ":overview:" in k]
    sentinel_still = client.get(sentinel_key) == "keep"
    scenario5 = {
        "name": "5_targeted_invalidation",
        "passed": overview["status"] == 200
        and len(overview_keys) == 1
        and invalidation["matched"] == 2
        and invalidation["remaining"] == 0
        and remaining_forecast == []
        and overview_still == overview_keys
        and sentinel_still,
        "pattern": invalidation["pattern"],
        "expected_pattern": forecast_cache_pattern(PREFIX, DATASET_VERSION, RUN_ID),
        "matched": invalidation["matched"],
        "remaining_forecast_keys": remaining_forecast,
        "overview_key_preserved": overview_still == overview_keys,
        "other_prefix_sentinel_preserved": sentinel_still,
        "operation": invalidation["operation"],
        "keys_before": keys_after_v1,
        "keys_after": cache_keys(client),
        "ttl_seconds_observed": ttl,
    }
    scenarios.append(scenario5)
    client.delete(sentinel_key)

    # 6. Relecture après invalidation (miss → MongoDB → hit)
    after_first = get(MAIN_PORT, base)
    after_second = get(MAIN_PORT, base)
    after_body = after_first["body"]
    recreated_keys = [k for k in cache_keys(client) if ":forecast:" in k]
    scenario6 = {
        "name": "6_reread_after_invalidation",
        "passed": after_first["status"] == 200
        and after_body["meta"]["cached"] is False
        and after_second["body"]["meta"]["cached"] is True
        and after_body["filters"]["model_version"] == "seasonal_blend_v2"
        and after_body["data"] == body["data"]
        and len(recreated_keys) == 1
        and "model_version=seasonal_blend_v2" in recreated_keys[0],
        "first_cached": after_body["meta"]["cached"],
        "second_cached": after_second["body"]["meta"]["cached"],
        "resolved_model_version": after_body["filters"]["model_version"],
        "same_data_as_scenario_1": after_body["data"] == body["data"],
        "keys_recreated": recreated_keys,
    }
    scenarios.append(scenario6)
    recreated_v2_key = recreated_keys[0]

    # 7. Isolation des clés V1/V2
    iso_v1_first = get(MAIN_PORT, v1_url)
    iso_v1_second = get(MAIN_PORT, v1_url)
    keys_iso = [k for k in cache_keys(client) if ":forecast:" in k]
    v2_payload = raw_payload(client, recreated_v2_key)
    v1_key_new = [k for k in keys_iso if "seasonal_blend_v1" in k]
    v1_payload = raw_payload(client, v1_key_new[0]) if v1_key_new else {}
    # Supprime uniquement la clé V1 explicite ; la clé V2 doit rester servie en hit.
    deleted_v1_only = bool(client.delete(v1_key_new[0])) if v1_key_new else False
    v2_still_exists = client.exists(recreated_v2_key) == 1
    v2_hit_after_v1_delete = get(MAIN_PORT, base)
    v1_after_delete = get(MAIN_PORT, v1_url)
    scenario7 = {
        "name": "7_key_isolation_v1_v2",
        "passed": iso_v1_first["status"] == 200
        and iso_v1_first["body"]["meta"]["cached"] is False
        and iso_v1_second["body"]["meta"]["cached"] is True
        and len(keys_iso) == 2
        and recreated_v2_key != v1_key_new[0]
        and "model_version=seasonal_blend_v2" in recreated_v2_key
        and "model_version=seasonal_blend_v1" in v1_key_new[0]
        and v2_payload.get("payload", {}).get("filters", {}).get("model_version")
        == "seasonal_blend_v2"
        and v1_payload.get("payload", {}).get("filters", {}).get("model_version")
        == "seasonal_blend_v1"
        and deleted_v1_only
        and v2_still_exists
        and v2_hit_after_v1_delete["body"]["meta"]["cached"] is True
        and v1_after_delete["body"]["meta"]["cached"] is False
        and v1_after_delete["body"]["filters"]["model_version"] == "seasonal_blend_v1",
        "keys": keys_iso,
        "v2_key": recreated_v2_key,
        "v1_key": v1_key_new[0] if v1_key_new else None,
        "v2_payload_filters": v2_payload.get("payload", {}).get("filters"),
        "v1_payload_filters": v1_payload.get("payload", {}).get("filters"),
        "v1_key_deleted_only": deleted_v1_only,
        "v2_key_still_present": v2_still_exists,
        "v2_hit_after_v1_key_delete": v2_hit_after_v1_delete["body"]["meta"]["cached"],
        "v1_miss_after_its_key_delete": v1_after_delete["body"]["meta"]["cached"],
    }
    scenarios.append(scenario7)

    # Relecture V1 recrée la clé V1 ; état final laissé avec V2+V1 en cache TTL 300 s.
    final_keys = cache_keys(client)
    return {
        "manifest_type": "redis_version_coherence_validation",
        "captured_at": utc_now(),
        "redis_url": REDIS_URI,
        "dataset_version": DATASET_VERSION,
        "run_id": RUN_ID,
        "prefix": PREFIX,
        "initial_targeted_cleanup": initial_cleanup,
        "cache_audit": {
            "pattern": "prefix:dataset_version:run_id:endpoint:params_triés",
            "forecast_key_includes_model_version": True,
            "ttl_seconds_configured": 300,
            "ttl_seconds_observed": ttl,
            "cache_aside": True,
            "default_resolution_before_key": True,
            "no_flush_commands_used": True,
            "invalidation_operation": "SCAN + DEL ciblé sur prefix:dataset:run:forecast:*",
            "collision_v1_v2_risk": "absent : model_version résolu inclus dans la clé",
        },
        "scenarios": scenarios,
        "all_passed": all(item["passed"] for item in scenarios),
        "final_keys": final_keys,
    }


def validate_api(db: Any) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    base = "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4"

    # 1. Sans model_version → V2
    default = get(MAIN_PORT, base)
    body = default["body"]
    expected_fields = list(ForecastRow.model_fields.keys())
    rows = body["data"]
    checks.append(
        {
            "name": "default_without_model_version_returns_v2",
            "passed": default["status"] == 200
            and body["filters"]["model_version"] == "seasonal_blend_v2"
            and len(rows) == 24
            and all(row["model_version"] == "seasonal_blend_v2" for row in rows)
            and all(row["model_type"] == "seasonal_two_lag_blend" for row in rows)
            and [row["horizon_hour"] for row in rows] == list(range(1, 25))
            and rows[0]["target_hour"] == "2025-11-01T00:00:00"
            and rows[-1]["target_hour"] == "2025-11-01T23:00:00"
            and all(row["forecast_origin"] == "2025-10-31T23:00:00" for row in rows)
            and all(row["dataset_version"] == DATASET_VERSION for row in rows)
            and all(row["run_id"] == RUN_ID for row in rows)
            and len({row["forecast_timestamp"] for row in rows}) == 1
            and all(row["generated_at"] for row in rows)
            and all(list(row.keys()) == expected_fields for row in rows),
            "resolved_model_version": body["filters"]["model_version"],
            "rows": len(rows),
            "forecast_timestamp": rows[0]["forecast_timestamp"],
            "meta_dataset_version": body["meta"]["dataset_version"],
            "meta_run_id": body["meta"]["run_id"],
            "row_fields": expected_fields,
        }
    )

    # 2. V2 explicite
    v2 = get(MAIN_PORT, base + "&model_version=seasonal_blend_v2")
    v2_body = v2["body"]
    checks.append(
        {
            "name": "explicit_v2_returns_v2",
            "passed": v2["status"] == 200
            and v2_body["filters"]["model_version"] == "seasonal_blend_v2"
            and v2_body["data"] == rows,
            "resolved_model_version": v2_body["filters"]["model_version"],
            "same_business_rows_as_default": v2_body["data"] == rows,
        }
    )

    # 3. V1 explicite préservée
    v1 = get(MAIN_PORT, base + "&model_version=seasonal_blend_v1")
    v1_body = v1["body"]
    checks.append(
        {
            "name": "explicit_v1_returns_preserved_v1",
            "passed": v1["status"] == 200
            and v1_body["filters"]["model_version"] == "seasonal_blend_v1"
            and len(v1_body["data"]) == 24
            and all(row["model_version"] == "seasonal_blend_v1" for row in v1_body["data"])
            and all(row["model_type"] == "seasonal_profile_blend" for row in v1_body["data"])
            and v1_body["data"][0]["predicted_pickups"] != rows[0]["predicted_pickups"]
            and v1_body["data"][0]["forecast_timestamp"] < rows[0]["forecast_timestamp"],
            "resolved_model_version": v1_body["filters"]["model_version"],
            "model_type": v1_body["data"][0]["model_type"],
            "forecast_timestamp": v1_body["data"][0]["forecast_timestamp"],
            "first_prediction_v1": v1_body["data"][0]["predicted_pickups"],
            "first_prediction_v2": rows[0]["predicted_pickups"],
        }
    )

    # 4. Filtres zone / dates / volume complet
    all_zones = get(
        MAIN_PORT,
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01",
    )
    all_rows = all_zones["body"]["data"]
    zone_ids = sorted({row["pickup_location_id"] for row in all_rows})
    two_days = get(
        MAIN_PORT,
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-02&model_version=seasonal_blend_v2",
    )
    checks.append(
        {
            "name": "filters_zone_and_dates",
            "passed": all_zones["status"] == 200
            and len(all_rows) == 6288
            and len(zone_ids) == 262
            and two_days["status"] == 200
            and len(two_days["body"]["data"]) == 6288
            and all(
                row["target_hour"].startswith("2025-11-01")
                for row in all_rows
            )
            and all(row["pickup_location_id"] == 4 for row in rows),
            "all_zones_rows": len(all_rows),
            "zones": len(zone_ids),
            "date_range_2025-11-01_2025-11-02_rows": len(two_days["body"]["data"]),
            "zone_filter_zone_4_rows": len(rows),
        }
    )

    # 5. Réponse vide (absence ≠ zéro)
    empty = get(
        MAIN_PORT,
        "/api/v1/analytics/forecast?from=2025-11-02&to=2025-11-02&zone_id=161",
    )
    empty_body = empty["body"]
    checks.append(
        {
            "name": "empty_period_returns_empty_not_zero",
            "passed": empty["status"] == 200
            and empty_body["data"] == []
            and empty_body["filters"]["model_version"] == "seasonal_blend_v2"
            and FORECAST_HISTORICAL_WARNING in empty_body["meta"]["warnings"],
            "status": empty["status"],
            "rows": len(empty_body["data"]),
            "resolved_model_version": empty_body["filters"]["model_version"],
        }
    )

    # 6. Paramètres invalides / inconnus
    invalid_version = get(MAIN_PORT, base + "&model_version=invalid!")
    unknown_version = get(MAIN_PORT, base + "&model_version=unknown_v9")
    invalid_period = get(
        MAIN_PORT,
        "/api/v1/analytics/forecast?from=2025-11-05&to=2025-11-01",
    )
    invalid_date = get(
        MAIN_PORT,
        "/api/v1/analytics/forecast?from=not-a-date&to=2025-11-01",
    )
    missing_param = get(
        MAIN_PORT,
        "/api/v1/analytics/forecast?from=2025-11-01",
    )
    unknown_zone = get(
        MAIN_PORT,
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=99999",
    )
    checks.append(
        {
            "name": "invalid_and_unknown_parameters",
            "passed": invalid_version["status"] == 400
            and invalid_version["body"]["error"]["code"] == "INVALID_PARAMETER"
            and unknown_version["status"] == 404
            and unknown_version["body"]["error"]["code"] == "FORECAST_NOT_FOUND"
            and invalid_period["status"] == 400
            and invalid_period["body"]["error"]["code"] == "INVALID_PARAMETER"
            and invalid_date["status"] == 400
            and invalid_date["body"]["error"]["code"] == "INVALID_PARAMETER"
            and missing_param["status"] == 400
            and missing_param["body"]["error"]["code"] == "INVALID_PARAMETER"
            and unknown_zone["status"] == 400
            and unknown_zone["body"]["error"]["code"] == "INVALID_PARAMETER",
            "note": (
                "zone_id=99999 hors borne 1..265 -> 400 INVALID_PARAMETER ; "
                "le cas zone valide absente du référentiel (404 ZONE_NOT_FOUND) est couvert "
                "par tests/integration/test_forecast_integration.py sur référentiel partiel."
            ),
            "details": {
                "invalid_model_version": {
                    "status": invalid_version["status"],
                    "code": invalid_version["body"].get("error", {}).get("code"),
                },
                "unknown_model_version": {
                    "status": unknown_version["status"],
                    "code": unknown_version["body"].get("error", {}).get("code"),
                },
                "invalid_period": {
                    "status": invalid_period["status"],
                    "code": invalid_period["body"].get("error", {}).get("code"),
                },
                "invalid_date": {
                    "status": invalid_date["status"],
                    "code": invalid_date["body"].get("error", {}).get("code"),
                },
                "missing_to": {
                    "status": missing_param["status"],
                    "code": missing_param["body"].get("error", {}).get("code"),
                },
                "unknown_zone": {
                    "status": unknown_zone["status"],
                    "code": unknown_zone["body"].get("error", {}).get("code"),
                },
            },
        }
    )

    # 7. MongoDB indisponible → 503 structuré
    mongo_down = get(
        BAD_MONGO_PORT,
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4",
    )
    health_down = get(BAD_MONGO_PORT, "/health")
    checks.append(
        {
            "name": "mongodb_unavailable_returns_503",
            "passed": mongo_down["status"] == 503
            and mongo_down["body"]["error"]["code"] == "MONGODB_UNAVAILABLE"
            and health_down["status"] == 503
            and health_down["body"]["error"]["code"] == "MONGODB_UNAVAILABLE",
            "forecast_status": mongo_down["status"],
            "forecast_code": mongo_down["body"].get("error", {}).get("code"),
            "health_status": health_down["status"],
            "server_mongo_uri": "mongodb://127.0.0.1:1",
        }
    )

    # 8. Redis indisponible → fallback MongoDB sans erreur
    redis_down_first = get(
        BAD_REDIS_PORT,
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4",
    )
    redis_down_second = get(
        BAD_REDIS_PORT,
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4",
    )
    redis_down_health = get(BAD_REDIS_PORT, "/health")
    checks.append(
        {
            "name": "redis_unavailable_falls_back_to_mongodb",
            "passed": redis_down_first["status"] == 200
            and redis_down_first["body"]["meta"]["cached"] is False
            and redis_down_second["status"] == 200
            and redis_down_second["body"]["meta"]["cached"] is False
            and redis_down_first["body"]["filters"]["model_version"] == "seasonal_blend_v2"
            and len(redis_down_first["body"]["data"]) == 24
            and redis_down_first["body"]["data"] == redis_down_second["body"]["data"]
            and redis_down_health["status"] == 200
            and redis_down_health["body"]["redis"] == "unavailable"
            and redis_down_health["body"]["mongodb"] == "ok",
            "first_cached": redis_down_first["body"]["meta"]["cached"],
            "second_cached": redis_down_second["body"]["meta"]["cached"],
            "rows": len(redis_down_first["body"]["data"]),
            "resolved_model_version": redis_down_first["body"]["filters"]["model_version"],
            "health": redis_down_health["body"],
            "server_redis_url": "redis://127.0.0.1:1/0",
        }
    )

    # 9. Provenance, distinction observations/prédictions, absence ≠ zéro
    demand = get(
        MAIN_PORT,
        "/api/v1/analytics/demand?from=2025-11-01&to=2025-11-01&zone_id=161&granularity=hour",
    )
    demand_rows = demand["body"]["data"]
    forecast_warnings = body["meta"]["warnings"]
    checks.append(
        {
            "name": "provenance_contract_and_observation_prediction_distinction",
            "passed": demand["status"] == 200
            and len(demand_rows) > 0
            and all("pickup_count" in row and "hour_start" in row for row in demand_rows)
            and all("predicted_pickups" in row and "pickup_count" not in row for row in rows)
            and FORECAST_HISTORICAL_WARNING in forecast_warnings
            and OBSERVED_DEMAND_WARNING in forecast_warnings
            and body["meta"]["dataset_version"] == DATASET_VERSION
            and body["meta"]["run_id"] == RUN_ID
            and all(
                isinstance(row["predicted_pickups"], (int, float))
                and row["predicted_pickups"] >= 0
                for row in rows
            )
            and all(
                row["forecast_origin"] == "2025-10-31T23:00:00"
                and row["target_hour"].startswith("2025-11-01")
                for row in rows
            ),
            "forecast_fields": expected_fields,
            "demand_fields": sorted(demand_rows[0].keys()),
            "forecast_warnings": forecast_warnings,
            "forecast_rows_count": len(rows),
            "demand_rows_count": len(demand_rows),
            "forecast_has_no_pickup_count": all("pickup_count" not in row for row in rows),
            "demand_has_observations": all("pickup_count" in row for row in demand_rows),
        }
    )

    # 10. Contrat inchangé (aucune modification des fichiers API/contrat)
    diff = subprocess.run(
        ["git", "diff", "--name-only", "--", "src/api", "src/schemas", "src/services"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    await_forecast_contract = {
        "forecast_row_fields_schema": expected_fields,
        "forecast_response_row_keys": list(rows[0].keys()),
        "api_contract_files_modified": [
            line for line in diff.stdout.splitlines() if line.strip()
        ],
    }
    checks.append(
        {
            "name": "api_contract_unchanged",
            "passed": list(rows[0].keys()) == expected_fields
            and await_forecast_contract["api_contract_files_modified"] == [],
            "details": await_forecast_contract,
        }
    )

    return {
        "manifest_type": "api_version_validation",
        "captured_at": utc_now(),
        "mongo_uri": MONGO_URI,
        "database": "nyc_mobility",
        "dataset_version": DATASET_VERSION,
        "run_id": RUN_ID,
        "checks": checks,
        "all_passed": all(item["passed"] for item in checks),
    }


def main() -> int:
    client_redis = redis.Redis.from_url(REDIS_URI, decode_responses=True, socket_timeout=5)
    assert client_redis.ping() is True
    mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    mongo.admin.command("ping")
    db = mongo["nyc_mobility"]
    servers: list[subprocess.Popen] = []
    try:
        servers.append(start_server(MAIN_PORT))
        servers.append(
            start_server(
                BAD_MONGO_PORT,
                {
                    "NYC_MONGODB_URI": "mongodb://127.0.0.1:1",
                    "NYC_MONGODB_TIMEOUT_MS": "300",
                },
            )
        )
        servers.append(
            start_server(
                BAD_REDIS_PORT,
                {
                    "NYC_REDIS_URL": "redis://127.0.0.1:1/0",
                    "NYC_REDIS_TIMEOUT_MS": "200",
                },
            )
        )
        redis_evidence = validate_redis_scenarios(client_redis, db)
        write_json("redis-version-coherence.json", redis_evidence)
        api_evidence = validate_api(db)
        write_json("api-version-validation.json", api_evidence)
        print(
            json.dumps(
                {
                    "redis_all_passed": redis_evidence["all_passed"],
                    "redis_scenarios": [
                        {"name": s["name"], "passed": s["passed"]}
                        for s in redis_evidence["scenarios"]
                    ],
                    "api_all_passed": api_evidence["all_passed"],
                    "api_checks": [
                        {"name": c["name"], "passed": c["passed"]}
                        for c in api_evidence["checks"]
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if (
            redis_evidence["all_passed"] and api_evidence["all_passed"]
        ) else 1
    finally:
        for server in servers:
            server.terminate()
        for server in servers:
            try:
                server.wait(timeout=5)
            except Exception:
                server.kill()
        client_redis.close()
        mongo.close()


if __name__ == "__main__":
    raise SystemExit(main())
