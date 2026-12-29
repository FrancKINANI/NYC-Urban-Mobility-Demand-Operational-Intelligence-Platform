"""Tests ciblés publication MongoDB (Mission 009, étape E) — helpers et gardes."""
import pytest

from src.analytics.publish_mongodb import (
    _require_validated,
    demand_id,
    od_id,
    performance_id,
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
