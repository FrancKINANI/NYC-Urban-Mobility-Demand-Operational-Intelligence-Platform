"""Tests d'intégration du déploiement staged/atomique et du rollback (opt-in).

Exécution :

    NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest \
        tests/integration/test_forecast_deployment.py -q -m integration

Base éphémère `nyc_mobility_it_deploy_<uuid>` ; la base `nyc_mobility` n'est
jamais lue ni modifiée.
"""
from __future__ import annotations

import os
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from src.api.app import create_app
from src.core.config import Settings
from src.forecasting.deployment import (
    ForecastDeploymentError,
    activate_staged_publication,
    collection_state,
    documents_digest,
    export_collection_backup,
    rollback_to_backup,
    stage_publication,
)
from src.forecasting.evaluation import (
    FORECAST_ORIGIN,
    HORIZON_HOURS,
    MODEL_VERSION,
    MODEL_VERSION_V2,
    ModelParams,
    fit_seasonal_profile,
)
from src.forecasting.publish import (
    FORECAST_COLLECTION,
    build_forecast_documents,
    publish_forecast,
)
from src.forecasting.series import DemandSeries, wall_hours

MONGO_URI = os.environ.get("NYC_MONGO_TEST_URI", "mongodb://127.0.0.1:27017")
DATASET_VERSION = "yellow_test_deploy_v001"
RUN_ID = "run_deploy_active"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("NYC_RUN_MONGO_INTEGRATION") != "1",
        reason="Tests d'intégration MongoDB désactivés (définir NYC_RUN_MONGO_INTEGRATION=1)",
    ),
]


def _series() -> DemandSeries:
    hours = wall_hours(datetime(2025, 1, 1), datetime(2025, 11, 1, 23))
    zones = [4, 161]
    values = np.full((len(zones), len(hours)), np.nan, dtype=np.float64)
    for row in range(len(zones)):
        for col, hour in enumerate(hours):
            if (col + row) % 7 != 0:
                values[row, col] = float(12 + row * 5 + hour.hour + hour.weekday())
    return DemandSeries(
        zones=zones,
        hours=hours,
        values=values,
        dataset_version=DATASET_VERSION,
        run_id=RUN_ID,
        documents_loaded=int(np.isfinite(values).sum()),
    )


def _documents(model_version: str, timestamp: str) -> list[dict]:
    series = _series()
    model = fit_seasonal_profile(
        series,
        fit_start_index=0,
        fit_end_index=len(series.hours) - 25,
        params=ModelParams(
            alpha_zone_hour=1.0,
            alpha_zone_hour_dow=1.0,
            weekly_lag_weight=0.3,
            lag_hours=168,
        ),
    )
    return build_forecast_documents(
        series,
        model,
        forecast_timestamp=timestamp,
        generated_at=timestamp,
        origin=FORECAST_ORIGIN,
        horizon=HORIZON_HOURS,
        model_version=model_version,
    )


@pytest.fixture()
def seeded_db():
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    db_name = f"nyc_mobility_it_deploy_{uuid.uuid4().hex[:10]}"
    db = client[db_name]
    db.pipeline_runs.insert_one(
        {
            "_id": RUN_ID,
            "run_id": RUN_ID,
            "dataset_version": DATASET_VERSION,
            "status": "SUCCEEDED",
            "started_at": "2026-01-02T00:00:00Z",
            "completed_at": "2026-01-02T00:02:00Z",
        }
    )
    db.zones.insert_many(
        [
            {"_id": 4, "location_id": 4, "borough": "Manhattan", "zone": "Alphabet City", "service_zone": "Yellow Zone"},
            {"_id": 161, "location_id": 161, "borough": "Manhattan", "zone": "Midtown Center", "service_zone": "Yellow Zone"},
        ]
    )
    publish_forecast(db, _documents(MODEL_VERSION, "2026-12-31T12:00:00Z"))
    try:
        yield db_name
    finally:
        assert db_name.startswith("nyc_mobility_it_deploy_")
        client.drop_database(db_name)
        client.close()


def _zones_targets(docs: list[dict]) -> tuple[list[int], list[str]]:
    return (
        sorted({int(doc["pickup_location_id"]) for doc in docs}),
        sorted({doc["target_hour"] for doc in docs}),
    )


def test_staged_activation_preserves_v1_is_idempotent_and_rolls_back(seeded_db) -> None:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    db = client[seeded_db]
    try:
        v1_docs = _documents(MODEL_VERSION, "2026-12-31T12:00:00Z")
        v2_docs = _documents(MODEL_VERSION_V2, "2027-01-02T00:00:00Z")
        zones, targets = _zones_targets(v2_docs)
        initial = collection_state(db)
        temp_dir = tempfile.TemporaryDirectory()
        backup_path = Path(temp_dir.name) / "pre_v2_forecast_hourly_zone.jsonl"
        backup_report = export_collection_backup(db, backup_path)
        assert backup_report["count"] == 48
        assert backup_report["digest"] == documents_digest(v1_docs)
        assert backup_path.is_file()

        staged = stage_publication(
            db,
            v2_docs,
            expected_zones=zones,
            expected_targets=targets,
        )
        assert staged["status"] == "STAGED"
        assert staged["action"] == "insert"
        # La collection active n'a pas changé avant la bascule.
        assert collection_state(db) == initial
        staging_name = staged["staging_collection"]
        assert staging_name.startswith("forecast_hourly_zone_staging_")
        assert db[staging_name].count_documents({}) == 96
        assert db[staging_name].count_documents({"model_version": MODEL_VERSION_V2}) == 48
        assert db[staging_name].count_documents({"model_version": MODEL_VERSION}) == 48
        assert staged["verification"]["all_passed"] is True

        activation = activate_staged_publication(db, staged)
        assert activation["status"] == "ACTIVATED"
        assert activation["atomic_operation"] == "renameCollection dropTarget=true"
        live = collection_state(db)
        assert live["count"] == 96
        assert live["count_by_model_version"] == {
            MODEL_VERSION: 48,
            MODEL_VERSION_V2: 48,
        }
        assert live["digest"] == staged["target_state"]["digest"]
        assert staging_name not in db.list_collection_names()
        assert sorted(name for name in live["indexes"] if name != "_id_") == [
            "forecast_latest_model",
            "forecast_query_by_run_target",
            "forecast_unique_logical_key",
        ]
        # V1 conservée à l'identique.
        v1_after = list(
            db[FORECAST_COLLECTION].find({"model_version": MODEL_VERSION})
        )
        assert documents_digest(v1_after) == documents_digest(v1_docs)

        # Réexécution idempotente : no-op confirmé, aucune écriture.
        rerun = stage_publication(
            db,
            v2_docs,
            expected_zones=zones,
            expected_targets=targets,
        )
        assert rerun["status"] == "NOOP"
        assert rerun["idempotent_rerun"] is True
        confirmed = activate_staged_publication(db, rerun)
        assert confirmed["status"] == "NOOP_CONFIRMED"
        assert collection_state(db)["digest"] == live["digest"]

        # API : défaut = V2, V1 explicite toujours servie.
        settings = Settings(
            mongo_uri=MONGO_URI,
            mongodb_db=seeded_db,
            dataset_version=DATASET_VERSION,
            mongo_timeout_ms=3000,
            redis_url="",
        )
        with TestClient(create_app(settings)) as api:
            default = api.get(
                "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4"
            )
            assert default.status_code == 200
            assert default.json()["filters"]["model_version"] == MODEL_VERSION_V2
            assert default.json()["data"][0]["model_version"] == MODEL_VERSION_V2
            explicit_v1 = api.get(
                "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01"
                f"&zone_id=4&model_version={MODEL_VERSION}"
            )
            assert explicit_v1.status_code == 200
            assert explicit_v1.json()["filters"]["model_version"] == MODEL_VERSION
            assert all(
                row["model_version"] == MODEL_VERSION
                for row in explicit_v1.json()["data"]
            )

            # Rollback exact vers la sauvegarde pré-bascule (V1 seul).
            restored = rollback_to_backup(
                db,
                backup_path,
                expected_digest=backup_report["digest"],
                expected_count=backup_report["count"],
            )
            assert restored["status"] == "ROLLED_BACK"
            after_rollback = collection_state(db)
            assert after_rollback["count"] == 48
            assert after_rollback["digest"] == documents_digest(v1_docs)
            assert after_rollback["count_by_model_version"] == {MODEL_VERSION: 48}

            default_after = api.get(
                "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4"
            )
            assert default_after.status_code == 200
            assert default_after.json()["filters"]["model_version"] == MODEL_VERSION
            v2_after = api.get(
                "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01"
                f"&zone_id=4&model_version={MODEL_VERSION_V2}"
            )
            assert v2_after.status_code == 404
            assert v2_after.json()["error"]["code"] == "FORECAST_NOT_FOUND"
        temp_dir.cleanup()
    finally:
        client.close()


def test_staging_failure_and_conflict_leave_live_collection_untouched(seeded_db) -> None:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    db = client[seeded_db]
    try:
        v1_docs = _documents(MODEL_VERSION, "2026-12-31T12:00:00Z")
        v2_docs = _documents(MODEL_VERSION_V2, "2027-01-02T00:00:00Z")
        zones, targets = _zones_targets(v2_docs)
        initial = collection_state(db)

        # Conflit sur un même model_version sans replace_existing : refus.
        changed = [dict(doc) for doc in v2_docs]
        changed[0]["predicted_pickups"] = changed[0]["predicted_pickups"] + 5.0
        publish_forecast(db, v2_docs, expected_zones=zones, expected_targets=targets)
        # Remplace explicitement la V2 par une version modifiée pour tester le refus.
        publish_forecast(
            db,
            changed,
            expected_zones=zones,
            expected_targets=targets,
            replace_existing=True,
        )
        live_after_change = collection_state(db)
        with pytest.raises(Exception, match="Publication refusée"):
            stage_publication(
                db,
                v2_docs,
                expected_zones=zones,
                expected_targets=targets,
                replace_existing=False,
            )
        assert collection_state(db) == live_after_change
        assert not [
            name
            for name in db.list_collection_names()
            if name.startswith("forecast_hourly_zone_staging_")
        ]

        # Bascule refusée si la collection active change après le staging.
        db.drop_collection(FORECAST_COLLECTION)
        db[FORECAST_COLLECTION].insert_many(v1_docs)
        db[FORECAST_COLLECTION].create_index(
            [("dataset_version", 1), ("model_version", 1), ("pickup_location_id", 1), ("target_hour", 1)],
            unique=True,
            name="forecast_unique_logical_key",
        )
        db[FORECAST_COLLECTION].create_index(
            [("dataset_version", 1), ("run_id", 1), ("model_version", 1), ("target_hour", 1), ("pickup_location_id", 1)],
            name="forecast_query_by_run_target",
        )
        db[FORECAST_COLLECTION].create_index(
            [("dataset_version", 1), ("run_id", 1), ("forecast_timestamp", -1), ("model_version", -1)],
            name="forecast_latest_model",
        )
        before_stage = collection_state(db)
        staged = stage_publication(
            db,
            v2_docs,
            expected_zones=zones,
            expected_targets=targets,
        )
        assert staged["status"] == "STAGED"
        db[FORECAST_COLLECTION].update_one(
            {"model_version": MODEL_VERSION},
            {"$set": {"forecast_timestamp": "2027-02-01T00:00:00Z"}},
        )
        changed_live = collection_state(db)
        with pytest.raises(ForecastDeploymentError, match="changé"):
            activate_staged_publication(db, staged)
        assert collection_state(db)["digest"] == changed_live["digest"]
        db.drop_collection(staged["staging_collection"])
        assert before_stage["count"] == 48
    finally:
        client.close()
