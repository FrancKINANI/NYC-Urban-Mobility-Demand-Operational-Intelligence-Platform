from __future__ import annotations

from datetime import date

import pytest

from src.core.errors import AppError
from src.services.validation import (
    compute_period_variation,
    normalize_borough,
    parse_iso_date,
    previous_period,
    validate_granularity,
    validate_limit,
    validate_page,
    validate_period,
    validate_zone_id,
)


def test_parse_iso_date_accepts_only_strict_calendar_dates() -> None:
    assert parse_iso_date("2025-01-31", "from") == date(2025, 1, 31)
    for invalid in ("20250131", "2025-1-1", "2025-02-30", "31/01/2025", ""):
        with pytest.raises(AppError) as exc:
            parse_iso_date(invalid, "from")
        assert exc.value.status_code == 400
        assert exc.value.code == "INVALID_PARAMETER"
        assert exc.value.details["field"] == "from"


def test_validate_period_checks_order_and_max_range() -> None:
    assert validate_period("2025-01-01", "2025-01-31") == (
        date(2025, 1, 1), date(2025, 1, 31)
    )
    with pytest.raises(AppError) as exc:
        validate_period("2025-01-02", "2025-01-01")
    assert exc.value.details["reason"] == "from_after_to"

    with pytest.raises(AppError) as exc:
        validate_period("2025-01-01", "2025-02-01")
    assert exc.value.details["reason"] == "range_exceeds_max_days"
    assert exc.value.details["max_days"] == 31


def test_zone_granularity_limit_and_page_bounds() -> None:
    assert validate_zone_id(1, "zone_id") == 1
    assert validate_zone_id(265, "zone_id") == 265
    for invalid in (0, 266, -1):
        with pytest.raises(AppError) as exc:
            validate_zone_id(invalid, "zone_id")
        assert exc.value.status_code == 400

    assert validate_granularity("hour") == "hour"
    assert validate_granularity("day") == "day"
    with pytest.raises(AppError) as exc:
        validate_granularity("minute")
    assert exc.value.details["allowed"] == ["hour", "day"]

    assert validate_limit(1, 100) == 1
    assert validate_limit(100, 100) == 100
    for invalid in (0, 101, -5):
        with pytest.raises(AppError):
            validate_limit(invalid, 100)

    assert validate_page(1) == 1
    assert validate_page(100) == 100
    for invalid in (0, 101, -1):
        with pytest.raises(AppError):
            validate_page(invalid)


def test_borough_normalization_uses_reference_case_insensitively() -> None:
    borough_map = {"manhattan": "Manhattan", "staten island": "Staten Island", "n/a": "N/A"}
    assert normalize_borough("  MANHATTAN ", borough_map) == "Manhattan"
    assert normalize_borough("staten island", borough_map) == "Staten Island"
    with pytest.raises(AppError) as exc:
        normalize_borough("Boston", borough_map)
    assert exc.value.status_code == 400
    assert exc.value.details["field"] == "borough"


def test_previous_period_has_same_duration_and_ends_before_current() -> None:
    assert previous_period(date(2025, 1, 8), date(2025, 1, 14)) == (
        date(2025, 1, 1), date(2025, 1, 7)
    )
    assert previous_period(date(2025, 1, 1), date(2025, 1, 1)) == (
        date(2024, 12, 31), date(2024, 12, 31)
    )


def test_period_variation_d12_rules() -> None:
    zero = compute_period_variation(100, 0)
    assert zero == {
        "variation_pct": None,
        "variation_pct_masked": False,
        "mask_reason": "REFERENCE_ZERO",
    }
    low = compute_period_variation(100, 19)
    assert low["variation_pct"] is None
    assert low["variation_pct_masked"] is True
    assert low["mask_reason"] == "REFERENCE_BELOW_THRESHOLD_20"

    computed = compute_period_variation(150, 100)
    assert computed["variation_pct"] == 50.0
    assert computed["variation_pct_masked"] is False
    assert computed["mask_reason"] is None

    negative = compute_period_variation(50, 100)
    assert negative["variation_pct"] == -50.0
