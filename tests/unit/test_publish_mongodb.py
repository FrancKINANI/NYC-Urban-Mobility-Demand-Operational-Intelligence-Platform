"""Tests ciblés publication MongoDB (Mission 009, étape E) — helpers et gardes."""
import pytest

from src.analytics.publish_mongodb import (
    _require_validated,
    demand_id,
    od_id,
    performance_id,
    redact_mongo_uri,
)
from src.analytics.validate_outputs import ValidationError


def test_document_ids_match_contracts_examples():
    assert demand_id("yellow_2025_v001", "2025-01-01T08:00:00", 161) == (
        "yellow_2025_v001|2025-01-01T08:00|161"
    )
    assert performance_id("yellow_2025_v001", "2025-01-01T08:00:00", 161) == (
        "yellow_2025_v001|2025-01-01T08:00|161"
    )
    assert od_id(
        "yellow_2025_v001", "day", "2025-01-01T00:00:00", 161, 236
    ) == "yellow_2025_v001|day|2025-01-01|161|236"


@pytest.mark.parametrize(
    "manifest",
    [
        {"status": "FAILED", "reconciliation": {"ok": True}},
        {"status": "SUCCEEDED", "reconciliation": {"ok": False}},
        {"status": "SUCCEEDED", "reconciliation": {}},
        {"status": "SUCCEEDED"},
    ],
)
def test_publication_refused_unless_validated(manifest):
    with pytest.raises(ValidationError):
        _require_validated(manifest, "test")


def test_validated_manifest_accepted():
    _require_validated(
        {"status": "SUCCEEDED", "reconciliation": {"raw_eq": True, "other": 2}},
        "test",
    )


def test_mongo_uri_is_redacted_in_manifests():
    assert redact_mongo_uri("mongodb://127.0.0.1:27017") == "mongodb://127.0.0.1:27017"
    assert redact_mongo_uri("mongodb://user:pass@db.example:27017/nyc?authSource=admin") == (
        "mongodb://<redacted>@db.example:27017/nyc?authSource=admin"
    )
    assert redact_mongo_uri("mongodb+srv://user@cluster.example/nyc") == (
        "mongodb+srv://<redacted>@cluster.example/nyc"
    )


def test_publish_main_malformed_manifest_returns_structured_failure(tmp_path, capsys):
    import json

    from src.analytics.publish_mongodb import main as publish_main

    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    prep = tmp_path / "prep.json"
    prep.write_text("{}", encoding="utf-8")
    rc = publish_main([
        "--analytics-manifest", str(bad),
        "--prep-manifest", str(prep),
    ])
    assert rc == 1
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "FAILED"
    assert report["run_id"] is None
