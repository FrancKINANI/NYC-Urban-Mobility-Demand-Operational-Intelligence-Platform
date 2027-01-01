"""Intégration MongoDB/API de la publication et lecture des prévisions (opt-in).

Exécution :

    NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest \
        tests/integration/test_forecast_integration.py -q -m integration

Base éphémère `nyc_mobility_it_<uuid>` ; la base `nyc_mobility` n'est jamais touchée.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from src.api.app import create_app
from src.core.config import Settings
from src.forecasting.evaluation import (
    FORECAST_ORIGIN,
    HORIZON_HOURS,
    MODEL_VERSION,
    ModelParams,
    fit_seasonal_profile,
)
from src.forecasting.publish import (
    ForecastPublicationError,
    build_forecast_documents,
    explain_forecast_queries,
    publish_forecast,
)
from src.forecasting.series import DemandSeries, wall_hours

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
    {"_id": 4, "location_id": 4, "borough": "Manhattan", "zone": "Alphabet City", "service_zone": "Yellow Zone"},
    {"_id": 161, "location_id": 161, "borough": "Manhattan", "zone": "Midtown Center", "service_zone": "Yellow Zone"},
]


def _series() -> DemandSeries:
    hours = wall_hours(datetime(2025, 10, 1), datetime(2025, 11, 1, 23))
    zones = [4, 161]
    values = np.full((len(zones), len(hours)), np.nan, dtype=np.float64)
    for row in range(len(zones)):
        for col, hour in enumerate(hours):
            if (col + row) % 5 != 0:
                values[row, col] = float(10 + hour.hour + row)
    return DemandSeries(
        zones=zones,
        hours=hours,
        values=values,
        dataset_version=DATASET_VERSION,
        run_id="run_active",
        documents_loaded=int(np.isfinite(values).sum()),
    )


def _documents(timestamp: str) -> list[dict]:
    series = _series()
    model = fit_seasonal_profile(
        series,
        fit_start_index=0,
        fit_end_index=len(series.hours) - 25,
        params=ModelParams(alpha_zone_hour=1.0, alpha_zone_hour_dow=1.0, weekly_lag_weight=0.3),
    )
    return build_forecast_documents(
        series,
        model,
        forecast_timestamp=timestamp,
        generated_at=timestamp,
        origin=FORECAST_ORIGIN,
        horizon=HORIZON_HOURS,
        model_version=MODEL_VERSION,
    )


@pytest.fixture(scope="module")
def seeded_db():
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    db_name = f"nyc_mobility_it_{uuid.uuid4().hex[:10]}"
    db = client[db_name]
    db.zones.insert_many(ZONES)
    db.pipeline_runs.insert_one(
        {
            "_id": "run_active",
            "run_id": "run_active",
            "dataset_version": DATASET_VERSION,
            "status": "SUCCEEDED",
            "started_at": "2026-01-02T00:00:00Z",
            "completed_at": "2026-01-02T00:02:00Z",
        }
    )
    try:
        yield db_name
    finally:
        assert db_name.startswith("nyc_mobility_it_")
        client.drop_database(db_name)
        client.close()


@pytest.fixture(scope="module")
def api_client(seeded_db):
    settings = Settings(
        mongo_uri=MONGO_URI,
        mongodb_db=seeded_db,
        dataset_version=DATASET_VERSION,
        mongo_timeout_ms=3000,
        redis_url="",
    )
    with TestClient(create_app(settings)) as client:
        yield client


def test_publication_is_idempotent_versioned_and_verifies_integrity(seeded_db) -> None:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    db = client[seeded_db]
    try:
        documents = _documents("2026-12-31T12:00:00Z")
        first = publish_forecast(db, documents)
        assert first["action"] == "insert"
        assert first["counts_written"] == 48
        assert first["verification"]["all_passed"] is True
        assert first["verification"]["counts"]["stored_total"] == 48
        assert first["verification"]["counts"]["zones"] == 2
        assert first["verification"]["counts"]["target_hours"] == 24
        assert first["verification"]["unique_index"]["present"] is True
        assert first["idempotent_rerun"] is False

        stored = db.forecast_hourly_zone.find_one(
            {"pickup_location_id": 4, "horizon_hour": 1}
        )
        assert stored["target_hour"] == "2025-11-01T00:00:00"
        assert stored["forecast_origin"] == "2025-10-31T23:00:00"
        assert stored["model_version"] == MODEL_VERSION
        assert stored["forecast_timestamp"] == "2026-12-31T12:00:00Z"

        rerun_docs = _documents("2026-12-31T13:00:00Z")
        rerun = publish_forecast(db, rerun_docs)
        assert rerun["action"] == "noop"
        assert rerun["idempotent_rerun"] is True
        assert rerun["counts_written"] == 0
        assert rerun["counts_skipped"] == 48
        after = db.forecast_hourly_zone.find_one(
            {"pickup_location_id": 4, "horizon_hour": 1}
        )
        assert after["forecast_timestamp"] == "2026-12-31T12:00:00Z"
        assert db.forecast_hourly_zone.count_documents({}) == 48

        changed = _documents("2026-12-31T14:00:00Z")
        changed[0]["predicted_pickups"] = changed[0]["predicted_pickups"] + 1.0
        with pytest.raises(ForecastPublicationError, match="Publication refusée"):
            publish_forecast(db, changed)
        assert db.forecast_hourly_zone.find_one(
            {"pickup_location_id": 4, "horizon_hour": 1}
        )["forecast_timestamp"] == "2026-12-31T12:00:00Z"

        replaced = publish_forecast(db, changed, replace_existing=True)
        assert replaced["action"] == "replace"
        assert db.forecast_hourly_zone.count_documents({}) == 48
        assert db.forecast_hourly_zone.find_one(
            {"pickup_location_id": 4, "horizon_hour": 1}
        )["forecast_timestamp"] == "2026-12-31T14:00:00Z"
    finally:
        client.close()


def test_api_forecast_returns_24h_window_with_provenance_and_warnings(api_client, seeded_db) -> None:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    db = client[seeded_db]
    try:
        # Réinitialise avec la publication de référence pour des assertions stables.
        db.forecast_hourly_zone.delete_many({})
        publish_forecast(db, _documents("2026-12-31T12:00:00Z"))
    finally:
        client.close()

    response = api_client.get(
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["meta"]["dataset_version"] == DATASET_VERSION
    assert body["meta"]["run_id"] == "run_active"
    assert body["meta"]["cached"] is False
    assert body["meta"]["data_period"] == {"from": "2025-11-01", "to": "2025-11-01"}
    assert any(
        "Les prévisions reposent sur les données historiques disponibles de 2025."
        in warning
        for warning in body["meta"]["warnings"]
    )
    assert body["filters"] == {
        "from": "2025-11-01",
        "to": "2025-11-01",
        "model_version": MODEL_VERSION,
        "zone_id": 4,
    }
    assert len(body["data"]) == 24
    assert [row["horizon_hour"] for row in body["data"]] == list(range(1, 25))
    assert [row["target_hour"] for row in body["data"]] == [
        f"2025-11-01T{hour:02d}:00:00" for hour in range(24)
    ]
    for row in body["data"]:
        assert row["pickup_location_id"] == 4
        assert row["predicted_pickups"] >= 0
        assert row["forecast_origin"] == "2025-10-31T23:00:00"
        assert row["model_version"] == MODEL_VERSION
        assert row["model_type"] == "seasonal_profile_blend"
        assert row["dataset_version"] == DATASET_VERSION
        assert row["run_id"] == "run_active"
        assert row["forecast_timestamp"] == "2026-12-31T12:00:00Z"
        assert row["generated_at"] == "2026-12-31T12:00:00Z"

    all_zones = api_client.get(
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01"
    )
    assert all_zones.status_code == 200
    assert len(all_zones.json()["data"]) == 48

    explicit = api_client.get(
        f"/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4"
        f"&model_version={MODEL_VERSION}"
    )
    assert explicit.status_code == 200
    assert explicit.json()["filters"]["model_version"] == MODEL_VERSION

    unknown_model = api_client.get(
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&model_version=unknown_v9"
    )
    assert unknown_model.status_code == 404
    assert unknown_model.json()["error"]["code"] == "FORECAST_NOT_FOUND"

    unknown_zone = api_client.get(
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=10"
    )
    assert unknown_zone.status_code == 404
    assert unknown_zone.json()["error"]["code"] == "ZONE_NOT_FOUND"

    empty_period = api_client.get(
        "/api/v1/analytics/forecast?from=2025-12-01&to=2025-12-01&zone_id=4"
    )
    assert empty_period.status_code == 200
    assert empty_period.json()["data"] == []


def test_two_model_versions_are_isolated_and_latest_resolves(api_client, seeded_db) -> None:
    """R-019 : deux versions de modèle coexistent, réponses distinctes, dernière version résolue."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    db = client[seeded_db]
    try:
        db.forecast_hourly_zone.delete_many({})
        publish_forecast(db, _documents("2026-12-31T12:00:00Z"))
        v2_documents = _documents("2026-12-31T13:00:00Z")
        for index, doc in enumerate(v2_documents):
            doc["model_version"] = "seasonal_blend_v2"
            doc["_id"] = (
                f"{doc['dataset_version']}|seasonal_blend_v2|"
                f"{doc['target_hour'][:16]}|{doc['pickup_location_id']}"
            )
            doc["predicted_pickups"] = round(doc["predicted_pickups"] + 1.0 + (index % 3) * 0.1, 3)
        published_v2 = publish_forecast(db, v2_documents)
        assert published_v2["action"] == "insert"
        assert db.forecast_hourly_zone.count_documents({}) == 96
    finally:
        client.close()

    latest = api_client.get(
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4"
    )
    assert latest.status_code == 200, latest.text
    assert latest.json()["filters"]["model_version"] == "seasonal_blend_v2"
    v2_body = latest.json()

    v1 = api_client.get(
        f"/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=4"
        f"&model_version={MODEL_VERSION}"
    )
    assert v1.status_code == 200, v1.text
    v1_body = v1.json()
    assert v1_body["filters"]["model_version"] == MODEL_VERSION
    assert v2_body["filters"]["model_version"] == "seasonal_blend_v2"
    assert all(row["model_version"] == MODEL_VERSION for row in v1_body["data"])
    assert all(row["model_version"] == "seasonal_blend_v2" for row in v2_body["data"])
    assert [row["predicted_pickups"] for row in v1_body["data"]] != [
        row["predicted_pickups"] for row in v2_body["data"]
    ]
    assert v1_body["data"][0]["predicted_pickups"] != v2_body["data"][0]["predicted_pickups"]
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        client[seeded_db].forecast_hourly_zone.delete_many({"model_version": "seasonal_blend_v2"})
    finally:
        client.close()


def test_explain_queries_use_forecast_indexes(seeded_db) -> None:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    db = client[seeded_db]
    try:
        explain = explain_forecast_queries(
            db,
            dataset_version=DATASET_VERSION,
            run_id="run_active",
            model_version=MODEL_VERSION,
            zone_id=4,
            start_iso="2025-11-01T00:00:00",
            end_exclusive_iso="2025-11-02T00:00:00",
        )
    finally:
        client.close()
    by_query = {item["query"]: item for item in explain}
    for query in ("forecast_zone_day", "forecast_all_zones_day", "forecast_latest_model"):
        assert "IXSCAN" in by_query[query]["stages"], query
        assert by_query[query]["total_docs_examined"] <= by_query[query]["n_returned"] + 1
    assert by_query["forecast_zone_day"]["n_returned"] == 24
    assert by_query["forecast_zone_day"]["index_names"] == ["forecast_unique_logical_key"]
    assert by_query["forecast_all_zones_day"]["n_returned"] == 48
