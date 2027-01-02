"""Tests unitaires du modèle retenu `seasonal_blend_v2` (Mission 015, R-021)."""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pytest

from src.forecasting.evaluation import (
    MODEL_TYPE_V2,
    MODEL_VERSION_V2,
    ModelParams,
    TwoLagBlendParams,
    fit_seasonal_profile,
    lag_source_indices,
    predict_seasonal_blend_v2,
)
from src.forecasting.publish import build_forecast_documents
from src.forecasting.series import DemandSeries, wall_hours


def _series() -> DemandSeries:
    hours = wall_hours(datetime(2025, 1, 1), datetime(2025, 1, 31, 23))
    zones = [4, 161]
    values = np.full((len(zones), len(hours)), np.nan, dtype=np.float64)
    for row in range(len(zones)):
        for col, hour in enumerate(hours):
            values[row, col] = float(5 + row * 3 + hour.hour + hour.weekday())
    return DemandSeries(
        zones=zones,
        hours=hours,
        values=values,
        dataset_version="yellow_test_v001",
        run_id="run_test",
        documents_loaded=int(np.isfinite(values).sum()),
    )


def _model(series: DemandSeries, fit_end: int):
    return fit_seasonal_profile(
        series,
        fit_start_index=0,
        fit_end_index=fit_end,
        params=ModelParams(alpha_zone_hour=1.0, alpha_zone_hour_dow=1.0),
    )


def test_two_lag_params_validate_non_negative_sum_to_one() -> None:
    params = TwoLagBlendParams()
    assert params.to_dict()["profile_weight"] == 0.6
    assert params.to_dict()["lag24_weight"] == 0.1
    assert params.to_dict()["lag168_weight"] == 0.3
    with pytest.raises(ValueError, match="sommer"):
        TwoLagBlendParams(profile_weight=0.5, lag24_weight=0.1, lag168_weight=0.3)
    with pytest.raises(ValueError, match="positifs"):
        TwoLagBlendParams(profile_weight=-0.1, lag24_weight=0.8, lag168_weight=0.3)


def test_forecast_v2_combines_profile_and_both_lags_exactly() -> None:
    series = _series()
    model = _model(series, len(series.hours) - 25)
    lag24 = lag_source_indices(series.hours, 24)
    lag168 = lag_source_indices(series.hours, 168)
    target = np.array([len(series.hours) - 24], dtype=np.int32)
    result = predict_seasonal_blend_v2(
        model, series.hours, series.values, target, lag24, lag168
    )
    expected = np.clip(
        0.6 * result.profile + 0.1 * result.lag24 + 0.3 * result.lag168, 0.0, None
    )
    assert np.allclose(result.prediction, expected)
    assert np.all(result.prediction >= 0)
    assert np.isfinite(result.prediction).all()


def test_forecast_v2_missing_lag_falls_back_without_zero_fill() -> None:
    series = _series()
    model = _model(series, len(series.hours) - 25)
    target = np.array([len(series.hours) - 10, len(series.hours) - 9], dtype=np.int32)
    valid_source = np.arange(len(series.hours), dtype=np.int32) - 1
    missing_24 = np.full(len(series.hours), -1, dtype=np.int32)
    valid_168 = np.arange(len(series.hours), dtype=np.int32) - 168
    valid_168[valid_168 < 0] = -1

    partial = predict_seasonal_blend_v2(
        model, series.hours, series.values, target, missing_24, valid_168
    )
    expected_partial = np.clip(
        (0.6 * partial.profile + 0.3 * partial.lag168) / 0.9, 0.0, None
    )
    assert np.allclose(partial.prediction, expected_partial)
    assert np.isfinite(partial.lag24).sum() == 0

    no_lags = predict_seasonal_blend_v2(
        model,
        series.hours,
        series.values,
        target,
        missing_24,
        np.full(len(series.hours), -1, dtype=np.int32),
    )
    assert np.allclose(no_lags.prediction, no_lags.profile)
    assert np.all(np.isfinite(no_lags.prediction))
    assert np.all(no_lags.prediction >= 0)
    assert valid_source[0] == -1


def test_forecast_v2_is_deterministic_and_publishable() -> None:
    series = _series()
    model = _model(series, len(series.hours) - 25)
    lag24 = lag_source_indices(series.hours, 24)
    lag168 = lag_source_indices(series.hours, 168)
    origin = series.hours[len(series.hours) - 25]
    target_indices = np.arange(len(series.hours) - 24, len(series.hours), dtype=np.int32)
    first = predict_seasonal_blend_v2(
        model, series.hours, series.values, target_indices, lag24, lag168
    )
    second = predict_seasonal_blend_v2(
        model, series.hours, series.values, target_indices, lag24, lag168
    )
    assert np.array_equal(first.prediction, second.prediction)
    documents = build_forecast_documents(
        series,
        model,
        forecast_timestamp="2027-01-01T00:00:00Z",
        generated_at="2027-01-01T00:00:00Z",
        origin=origin,
        horizon=24,
        model_version=MODEL_VERSION_V2,
    )
    assert len(documents) == len(series.zones) * 24
    assert all(doc["model_version"] == MODEL_VERSION_V2 for doc in documents)
    assert all(doc["model_type"] == MODEL_TYPE_V2 for doc in documents)
    assert all(doc["model_params"]["profile_weight"] == 0.6 for doc in documents)
    stored = np.array(
        [
            [next(d for d in documents if d["pickup_location_id"] == zone and d["horizon_hour"] == h + 1)["predicted_pickups"] for h in range(24)]
            for zone in series.zones
        ]
    )
    expected = np.maximum(0.0, np.round(first.prediction, 3))
    assert np.allclose(stored, expected)
