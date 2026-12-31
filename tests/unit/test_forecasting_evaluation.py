from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pytest

from src.forecasting.evaluation import (
    FORECAST_ORIGIN,
    HORIZON_HOURS,
    MODEL_VERSION,
    ModelParams,
    build_splits,
    fit_seasonal_profile,
    lag_source_indices,
    lagged_values,
    leakage_checks,
    low_volume_zone_ids,
    metrics,
    partition_data,
    per_zone_metrics,
    predict_candidate,
    select_hyperparameters,
    zone_metric_summary,
)
from src.forecasting.series import DemandSeries, wall_hours


def make_series(start: datetime, end: datetime, zones: list[int]) -> DemandSeries:
    hours = wall_hours(start, end)
    values = np.full((len(zones), len(hours)), np.nan, dtype=np.float64)
    rng = np.random.default_rng(42)
    for row, zone in enumerate(zones):
        for col, hour in enumerate(hours):
            if rng.random() < 0.8:
                values[row, col] = float((zone % 7) + hour.hour + hour.weekday() * 2)
    return DemandSeries(
        zones=list(zones),
        hours=hours,
        values=values,
        dataset_version="ds",
        run_id="run",
        documents_loaded=int(np.isfinite(values).sum()),
    )


def test_build_splits_is_strictly_chronological_and_contiguous() -> None:
    series = make_series(datetime(2025, 1, 1), datetime(2025, 12, 31, 23), [4])
    splits = build_splits(series.hours)
    train, validation, test = splits["train"], splits["validation"], splits["test"]
    assert train.start == datetime(2025, 1, 1)
    assert train.end == datetime(2025, 8, 31, 23)
    assert validation.start == datetime(2025, 9, 1)
    assert validation.end == datetime(2025, 10, 31, 23)
    assert test.start == datetime(2025, 11, 1)
    assert test.end == datetime(2025, 12, 31, 23)
    assert train.end_index < validation.start_index
    assert validation.end_index < test.start_index
    assert validation.start_index == train.end_index + 1
    assert test.start_index == validation.end_index + 1
    assert train.n_hours + validation.n_hours + test.n_hours == len(series.hours)


def test_build_splits_rejects_missing_boundaries() -> None:
    series = make_series(datetime(2025, 1, 1), datetime(2025, 10, 31, 23), [4])
    with pytest.raises(ValueError, match="borne de split absente"):
        build_splits(series.hours)


def test_lag_sources_are_strictly_past_and_missing_sources_stay_nan() -> None:
    series = make_series(datetime(2025, 1, 1), datetime(2025, 1, 10, 23), [4, 161])
    for lag in (24, 168):
        source = lag_source_indices(series.hours, lag)
        valid = source >= 0
        assert np.all(source[valid] < np.arange(len(series.hours))[valid])
        assert np.any(~valid)  # début de série sans historique
    source = lag_source_indices(series.hours, 24)
    lagged = lagged_values(series.values, source)
    assert np.isnan(lagged[:, 0]).all()
    assert np.isnan(lagged[0, source < 0]).all()
    finite_target = np.isfinite(series.values[0, 30])
    if finite_target:
        assert lagged[0, 30] == series.values[0, source[30]]


def test_partition_common_mask_requires_target_and_both_lags() -> None:
    series = make_series(datetime(2025, 1, 1), datetime(2025, 12, 31, 23), [4, 161])
    splits = build_splits(series.hours)
    lag24 = lag_source_indices(series.hours, 24)
    lag168 = lag_source_indices(series.hours, 168)
    validation = partition_data(series, splits["validation"], lag24, lag168)
    expected = (
        np.isfinite(validation.y)
        & np.isfinite(validation.lag24)
        & np.isfinite(validation.lag168)
    )
    assert np.array_equal(validation.common_mask, expected)
    assert int(validation.common_mask.sum()) <= int(validation.observed_mask.sum())


def test_metrics_mae_rmse_and_empty_mask() -> None:
    y = np.array([[1.0, 2.0], [3.0, 4.0]])
    pred = np.array([[2.0, 2.0], [1.0, 4.0]])
    mask = np.array([[True, True], [True, False]])
    result = metrics(y, pred, mask)
    assert result["n"] == 3
    assert result["mae"] == pytest.approx((1 + 0 + 2) / 3, abs=1e-6)
    assert result["rmse"] == pytest.approx(((1 + 0 + 4) / 3) ** 0.5, abs=1e-6)
    empty = metrics(y, pred, np.zeros_like(mask))
    assert empty == {"n": 0, "mae": None, "rmse": None}


def test_seasonal_profile_is_deterministic_and_lag_fallback_uses_profile() -> None:
    series = make_series(datetime(2025, 1, 1), datetime(2025, 12, 31, 23), [4, 161])
    splits = build_splits(series.hours)
    train = splits["train"]
    params = ModelParams(alpha_zone_hour=2.0, alpha_zone_hour_dow=2.0, weekly_lag_weight=0.3)
    model_a = fit_seasonal_profile(
        series, fit_start_index=train.start_index, fit_end_index=train.end_index, params=params
    )
    model_b = fit_seasonal_profile(
        series, fit_start_index=train.start_index, fit_end_index=train.end_index, params=params
    )
    assert np.array_equal(model_a.profile, model_b.profile)
    assert np.all(model_a.profile >= 0)
    assert model_a.train_observed_cells == int(np.isfinite(series.values[:, : train.end_index + 1]).sum())

    # Première cible de la série : aucun lag disponible -> repli exact sur le profil.
    target = np.array([0], dtype=np.int32)
    lag_source = lag_source_indices(series.hours, 168)
    candidate = predict_candidate(model_a, series.hours, series.values, target, lag_source)
    hour = series.hours[0]
    assert candidate.lag_weekly[0, 0] is np.nan or np.isnan(candidate.lag_weekly[0, 0])
    assert candidate.prediction[0, 0] == pytest.approx(
        model_a.profile[0, hour.hour, hour.weekday()]
    )
    assert np.all(candidate.prediction >= 0)


def test_low_volume_zones_and_zone_summary() -> None:
    series = make_series(datetime(2025, 1, 1), datetime(2025, 12, 31, 23), [4, 161])
    splits = build_splits(series.hours)
    lag24 = lag_source_indices(series.hours, 24)
    lag168 = lag_source_indices(series.hours, 168)
    validation = partition_data(series, splits["validation"], lag24, lag168)
    series.values[1, :] = np.where(
        np.isfinite(series.values[1, :]), 0.5, np.nan
    )
    low = low_volume_zone_ids(validation, series.zones)
    assert 161 in low and 4 not in low
    rows = per_zone_metrics(validation, validation.lag24, series.zones)
    summary = zone_metric_summary(rows)
    assert summary["evaluated_zones"] == len(rows)
    assert summary["median_mae"] is not None
    assert summary["worst_zone"]["pickup_location_id"] in series.zones


def test_hyperparameter_selection_uses_validation_only() -> None:
    series = make_series(datetime(2025, 1, 1), datetime(2025, 12, 31, 23), [4, 161])
    splits = build_splits(series.hours)
    lag24 = lag_source_indices(series.hours, 24)
    lag168 = lag_source_indices(series.hours, 168)
    validation = partition_data(series, splits["validation"], lag24, lag168)
    selection = select_hyperparameters(series, validation)
    assert selection["grid_size"] > 1
    assert selection["selected"]["weekly_lag_weight"] in {0.0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7}
    assert selection["selection_metric"] == "validation_mae_common_mask"
    # Le test ne doit pas avoir été consulté : le meilleur MAE de la grille est celui sélectionné.
    best_mae = min(entry["validation_mae"] for entry in selection["grid"])
    assert selection["selected_validation_metrics"]["mae"] == best_mae


def test_leakage_checks_pass_and_detect_future_fit() -> None:
    series = make_series(datetime(2025, 1, 1), datetime(2025, 12, 31, 23), [4])
    splits = build_splits(series.hours)
    train = splits["train"]
    lag24 = lag_source_indices(series.hours, 24)
    lag168 = lag_source_indices(series.hours, 168)
    model = fit_seasonal_profile(
        series,
        fit_start_index=train.start_index,
        fit_end_index=train.end_index,
        params=ModelParams(),
    )
    checks = leakage_checks(series, splits, lag24, lag168, model)
    assert checks["all_passed"] is True
    assert checks["model_fit_range"]["end_index"] == train.end_index
    assert checks["validation_start_index"] == train.end_index + 1

    leaky_model = fit_seasonal_profile(
        series,
        fit_start_index=train.start_index,
        fit_end_index=train.end_index + 1,
        params=ModelParams(),
    )
    leaky = leakage_checks(series, splits, lag24, lag168, leaky_model)
    assert leaky["all_passed"] is False
    assert leaky["checks"]["model_fit_ends_before_validation"] is False


def test_forecast_origin_and_horizon_are_documented_constants() -> None:
    assert FORECAST_ORIGIN == datetime(2025, 10, 31, 23, 0, 0)
    assert HORIZON_HOURS == 24
    assert MODEL_VERSION == "seasonal_blend_v1"
    assert FORECAST_ORIGIN + timedelta(hours=HORIZON_HOURS) == datetime(2025, 11, 1, 23, 0, 0)
