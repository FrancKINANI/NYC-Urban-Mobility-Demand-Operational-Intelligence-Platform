"""Tests unitaires des garde-fous de déploiement/rollback (sans MongoDB)."""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pytest

from src.forecasting.deployment import (
    ForecastDeploymentError,
    candidate_validation_summary,
    canonical_json,
    core_content_digest,
    documents_digest,
    load_candidate_artifact,
    validate_candidate_artifact,
    write_candidate_artifact,
)
from src.forecasting.evaluation import MODEL_TYPE_V2, MODEL_VERSION_V2
from src.forecasting.publish import forecast_document_id


def _documents() -> list[dict]:
    docs: list[dict] = []
    for horizon in range(1, 25):
        target = f"2025-11-01T{horizon - 1:02d}:00:00"
        for zone in (4, 161):
            docs.append(
                {
                    "_id": forecast_document_id("yellow_test_v001", MODEL_VERSION_V2, target, zone),
                    "dataset_version": "yellow_test_v001",
                    "run_id": "run_test",
                    "model_version": MODEL_VERSION_V2,
                    "model_type": MODEL_TYPE_V2,
                    "forecast_origin": "2025-10-31T23:00:00",
                    "forecast_timestamp": "2027-01-02T00:00:00Z",
                    "generated_at": "2027-01-02T00:00:00Z",
                    "horizon_hour": horizon,
                    "target_hour": target,
                    "timezone": "America/New_York",
                    "pickup_location_id": zone,
                    "predicted_pickups": float(horizon + zone),
                    "training_start": "2025-01-01T00:00:00",
                    "training_end": "2025-08-31T23:00:00",
                    "model_params": {"profile_weight": 0.6},
                }
            )
    return docs


def test_canonical_json_and_document_digest_are_order_independent() -> None:
    docs = _documents()
    reversed_docs = list(reversed(docs))
    assert canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'
    assert documents_digest(docs) == documents_digest(reversed_docs)
    assert documents_digest(docs) != documents_digest(docs[:-1])
    core_a = core_content_digest(docs)
    changed = [dict(doc) for doc in docs]
    changed[0]["forecast_timestamp"] = "2028-01-01T00:00:00Z"
    assert core_content_digest(changed) == core_a


def test_validate_candidate_artifact_rejects_duplicates_and_bad_ids() -> None:
    docs = _documents()
    validate_candidate_artifact(docs)
    duplicated = docs + [dict(docs[0])]
    with pytest.raises(ForecastDeploymentError, match="dupliqué"):
        validate_candidate_artifact(duplicated)
    bad_id = [dict(docs[0], _id="invalide")]
    with pytest.raises(ForecastDeploymentError, match="invalide"):
        validate_candidate_artifact(bad_id)


def test_candidate_artifact_roundtrip_and_summary(tmp_path) -> None:
    docs = _documents()
    path = tmp_path / "candidate.jsonl"
    report = write_candidate_artifact(docs, path)
    assert report["count"] == len(docs)
    assert report["canonical_sha256"] == documents_digest(docs)
    loaded = load_candidate_artifact(path)
    assert loaded == sorted(docs, key=lambda doc: str(doc["_id"]))
    summary = candidate_validation_summary(loaded)
    assert summary["count"] == 48
    assert summary["zones"] == 2
    assert summary["target_hours"] == 24
    assert summary["horizons"] == list(range(1, 25))
    assert summary["model_version"] == MODEL_VERSION_V2
    assert summary["predicted_min"] == pytest.approx(5.0)


def test_load_candidate_artifact_rejects_missing_or_corrupt(tmp_path) -> None:
    with pytest.raises(ForecastDeploymentError, match="introuvable"):
        load_candidate_artifact(tmp_path / "absent.jsonl")
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{not json}\n", encoding="utf-8")
    with pytest.raises(ForecastDeploymentError, match="invalide"):
        load_candidate_artifact(bad)
