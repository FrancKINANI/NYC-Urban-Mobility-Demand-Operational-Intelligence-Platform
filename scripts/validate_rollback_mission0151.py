#!/usr/bin/env python3
"""Test isolé du rollback `seasonal_blend_v2` → `seasonal_blend_v1` (Mission 015.1, Lot E).

Utilise une base éphémère `nyc_mobility_it_rollback_<uuid>` et un préfixe Redis
isolé `nyc-mob-it-rollback-<uuid>` ; la base active `nyc_mobility` est seulement
lue (copie de `pipeline_runs`, `zones` et sauvegarde V1), jamais modifiée.
Produit `reports/evidence/mission015-1/rollback-validation.json`.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import redis
from fastapi.testclient import TestClient
from pymongo import MongoClient

from src.api.app import create_app
from src.cache.maintenance import invalidate_forecast_cache, invalidate_prefix
from src.core.config import Settings
from src.forecasting.deployment import (
    _load_backup_documents,
    activate_staged_publication,
    collection_state,
    documents_digest,
    load_candidate_artifact,
    restore_collection_backup,
    rollback_to_backup,
    stage_publication,
)
from src.forecasting.publish import FORECAST_COLLECTION

MONGO_URI = os.environ.get("NYC_MONGO_TEST_URI", "mongodb://127.0.0.1:27017")
REDIS_URI = os.environ.get("NYC_REDIS_URL", "redis://127.0.0.1:6379/0")
DATASET_VERSION = "yellow_2025_v001"
RUN_ID = "run_20261229T1842Z_m009_c"
BACKUP_PATH = Path(
    "/home/julius/backups/nyc-mobility-mission015-1/pre_v2_forecast_hourly_zone.jsonl"
)
CANDIDATE_PATH = Path(
    "/home/julius/backups/nyc-mobility-mission015-1/v2-candidate-documents.jsonl"
)
EVIDENCE_PATH = ROOT / "reports" / "evidence" / "mission015-1" / "rollback-validation.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    mongo.admin.command("ping")
    redis_client = redis.Redis.from_url(REDIS_URI, decode_responses=True, socket_timeout=5)
    assert redis_client.ping() is True
    db_name = f"nyc_mobility_it_rollback_{uuid.uuid4().hex[:10]}"
    prefix = f"nyc-mob-it-rollback-{uuid.uuid4().hex[:8]}"
    assert db_name.startswith("nyc_mobility_it_rollback_")
    active_db = mongo["nyc_mobility"]
    active_dbhash_before = str(active_db.command("dbHash")["md5"])
    db = mongo[db_name]
    checks: dict[str, bool] = {}
    steps: dict[str, Any] = {}
    isolated_db_dropped = False
    cleanup: dict[str, Any] = {}
    try:
        # 1. Copie en lecture seule des référentiels et des runs actifs.
        for collection_name in ("pipeline_runs", "zones"):
            docs = list(active_db[collection_name].find({}))
            if docs:
                db[collection_name].insert_many(docs)

        # 2. Installer la sauvegarde V1 dans la base isolée via restore_collection_backup.
        backup_documents = _load_backup_documents(BACKUP_PATH)
        backup_digest = documents_digest(backup_documents)
        restored = restore_collection_backup(
            db,
            BACKUP_PATH,
            expected_digest=backup_digest,
            expected_count=len(backup_documents),
        )
        temp_name = restored["temp_collection"]
        mongo.admin.command(
            "renameCollection",
            f"{db_name}.{temp_name}",
            to=f"{db_name}.{FORECAST_COLLECTION}",
        )
        initial = collection_state(db)
        checks["setup_v1_only_exact"] = (
            initial["count"] == 6288
            and initial["digest"] == backup_digest
            and initial["count_by_model_version"] == {"seasonal_blend_v1": 6288}
            and sorted(name for name in initial["indexes"] if name != "_id_")
            == [
                "forecast_latest_model",
                "forecast_query_by_run_target",
                "forecast_unique_logical_key",
            ]
        )
        steps["setup"] = {
            "isolated_db": db_name,
            "state": initial,
            "backup_digest": backup_digest,
        }

        # 3. Déployer V2 dans la base isolée (staging + bascule atomique).
        v2_docs = load_candidate_artifact(CANDIDATE_PATH)
        zones = sorted({int(doc["pickup_location_id"]) for doc in v2_docs})
        targets = sorted({doc["target_hour"] for doc in v2_docs})
        staged = stage_publication(
            db, v2_docs, expected_zones=zones, expected_targets=targets
        )
        activated = activate_staged_publication(db, staged)
        after_v2 = collection_state(db)
        checks["v2_deployed_isolated"] = (
            staged["status"] == "STAGED"
            and activated["status"] == "ACTIVATED"
            and after_v2["count"] == 12576
            and after_v2["count_by_model_version"]
            == {"seasonal_blend_v1": 6288, "seasonal_blend_v2": 6288}
        )
        steps["deployment_v2"] = {
            "staging_status": staged["status"],
            "activation_status": activated["status"],
            "state": after_v2,
        }

        # 4. API + Redis isolés : défaut = V2, V1 explicite = V1.
        settings = Settings(
            mongo_uri=MONGO_URI,
            mongodb_db=db_name,
            dataset_version=DATASET_VERSION,
            mongo_timeout_ms=3000,
            redis_url=REDIS_URI,
            redis_key_prefix=prefix,
            redis_cache_ttl_seconds=300,
            redis_timeout_ms=500,
        )
        base = "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=161"
        with TestClient(create_app(settings)) as api:
            default_v2 = api.get(base)
            v1_before_rollback = api.get(base + "&model_version=seasonal_blend_v1")
            keys_before_rollback = sorted(
                str(key) for key in redis_client.scan_iter(match=f"{prefix}:*")
            )
            checks["api_default_v2_before_rollback"] = (
                default_v2.status_code == 200
                and default_v2.json()["filters"]["model_version"] == "seasonal_blend_v2"
                and len(default_v2.json()["data"]) == 24
                and all(
                    row["model_version"] == "seasonal_blend_v2"
                    for row in default_v2.json()["data"]
                )
                and v1_before_rollback.status_code == 200
                and v1_before_rollback.json()["filters"]["model_version"]
                == "seasonal_blend_v1"
                and len(keys_before_rollback) == 2
                and any("seasonal_blend_v2" in key for key in keys_before_rollback)
                and any("seasonal_blend_v1" in key for key in keys_before_rollback)
            )
            steps["before_rollback"] = {
                "api_default_model_version": default_v2.json()["filters"]["model_version"],
                "api_explicit_v1_status": v1_before_rollback.status_code,
                "redis_keys": keys_before_rollback,
            }

            # 5. Invalidation Redis ciblée puis rollback atomique vers la sauvegarde V1.
            invalidation_before = invalidate_forecast_cache(
                redis_client,
                prefix=prefix,
                dataset_version=DATASET_VERSION,
                run_id=RUN_ID,
            )
            rollback = rollback_to_backup(
                db,
                BACKUP_PATH,
                expected_digest=backup_digest,
                expected_count=len(backup_documents),
            )
            after_rollback = collection_state(db)
            checks["rollback_restores_v1_exact"] = (
                rollback["status"] == "ROLLED_BACK"
                and after_rollback["count"] == 6288
                and after_rollback["digest"] == backup_digest
                and after_rollback["count_by_model_version"] == {"seasonal_blend_v1": 6288}
                and sorted(name for name in after_rollback["indexes"] if name != "_id_")
                == [
                    "forecast_latest_model",
                    "forecast_query_by_run_target",
                    "forecast_unique_logical_key",
                ]
                and invalidation_before["matched"] == 2
                and invalidation_before["remaining"] == 0
            )
            steps["rollback"] = {
                "rollback_status": rollback["status"],
                "atomic_operation": rollback["atomic_operation"],
                "state_after": after_rollback,
                "redis_invalidation_before": invalidation_before,
            }

            # 6. Vérification API + Redis après rollback : défaut = V1, V2 explicite = 404.
            default_after = api.get(base)
            explicit_v1_after = api.get(base + "&model_version=seasonal_blend_v1")
            explicit_v2_after = api.get(base + "&model_version=seasonal_blend_v2")
            keys_after = sorted(
                str(key) for key in redis_client.scan_iter(match=f"{prefix}:*")
            )
            invalidation_after = invalidate_forecast_cache(
                redis_client,
                prefix=prefix,
                dataset_version=DATASET_VERSION,
                run_id=RUN_ID,
            )
            checks["api_default_v1_after_rollback"] = (
                default_after.status_code == 200
                and default_after.json()["filters"]["model_version"]
                == "seasonal_blend_v1"
                and len(default_after.json()["data"]) == 24
                and all(
                    row["model_version"] == "seasonal_blend_v1"
                    and row["model_type"] == "seasonal_profile_blend"
                    for row in default_after.json()["data"]
                )
                and explicit_v1_after.status_code == 200
                and explicit_v2_after.status_code == 404
                and explicit_v2_after.json()["error"]["code"] == "FORECAST_NOT_FOUND"
                and len(keys_after) == 1
                and "model_version=seasonal_blend_v1" in keys_after[0]
                and not any("seasonal_blend_v2" in key for key in keys_after)
                and invalidation_after["matched"] == 1
                and invalidation_after["remaining"] == 0
            )
            steps["after_rollback"] = {
                "api_default_model_version": default_after.json()["filters"]["model_version"],
                "api_explicit_v1_status": explicit_v1_after.status_code,
                "api_explicit_v2_status": explicit_v2_after.status_code,
                "api_explicit_v2_code": explicit_v2_after.json()["error"]["code"],
                "redis_keys": keys_after,
                "redis_invalidation_after": invalidation_after,
            }
    finally:
        active_dbhash_after = str(active_db.command("dbHash")["md5"])
        checks["active_database_untouched"] = active_dbhash_before == active_dbhash_after
        # Nettoyage strictement ciblé de l'environnement isolé.
        if db_name.startswith("nyc_mobility_it_rollback_"):
            mongo.drop_database(db_name)
            isolated_db_dropped = db_name not in mongo.list_database_names()
        cleanup = invalidate_prefix(redis_client, prefix)
        redis_client.close()
        mongo.close()

    payload = {
        "manifest_type": "forecast_rollback_validation",
        "captured_at": utc_now(),
        "environment": "base MongoDB éphémère isolée + préfixe Redis isolé",
        "isolated_db": db_name,
        "isolated_redis_prefix": prefix,
        "active_database": "nyc_mobility",
        "active_dbhash_before": active_dbhash_before,
        "active_dbhash_after": active_dbhash_after,
        "backup_path": str(BACKUP_PATH),
        "backup_digest": backup_digest,
        "backup_count": len(backup_documents),
        "candidate_path": str(CANDIDATE_PATH),
        "steps": steps,
        "checks": checks,
        "cleanup": {
            "isolated_database_dropped": isolated_db_dropped,
            "isolated_redis_prefix_cleanup": cleanup,
        },
        "rollback_tested_on_active_data": False,
        "note": (
            "Le rollback est validé de bout en bout sur une base isolée et un préfixe "
            "Redis isolé ; il n'a pas été exécuté sur la base active nyc_mobility, "
            "laquelle reste saine avec V1 + V2 publiées."
        ),
        "all_passed": all(checks.values()),
    }
    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True, default=str)
        + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "all_passed": payload["all_passed"],
                "checks": checks,
                "isolated_db": db_name,
                "isolated_redis_prefix": prefix,
                "active_database_untouched": checks["active_database_untouched"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if payload["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
