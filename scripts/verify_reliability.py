#!/usr/bin/env python3
"""Scénarios réels de fiabilité, cache et sauvegarde/restauration (Mission 014.1).

Chaque scénario est reproductible, non destructif et consigné avec attendu,
observé et verdict PASS/FAIL dans `reports/evidence/mission014-1/reliability-scenarios.json`.

- aucune base existante n'est supprimée (seules les bases temporaires
  `nyc_mobility_it_rel_*` et `nyc_mobility_restore_test_*` créées par ce script
  sont supprimées) ;
- aucun service partagé (MongoDB/Redis) n'est arrêté ou redémarré ;
- Redis est utilisé avec un préfixe unique supprimé par SCAN/DEL ciblé ;
- la base `nyc_mobility` n'est lue qu'en lecture seule (scénarios 1 et 4) et
  sauvegardée sans modification (scénario 5).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from api_process import ApiProcess  # noqa: E402
from seed_e2e_fixture import drop_fixture, seed_fixture  # noqa: E402

MONGO_URI = os.environ.get("NYC_MONGO_URI", "mongodb://127.0.0.1:27017")
REDIS_URI = os.environ.get("NYC_REDIS_URL", "redis://127.0.0.1:6379/0")
REAL_DB = os.environ.get("NYC_MONGODB_DB", "nyc_mobility")
DATASET_VERSION = os.environ.get("NYC_DATASET_VERSION", "yellow_2025_v001")
FALLBACK_REDIS_URI = "redis://127.0.0.1:1"
FALLBACK_MONGO_URI = "mongodb://127.0.0.1:1"
MONGO_CONTAINER = os.environ.get("NYC_MONGO_CONTAINER", "nyc-mobility-mongodb")
DEFAULT_OUTPUT = ROOT / "reports" / "evidence" / "mission014-1" / "reliability-scenarios.json"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _business(body: dict) -> dict:
    meta = dict(body.get("meta", {}))
    meta.pop("cached", None)
    meta.pop("generated_at", None)
    return {"meta": meta, "filters": body.get("filters"), "data": body.get("data")}


def _business_sha256(body: dict) -> str:
    canonical = json.dumps(_business(body), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _clear_prefix(redis_client, prefix: str) -> int:
    keys = list(redis_client.scan_iter(match=f"{prefix}:*"))
    if keys:
        redis_client.delete(*keys)
    return len(keys)


def _scenario(
    scenario_id: str,
    title: str,
    expected: str,
    observed: str,
    passed: bool,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": scenario_id,
        "title": title,
        "expected": expected,
        "observed": observed,
        "verdict": "PASS" if passed else "FAIL",
        "details": details or {},
    }


def scenario_redis_unavailable_and_recovery(workdir: Path) -> list[dict[str, Any]]:
    import httpx
    import redis

    results: list[dict[str, Any]] = []
    overview_url = "/api/v1/analytics/overview?from=2025-01-01&to=2025-01-07"
    forecast_url = "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=161"

    # 1. Redis injoignable (port 1), MongoDB réel en lecture seule.
    bad_redis = ApiProcess(
        "redis_unavailable",
        workdir,
        mongodb_db=REAL_DB,
        dataset_version=DATASET_VERSION,
        redis_url=FALLBACK_REDIS_URI,
        redis_timeout_ms=200,
        redis_key_prefix=f"nyc-mob-rel-{uuid.uuid4().hex[:10]}",
    )
    observed: dict[str, Any] = {}
    logs = ""
    try:
        bad_redis.start()
        with httpx.Client(timeout=30.0) as client:
            health = client.get(f"{bad_redis.base_url}/health")
            overview = client.get(f"{bad_redis.base_url}{overview_url}")
            forecast = client.get(f"{bad_redis.base_url}{forecast_url}")
        observed = {
            "health_status": health.status_code,
            "health": health.json(),
            "overview_status": overview.status_code,
            "overview_cached": overview.json()["meta"]["cached"],
            "overview_rows": overview.json()["data"][0]["pickups_total"],
            "forecast_status": forecast.status_code,
            "forecast_cached": forecast.json()["meta"]["cached"],
            "forecast_rows": len(forecast.json()["data"]),
            "business_sha256_overview": _business_sha256(overview.json()),
            "business_sha256_forecast": _business_sha256(forecast.json()),
        }
        logs = bad_redis.logs()
    finally:
        bad_redis.stop()
    secrets_absent = not any(
        token in logs for token in ("redis://", "127.0.0.1:1", "mongodb://", "password")
    )
    passed_unavailable = (
        observed["health_status"] == 200
        and observed["health"]["status"] == "ok"
        and observed["health"]["mongodb"] == "ok"
        and observed["health"]["redis"] == "unavailable"
        and observed["overview_status"] == 200
        and observed["overview_cached"] is False
        and observed["overview_rows"] > 0
        and observed["forecast_status"] == 200
        and observed["forecast_cached"] is False
        and observed["forecast_rows"] == 24
        and secrets_absent
    )
    results.append(
        _scenario(
            "R-018-a",
            "Redis indisponible — API réelle, MongoDB réel en lecture seule",
            "/health 200 redis=unavailable mongodb=ok ; overview/forecast 200 cached=false ; logs sans secret",
            f"health={observed.get('health')} overview={observed.get('overview_status')} "
            f"cached={observed.get('overview_cached')} forecast={observed.get('forecast_status')} "
            f"forecast_rows={observed.get('forecast_rows')} logs_sans_secret={secrets_absent}",
            passed_unavailable,
            {**observed, "logs_excerpt": logs[-1200:]},
        )
    )

    # 2. Redis réel rétabli : miss puis hit, charge utile identique à la baseline.
    prefix = f"nyc-mob-rel-{uuid.uuid4().hex[:10]}"
    good_redis = ApiProcess(
        "redis_recovered",
        workdir,
        mongodb_db=REAL_DB,
        dataset_version=DATASET_VERSION,
        redis_url=REDIS_URI,
        redis_timeout_ms=300,
        redis_key_prefix=prefix,
    )
    redis_client = redis.Redis.from_url(REDIS_URI, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)
    recovery: dict[str, Any] = {}
    try:
        good_redis.start()
        with httpx.Client(timeout=30.0) as client:
            ov_first = client.get(f"{good_redis.base_url}{overview_url}")
            ov_second = client.get(f"{good_redis.base_url}{overview_url}")
            fc_first = client.get(f"{good_redis.base_url}{forecast_url}")
            fc_second = client.get(f"{good_redis.base_url}{forecast_url}")
        recovery = {
            "overview_first_cached": ov_first.json()["meta"]["cached"],
            "overview_second_cached": ov_second.json()["meta"]["cached"],
            "forecast_first_cached": fc_first.json()["meta"]["cached"],
            "forecast_second_cached": fc_second.json()["meta"]["cached"],
            "overview_business_identical_to_unavailable": (
                _business_sha256(ov_first.json()) == observed["business_sha256_overview"]
            ),
            "forecast_business_identical_to_unavailable": (
                _business_sha256(fc_first.json()) == observed["business_sha256_forecast"]
            ),
            "redis_keys_created": len(list(redis_client.scan_iter(match=f"{prefix}:*"))),
        }
    finally:
        good_redis.stop()
        cleanup_count = _clear_prefix(redis_client, prefix)
        redis_client.close()
    recovery["redis_keys_cleaned"] = cleanup_count
    passed_recovery = (
        recovery["overview_first_cached"] is False
        and recovery["overview_second_cached"] is True
        and recovery["forecast_first_cached"] is False
        and recovery["forecast_second_cached"] is True
        and recovery["overview_business_identical_to_unavailable"]
        and recovery["forecast_business_identical_to_unavailable"]
        and recovery["redis_keys_created"] > 0
        and recovery["redis_keys_cleaned"] == recovery["redis_keys_created"]
    )
    results.append(
        _scenario(
            "R-018-b",
            "Redis réel rétabli — API enfant redémarrée, miss puis hit",
            "1er appel cached=false, 2e cached=true ; réponse métier identique au mode dégradé ; clés nettoyées",
            json.dumps(recovery, ensure_ascii=False),
            passed_recovery,
            recovery,
        )
    )
    results.append(
        _scenario(
            "R-018-c",
            "Reprise après indisponibilité sans redémarrage des services partagés",
            "Aucun arrêt/redémarrage de MongoDB ou Redis partagé nécessaire ; reprise API via URL Redis alternative puis réelle",
            "Scénarios R-018-a (Redis injoignable) et R-018-b (Redis réel) exécutés sur deux processus API enfants ; "
            "conteneurs partagés non arrêtés (décision du plan Mission 014.1).",
            passed_unavailable and passed_recovery,
            {"shared_services_restarted": False, "shared_services_stopped": False},
        )
    )
    return results


def scenario_mongodb_unavailable(workdir: Path) -> dict[str, Any]:
    import httpx

    api = ApiProcess(
        "mongo_unavailable",
        workdir,
        mongo_uri=FALLBACK_MONGO_URI,
        mongodb_db=REAL_DB,
        dataset_version=DATASET_VERSION,
        mongo_timeout_ms=200,
        redis_url="",
        redis_key_prefix=f"nyc-mob-rel-{uuid.uuid4().hex[:10]}",
    )
    observed: dict[str, Any] = {}
    try:
        api.start()
        urls = {
            "health": "/health",
            "overview": "/api/v1/analytics/overview?from=2025-01-01&to=2025-01-07",
            "demand": "/api/v1/analytics/demand?from=2025-01-01&to=2025-01-01",
            "forecast": "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=161",
        }
        with httpx.Client(timeout=10.0) as client:
            for name, path in urls.items():
                response = client.get(f"{api.base_url}{path}")
                try:
                    body = response.json()
                except Exception:
                    body = {}
                observed[name] = {
                    "status": response.status_code,
                    "code": body.get("error", {}).get("code"),
                    "has_data_field": "data" in body,
                }
        logs = api.logs()
    finally:
        api.stop()
    passed = (
        all(entry["status"] == 503 for entry in observed.values())
        and all(entry["code"] == "MONGODB_UNAVAILABLE" for entry in observed.values())
        and all(entry["has_data_field"] is False for entry in observed.values())
        and "mongodb://" not in logs
    )
    return _scenario(
        "R-017",
        "MongoDB indisponible — API enfant réelle",
        "health et endpoints analytiques/forecast en 503 MONGODB_UNAVAILABLE structuré, jamais data: [] ; logs sans URI",
        json.dumps(observed, ensure_ascii=False),
        passed,
        {**observed, "logs_excerpt": logs[-1200:]},
    )


def scenario_cache_and_versions(client, workdir: Path) -> dict[str, Any]:
    import httpx
    import redis

    db_name = f"nyc_mobility_it_rel_{uuid.uuid4().hex[:10]}"
    prefix = f"nyc-mob-rel-{uuid.uuid4().hex[:10]}"
    db = client[db_name]
    seed_info = seed_fixture(db, extra_forecast_model=True)
    redis_client = redis.Redis.from_url(REDIS_URI, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)
    observed: dict[str, Any] = {}
    try:
        api = ApiProcess(
            "cache_versions",
            workdir,
            mongodb_db=db_name,
            dataset_version=seed_info["dataset_version"],
            redis_url=REDIS_URI,
            redis_cache_ttl_seconds=2,
            redis_timeout_ms=300,
            redis_key_prefix=prefix,
        )
        try:
            api.start()
            overview_url = "/api/v1/analytics/overview?from=2025-01-02&to=2025-01-02"
            v1_url = (
                "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01"
                "&zone_id=161&model_version=seasonal_blend_v1"
            )
            v2_url = (
                "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01"
                "&zone_id=161&model_version=seasonal_blend_v2"
            )
            with httpx.Client(timeout=10.0) as http:
                first = http.get(f"{api.base_url}{overview_url}")
                keys = [key for key in redis_client.scan_iter(match=f"{prefix}:*") if ":overview:" in key]
                if not keys:
                    raise RuntimeError("Aucune clé overview créée")
                key = keys[0]
                redis_client.set(key, "{ceci-nest-pas-du-json", keepttl=True)
                recovered = http.get(f"{api.base_url}{overview_url}")
                hit = http.get(f"{api.base_url}{overview_url}")
                ttl_after_recovery = redis_client.ttl(key)
                # Isolation de deux versions de modèle : clés et réponses distinctes.
                v1_first = http.get(f"{api.base_url}{v1_url}")
                v2_first = http.get(f"{api.base_url}{v2_url}")
                v1_hit = http.get(f"{api.base_url}{v1_url}")
                v2_hit = http.get(f"{api.base_url}{v2_url}")
                latest = http.get(
                    f"{api.base_url}/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=161"
                )
                all_keys = sorted(redis_client.scan_iter(match=f"{prefix}:*"))
                time.sleep(2.3)
                expired = http.get(f"{api.base_url}{overview_url}")
            obs = {
                "first_cached": first.json()["meta"]["cached"],
                "corrupted_entry_status": recovered.status_code,
                "recovered_cached": recovered.json()["meta"]["cached"],
                "recovered_business_matches_first": (
                    _business_sha256(first.json()) == _business_sha256(recovered.json())
                ),
                "hit_after_recovery_cached": hit.json()["meta"]["cached"],
                "ttl_seconds_observed": ttl_after_recovery,
                "v1_first_cached": v1_first.json()["meta"]["cached"],
                "v2_first_cached": v2_first.json()["meta"]["cached"],
                "v1_hit_cached": v1_hit.json()["meta"]["cached"],
                "v2_hit_cached": v2_hit.json()["meta"]["cached"],
                "v1_model_in_filters": v1_first.json()["filters"]["model_version"],
                "v2_model_in_filters": v2_first.json()["filters"]["model_version"],
                "v1_first_prediction": v1_first.json()["data"][0]["predicted_pickups"],
                "v2_first_prediction": v2_first.json()["data"][0]["predicted_pickups"],
                "v1_business_sha256": _business_sha256(v1_first.json()),
                "v2_business_sha256": _business_sha256(v2_first.json()),
                "latest_resolves_to": latest.json()["filters"]["model_version"],
                "forecast_keys": [k for k in all_keys if ":forecast:" in k],
                "expired_after_ttl_cached": expired.json()["meta"]["cached"],
                "expired_after_ttl_status": expired.status_code,
            }
            observed = obs
        finally:
            api.stop()
    finally:
        _clear_prefix(redis_client, prefix)
        redis_client.close()
        drop_fixture(client, db_name)

    passed = (
        observed.get("first_cached") is False
        and observed.get("corrupted_entry_status") == 200
        and observed.get("recovered_cached") is False
        and observed.get("recovered_business_matches_first") is True
        and observed.get("hit_after_recovery_cached") is True
        and isinstance(observed.get("ttl_seconds_observed"), int)
        and 0 < observed.get("ttl_seconds_observed", 0) <= 2
        and observed.get("v1_first_cached") is False
        and observed.get("v2_first_cached") is False
        and observed.get("v1_hit_cached") is True
        and observed.get("v2_hit_cached") is True
        and observed.get("v1_model_in_filters") == "seasonal_blend_v1"
        and observed.get("v2_model_in_filters") == "seasonal_blend_v2"
        and observed.get("v1_first_prediction") != observed.get("v2_first_prediction")
        and observed.get("v1_business_sha256") != observed.get("v2_business_sha256")
        and observed.get("latest_resolves_to") == "seasonal_blend_v2"
        and len(observed.get("forecast_keys", [])) >= 2
        and any("model_version=seasonal_blend_v1" in k for k in observed.get("forecast_keys", []))
        and any("model_version=seasonal_blend_v2" in k for k in observed.get("forecast_keys", []))
        and observed.get("expired_after_ttl_cached") is False
        and observed.get("expired_after_ttl_status") == 200
    )
    return _scenario(
        "R-019/R-018-d",
        "Cache corrompu, TTL, isolation inter-versions de prévision",
        "Entrée corrompue remplacée (cached=false puis hit), TTL respecté et expiré, deux model_version servies avec clés/réponses distinctes, dernière version résolue",
        json.dumps(observed, ensure_ascii=False),
        passed,
        observed,
    )


def scenario_backup_restore(client) -> dict[str, Any]:
    import time as _time

    original_db = client[REAL_DB]
    temp_db_name = f"nyc_mobility_restore_test_{uuid.uuid4().hex[:8]}"
    archive_path = Path("/tmp/opencode") / f"nyc_mobility_backup_test_{uuid.uuid4().hex[:8]}.archive.gz"
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    observed: dict[str, Any] = {}
    try:
        collections = sorted(
            name for name in original_db.list_collection_names() if not name.startswith("system.")
        )
        before_counts = {name: original_db[name].count_documents({}) for name in collections}
        before_hashes = original_db.command("dbHash", collections=collections).get("collections", {})
        before_indexes = {
            name: sorted(index["name"] for index in original_db[name].list_indexes())
            for name in collections
        }

        started = time.perf_counter()
        with archive_path.open("wb") as archive_handle:
            dump = subprocess.run(
                [
                    "docker",
                    "exec",
                    MONGO_CONTAINER,
                    "mongodump",
                    "--db",
                    REAL_DB,
                    "--archive",
                    "--gzip",
                ],
                stdout=archive_handle,
                stderr=subprocess.PIPE,
                timeout=900,
                check=False,
            )
        dump_seconds = round(time.perf_counter() - started, 3)
        if dump.returncode != 0:
            raise RuntimeError(f"mongodump échoué: {dump.stderr.decode(errors='replace')[-1000:]}")
        archive_bytes = archive_path.stat().st_size

        restore_started = time.perf_counter()
        with archive_path.open("rb") as archive_handle:
            restore = subprocess.run(
                [
                    "docker",
                    "exec",
                    "-i",
                    MONGO_CONTAINER,
                    "mongorestore",
                    "--archive",
                    "--gzip",
                    f"--nsFrom={REAL_DB}.*",
                    f"--nsTo={temp_db_name}.*",
                ],
                stdin=archive_handle,
                stderr=subprocess.PIPE,
                timeout=1200,
                check=False,
            )
        restore_seconds = round(time.perf_counter() - restore_started, 3)
        if restore.returncode != 0:
            raise RuntimeError(f"mongorestore échoué: {restore.stderr.decode(errors='replace')[-1000:]}")

        restored_db = client[temp_db_name]
        restored_collections = sorted(
            name for name in restored_db.list_collection_names() if not name.startswith("system.")
        )
        restored_counts = {
            name: restored_db[name].count_documents({}) for name in restored_collections
        }
        restored_hashes = restored_db.command("dbHash", collections=restored_collections).get(
            "collections", {}
        )
        restored_indexes = {
            name: sorted(index["name"] for index in restored_db[name].list_indexes())
            for name in restored_collections
        }
        after_counts = {name: original_db[name].count_documents({}) for name in collections}
        after_hashes = original_db.command("dbHash", collections=collections).get("collections", {})

        observed = {
            "source_db": REAL_DB,
            "restore_db": temp_db_name,
            "archive_bytes": archive_bytes,
            "archive_mb": round(archive_bytes / (1024 * 1024), 2),
            "dump_seconds": dump_seconds,
            "restore_seconds": restore_seconds,
            "collections": collections,
            "counts_match": before_counts == restored_counts,
            "dbhash_match": before_hashes == restored_hashes,
            "indexes_match": before_indexes == restored_indexes,
            "source_unchanged_counts": before_counts == after_counts,
            "source_unchanged_dbhash": before_hashes == after_hashes,
            "counts": before_counts,
            "dbhash": before_hashes,
            "indexes": before_indexes,
            "restore_stderr_tail": restore.stderr.decode(errors="replace")[-800:],
        }
    finally:
        if temp_db_name.startswith("nyc_mobility_restore_test_"):
            client.drop_database(temp_db_name)
        if archive_path.exists():
            archive_path.unlink()
    observed["restore_db_dropped"] = temp_db_name not in client.list_database_names()
    observed["archive_removed"] = not archive_path.exists()
    passed = (
        observed.get("counts_match") is True
        and observed.get("dbhash_match") is True
        and observed.get("indexes_match") is True
        and observed.get("source_unchanged_counts") is True
        and observed.get("source_unchanged_dbhash") is True
        and observed.get("restore_db_dropped") is True
        and observed.get("archive_removed") is True
    )
    return _scenario(
        "R-015/R-016",
        "Sauvegarde mongodump et restauration contrôlée dans une base temporaire",
        "Archive complète créée, restaurée uniquement dans nyc_mobility_restore_test_*, comptages/dbHash/index identiques, source inchangée, cibles temporaires supprimées",
        f"archive={observed.get('archive_mb')} MB dump={observed.get('dump_seconds')}s "
        f"restore={observed.get('restore_seconds')}s counts_match={observed.get('counts_match')} "
        f"dbhash_match={observed.get('dbhash_match')} indexes_match={observed.get('indexes_match')} "
        f"source_unchanged={observed.get('source_unchanged_dbhash')} temporary_removed={observed.get('restore_db_dropped')}",
        passed,
        observed,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--skip-backup", action="store_true")
    args = parser.parse_args()

    from pymongo import MongoClient

    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    scenarios: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="nyc-mob-rel-") as tmp:
        workdir = Path(tmp)
        scenarios.extend(scenario_redis_unavailable_and_recovery(workdir))
        scenarios.append(scenario_mongodb_unavailable(workdir))
        scenarios.append(scenario_cache_and_versions(client, workdir))
        if not args.skip_backup:
            scenarios.append(scenario_backup_restore(client))
    client.close()

    report = {
        "mission": "014.1",
        "manifest_type": "reliability_scenarios",
        "generated_at": _utc_now_iso(),
        "environment": {
            "mongo_uri": MONGO_URI,
            "redis_uri": REDIS_URI,
            "mongo_container": MONGO_CONTAINER,
            "shared_services_restarted": False,
            "shared_services_stopped": False,
        },
        "scenarios": scenarios,
        "passed": all(item["verdict"] == "PASS" for item in scenarios),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "passed": report["passed"],
                "scenarios": [
                    {"id": s["id"], "verdict": s["verdict"]} for s in scenarios
                ],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
