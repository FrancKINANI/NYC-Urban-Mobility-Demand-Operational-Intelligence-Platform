from __future__ import annotations

from datetime import datetime

import numpy as np
import pytest

from src.forecasting.series import (
    LOW_VOLUME_TOTAL_THRESHOLD,
    build_series,
    inspect_series,
    wall_hours,
)


def _hours(start: datetime, end: datetime) -> list[datetime]:
    return wall_hours(start, end)


def test_wall_hours_handles_dst_spring_forward_and_fall_back() -> None:
    spring = wall_hours(datetime(2025, 3, 9), datetime(2025, 3, 9, 23))
    assert len(spring) == 23
    assert datetime(2025, 3, 9, 2) not in spring
    assert datetime(2025, 3, 9, 1) in spring
    assert datetime(2025, 3, 9, 3) in spring

    fall = wall_hours(datetime(2025, 11, 2), datetime(2025, 11, 2, 23))
    assert len(fall) == 24
    assert sum(1 for hour in fall if hour.hour == 1) == 1

    normal = wall_hours(datetime(2025, 1, 1), datetime(2025, 1, 1, 23))
    assert len(normal) == 24


def test_wall_hours_rejects_inverted_range() -> None:
    with pytest.raises(ValueError):
        wall_hours(datetime(2025, 1, 2), datetime(2025, 1, 1))


def test_build_series_keeps_missing_cells_as_nan_never_zero() -> None:
    hours = _hours(datetime(2025, 1, 1), datetime(2025, 1, 1, 2))
    series = build_series(
        [
            {
                "hour_start": "2025-01-01T00:00:00",
                "pickup_location_id": 4,
                "pickup_count": 10,
            },
            {
                "hour_start": "2025-01-01T02:00:00",
                "pickup_location_id": 161,
                "pickup_count": 0,
            },
        ],
        zones=[4, 161],
        hours=hours,
        dataset_version="ds",
        run_id="run",
    )
    assert series.shape == (2, 3)
    assert series.values[0, 0] == 10.0
    assert np.isnan(series.values[0, 1])
    assert np.isnan(series.values[0, 2])
    assert np.isnan(series.values[1, 0])
    assert series.values[1, 2] == 0.0
    assert series.documents_loaded == 2
    assert series.zero_observations == 1
    observed = series.observed_mask
    assert observed.sum() == 2
    assert not observed[0, 1]


def test_build_series_rejects_duplicates_and_invalid_values() -> None:
    hours = _hours(datetime(2025, 1, 1), datetime(2025, 1, 1, 1))
    base = {
        "hour_start": "2025-01-01T00:00:00",
        "pickup_location_id": 4,
        "pickup_count": 10,
    }
    with pytest.raises(ValueError, match="doublon"):
        build_series(
            [base, dict(base)],
            zones=[4],
            hours=hours,
            dataset_version="ds",
            run_id="run",
        )
    with pytest.raises(ValueError, match="pickup_count"):
        build_series(
            [{**base, "pickup_count": -1}],
            zones=[4],
            hours=hours,
            dataset_version="ds",
            run_id="run",
        )
    with pytest.raises(ValueError, match="hors grille"):
        build_series(
            [{**base, "hour_start": "2025-01-01T02:00:00"}],
            zones=[4],
            hours=hours,
            dataset_version="ds",
            run_id="run",
        )
    with pytest.raises(ValueError, match="pickup_location_id"):
        build_series(
            [{**base, "pickup_location_id": 999}],
            zones=[4],
            hours=hours,
            dataset_version="ds",
            run_id="run",
        )


def test_inspect_series_reports_coverage_dst_and_low_volume_zones() -> None:
    hours = wall_hours(datetime(2025, 3, 9), datetime(2025, 3, 9, 23))
    records = [
        {
            "hour_start": "2025-03-09T00:00:00",
            "pickup_location_id": 4,
            "pickup_count": 150,
        },
        {
            "hour_start": "2025-03-09T03:00:00",
            "pickup_location_id": 99,
            "pickup_count": 2,
        },
    ]
    series = build_series(
        records,
        zones=[4, 99],
        hours=hours,
        dataset_version="ds",
        run_id="run",
    )
    audit = inspect_series(series)
    assert audit["hours"] == 23
    assert audit["hours_per_day_min"] == 23
    assert audit["dst_spring_forward_2025_03_09"] == {
        "hours": 23,
        "missing_hours": ["02:00"],
    }
    assert audit["expected_cells"] == 46
    assert audit["observed_cells"] == 2
    assert audit["missing_cells"] == 44
    assert audit["missing_policy"].startswith("NaN")
    assert audit["low_volume_threshold_total_pickups"] == LOW_VOLUME_TOTAL_THRESHOLD
    assert [zone["pickup_location_id"] for zone in audit["low_volume_zones"]] == [99]
    assert audit["hourly_profile"][2]["observed_cells"] == 0
    assert audit["hourly_profile"][2]["mean_pickups"] is None
