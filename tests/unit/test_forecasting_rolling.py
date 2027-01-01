"""Tests unitaires de la validation rolling-origin (paramètres figés, sans fuite)."""
from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np

from src.forecasting.rolling_origin import (
    FROZEN_PARAMS,
    evaluate_rolling_origin,
    rolling_origins,
)
from src.forecasting.series import DemandSeries, wall_hours


def _series() -> DemandSeries:
    start = datetime(2025, 1, 1)
    end = datetime(2025, 2, 20, 23)
    hours = wall_hours(start, end)
    zones = [4, 161]
    values = np.full((len(zones), len(hours)), np.nan, dtype=np.float64)
    for row, zone in enumerate(zones):
        for col, hour in enumerate(hours):
            if (col + row) % 7 != 0:
                values[row, col] = float((zone % 10) + hour.hour + hour.weekday())
    return DemandSeries(
        zones=zones,
        hours=hours,
        values=values,
        dataset_version="yellow_test_v001",
        run_id="run_test",
        documents_loaded=int(np.isfinite(values).sum()),
    )


def test_rolling_origins_excludes_incomplete_target_windows() -> None:
    series = _series()
    origins = rolling_origins(series.hours, start=datetime(2025, 2, 5, 23), end=datetime(2025, 2, 15, 23), step_days=5)
    assert origins == [datetime(2025, 2, 5, 23), datetime(2025, 2, 10, 23), datetime(2025, 2, 15, 23)]


def test_evaluate_rolling_origin_is_frozen_and_leakage_free() -> None:
    series = _series()
    origins = [datetime(2025, 2, 5, 23), datetime(2025, 2, 10, 23)]
    report = evaluate_rolling_origin(series, params=FROZEN_PARAMS, origins=origins)
    assert report["leakage_checks"]["all_passed"] is True
    assert report["leakage_checks"]["windows_checked"] == 2
    assert report["model"]["model_version"] == "seasonal_blend_v1"
    assert report["model"]["params"] == FROZEN_PARAMS.to_dict()
    assert report["aggregate_common_mask"]["n"] > 0
    for window in report["windows"]:
        assert window["fit_end"] == window["origin"]
        assert window["target_start"] > window["origin"]
        for name in (
            "baseline_naive_t24",
            "baseline_seasonal_t168",
            "profile_only",
            "candidate_seasonal_blend",
        ):
            assert window["metrics_common_mask"][name]["n"] == window["common_mask_cells"]
    segments = report["segments"]
    assert {row["month"] for row in segments["month"]} == {"2025-02"}
    assert sum(row["n"] for row in segments["day_type"]) == report["aggregate_common_mask"]["n"]
    assert sum(tier["n"] for tier in segments["volume_tier"].values()) == report["aggregate_common_mask"]["n"]
    diagnostics = report["diagnostics_low_volume"]
    coverage = diagnostics["coverage_observed_cells"]
    assert coverage["candidate_seasonal_blend"]["coverage_observed_cells_ratio"] == 1.0
    assert coverage["profile_only"]["coverage_observed_cells_ratio"] == 1.0
    assert coverage["baseline_naive_t24"]["coverage_observed_cells_ratio"] <= 1.0
    assert "bias" in diagnostics["bias_all_observed_targets"]["candidate_seasonal_blend"]
    assert set(diagnostics["bias_by_volume_tier"]) == {"low", "medium", "high"}
    for method in (
        "baseline_naive_t24",
        "baseline_seasonal_t168",
        "profile_only",
        "candidate_seasonal_blend",
    ):
        assert method in diagnostics["low_demand_cells_le_1"]
        assert method in diagnostics["low_demand_cells_le_2"]
        assert method in diagnostics["unobserved_target_cells"]["low_volume_zones"]
        assert method in diagnostics["off_peak_weekday_low_volume"]
        assert method in diagnostics["off_peak_weekday_low_volume_predictions"]
    assert diagnostics["unobserved_target_cells"]["count"] >= 0
    assert diagnostics["observed_value_profile"]["observed_zero_cells"] >= 0
