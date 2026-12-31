from __future__ import annotations

import copy
from datetime import datetime

import numpy as np
import pytest

from src.forecasting.evaluation import (
    FORECAST_ORIGIN,
    HORIZON_HOURS,
    MODEL_VERSION,
    ModelParams,
    build_splits,
    fit_seasonal_profile,
)
from src.forecasting.publish import (
    DOCUMENT_FIELDS,
    ForecastPublicationError,
    build_forecast_documents,
    forecast_document_id,
    plan_publication,
    validate_forecast_documents,
)
from src.forecasting.series import DemandSeries, wall_hours


def make_series() -> DemandSeries:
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
        dataset_version="yellow_2025_v001",
        run_id="run_active",
        documents_loaded=int(np.isfinite(values).sum()),
    )


def build_documents(**overrides):
    series = make_series()
    model = fit_seasonal_profile(
        series,
        fit_start_index=0,
        fit_end_index=len(series.hours) - 25,
        params=ModelParams(alpha_zone_hour=1.0, alpha_zone_hour_dow=1.0, weekly_lag_weight=0.3),
    )
    kwargs = dict(
        forecast_timestamp="2026-12-31T12:00:00Z",
        generated_at="2026-12-31T12:00:00Z",
        origin=FORECAST_ORIGIN,
        horizon=HORIZON_HOURS,
        model_version=MODEL_VERSION,
    )
    kwargs.update(overrides)
    return series, build_forecast_documents(series, model, **kwargs)


def test_document_id_matches_logical_key_format() -> None:
    assert forecast_document_id("yellow_2025_v001", "seasonal_blend_v1", "2025-11-01T08:00:00", 161) == (
        "yellow_2025_v001|seasonal_blend_v1|2025-11-01T08:00|161"
    )


def test_build_forecast_documents_covers_zones_and_24_hours() -> None:
    series, documents = build_documents()
    assert len(documents) == len(series.zones) * HORIZON_HOURS
    assert {doc["target_hour"] for doc in documents} == {
        f"2025-11-01T{hour:02d}:00:00" for hour in range(24)
    }
    assert all(doc["forecast_origin"] == "2025-10-31T23:00:00" for doc in documents)
    assert all(doc["horizon_hour"] in range(1, 25) for doc in documents)
    for doc in documents:
        for field in DOCUMENT_FIELDS:
            assert field in doc, field
        assert doc["predicted_pickups"] >= 0
        target = datetime.fromisoformat(doc["target_hour"])
        origin = datetime.fromisoformat(doc["forecast_origin"])
        assert int((target - origin).total_seconds() // 3600) == doc["horizon_hour"]
        assert doc["training_end"] == "2025-10-31T23:00:00"
        assert doc["dataset_version"] == "yellow_2025_v001"
        assert doc["run_id"] == "run_active"
        assert doc["timezone"] == "America/New_York"
    summary = validate_forecast_documents(
        documents,
        expected_zones=series.zones,
        expected_targets=sorted({doc["target_hour"] for doc in documents}),
        horizon=HORIZON_HOURS,
    )
    assert summary == {
        "documents": 48,
        "zones": 2,
        "target_hours": 24,
        "horizons_per_zone": 24,
    }


def test_build_forecast_documents_is_deterministic_for_same_inputs() -> None:
    _, first = build_documents()
    _, second = build_documents()
    assert first == second


def test_build_forecast_documents_rejects_missing_origin_or_target() -> None:
    series = make_series()
    model = fit_seasonal_profile(
        series,
        fit_start_index=0,
        fit_end_index=100,
        params=ModelParams(),
    )
    with pytest.raises(ForecastPublicationError, match="origine absente"):
        build_forecast_documents(series, model, origin=datetime(2024, 1, 1))
    with pytest.raises(ForecastPublicationError, match="heures cibles absentes"):
        build_forecast_documents(
            series,
            model,
            origin=datetime(2025, 11, 1, 23),
            horizon=2,
        )


def test_validate_forecast_documents_detects_contract_violations() -> None:
    series, documents = build_documents()
    targets = sorted({doc["target_hour"] for doc in documents})

    missing_field = copy.deepcopy(documents)
    del missing_field[0]["model_type"]
    with pytest.raises(ForecastPublicationError, match="Champs manquants"):
        validate_forecast_documents(missing_field)

    negative = copy.deepcopy(documents)
    negative[0]["predicted_pickups"] = -1.0
    with pytest.raises(ForecastPublicationError, match="predicted_pickups invalide"):
        validate_forecast_documents(negative)

    bad_horizon = copy.deepcopy(documents)
    bad_horizon[0]["horizon_hour"] = 25
    with pytest.raises(ForecastPublicationError, match="horizon_hour invalide"):
        validate_forecast_documents(bad_horizon)

    bad_id = copy.deepcopy(documents)
    bad_id[0]["_id"] = "wrong-id"
    with pytest.raises(ForecastPublicationError, match="_id non conforme"):
        validate_forecast_documents(bad_id)

    inconsistent = copy.deepcopy(documents)
    inconsistent[-1]["model_type"] = "other_type"
    with pytest.raises(ForecastPublicationError, match="incohérent"):
        validate_forecast_documents(inconsistent)

    with pytest.raises(ForecastPublicationError, match="Couverture incomplète"):
        validate_forecast_documents(documents[:-1])

    with pytest.raises(ForecastPublicationError, match="Zones publiées"):
        validate_forecast_documents(
            documents, expected_zones=[4, 161, 999], expected_targets=targets
        )

    bad_bool_horizon = copy.deepcopy(documents)
    bad_bool_horizon[0]["horizon_hour"] = True
    with pytest.raises(ForecastPublicationError, match="horizon_hour invalide"):
        validate_forecast_documents(bad_bool_horizon)

    bad_zone_type = copy.deepcopy(documents)
    bad_zone_type[0]["pickup_location_id"] = "4"
    with pytest.raises(ForecastPublicationError, match="pickup_location_id invalide"):
        validate_forecast_documents(bad_zone_type)

    bad_timezone = copy.deepcopy(documents)
    bad_timezone[0]["timezone"] = "UTC"
    with pytest.raises(ForecastPublicationError, match="timezone incohérente"):
        validate_forecast_documents(bad_timezone)

    with pytest.raises(ForecastPublicationError, match="Aucun document"):
        validate_forecast_documents([])


def test_build_forecast_documents_rejects_lag_source_after_origin() -> None:
    series = make_series()
    # Avec un lag de 1 h, la cible 2025-11-01T01:00 utilise 00:00 (> origine 23:00) : fuite.
    model = fit_seasonal_profile(
        series,
        fit_start_index=0,
        fit_end_index=len(series.hours) - 25,
        params=ModelParams(
            alpha_zone_hour=1.0,
            alpha_zone_hour_dow=1.0,
            weekly_lag_weight=0.3,
            lag_hours=1,
        ),
    )
    with pytest.raises(ForecastPublicationError, match="fuite"):
        build_forecast_documents(series, model, origin=FORECAST_ORIGIN)


def test_plan_publication_insert_noop_refuse_and_explicit_replace() -> None:
    _, documents = build_documents()
    with pytest.raises(ForecastPublicationError, match="Aucun document"):
        plan_publication([], [])
    empty = plan_publication([], documents)
    assert empty["action"] == "insert"
    assert len(empty["ids_to_write"]) == len(documents)

    # Réexécution avec horodatages neufs : contenu métier identique -> no-op.
    _, rerun = build_documents(
        forecast_timestamp="2026-12-31T13:00:00Z",
        generated_at="2026-12-31T13:00:00Z",
    )
    noop = plan_publication(documents, rerun)
    assert noop["action"] == "noop"
    assert noop["ids_to_write"] == []
    assert noop["skipped"] == len(documents)

    # Contenu métier différent : refus sans écrasement silencieux.
    _, changed = build_documents(
        forecast_timestamp="2026-12-31T13:00:00Z",
        generated_at="2026-12-31T13:00:00Z",
    )
    changed[0]["predicted_pickups"] = changed[0]["predicted_pickups"] + 1.0
    with pytest.raises(ForecastPublicationError, match="Publication refusée"):
        plan_publication(documents, changed)

    replaced = plan_publication(documents, changed, replace_existing=True)
    assert replaced["action"] == "replace"
    assert replaced["ids_to_write"] == [doc["_id"] for doc in changed]

    # Clés différentes (ex. nouvelle origine) : refus sans remplacement explicite.
    extra = copy.deepcopy(documents)
    extra[0]["_id"] = "yellow_2025_v001|seasonal_blend_v1|2025-11-02T00:00|4"
    with pytest.raises(ForecastPublicationError, match="Publication refusée"):
        plan_publication(documents, extra)
