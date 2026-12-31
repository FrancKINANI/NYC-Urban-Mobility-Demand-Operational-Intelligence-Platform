"""Validation des paramètres d'API et règle de variation D-12."""
from __future__ import annotations

import re
from datetime import date, timedelta

from src.core.errors import AppError

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MODEL_VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")

MAX_RANGE_DAYS = 31
RUNS_LIMIT_DEFAULT = 20
RUNS_LIMIT_MAX = 100
OD_LIMIT_DEFAULT = 100
OD_LIMIT_MAX = 500
MAX_PAGE = 100
ZONE_MIN = 1
ZONE_MAX = 265
ALLOWED_GRANULARITIES = ("hour", "day")
D12_REFERENCE_THRESHOLD = 20


def _invalid(field: str, reason: str, **extra: object) -> AppError:
    details = {"field": field, "reason": reason}
    details.update(extra)
    return AppError(400, "INVALID_PARAMETER", f"Paramètre '{field}' invalide.", details)


def parse_iso_date(value: str, field: str) -> date:
    if not isinstance(value, str) or not ISO_DATE_RE.match(value):
        raise _invalid(field, "expected_iso_date_YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise _invalid(field, "invalid_calendar_date") from exc


def validate_period(from_raw: str, to_raw: str) -> tuple[date, date]:
    from_date = parse_iso_date(from_raw, "from")
    to_date = parse_iso_date(to_raw, "to")
    if from_date > to_date:
        raise _invalid("from", "from_after_to", to=to_raw)
    duration_days = (to_date - from_date).days + 1
    if duration_days > MAX_RANGE_DAYS:
        raise _invalid(
            "to", "range_exceeds_max_days", max_days=MAX_RANGE_DAYS,
            requested_days=duration_days,
        )
    return from_date, to_date


def validate_zone_id(value: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not (ZONE_MIN <= value <= ZONE_MAX):
        raise _invalid(field, "zone_id_out_of_range", min=ZONE_MIN, max=ZONE_MAX)
    return value


def validate_granularity(value: str) -> str:
    if value not in ALLOWED_GRANULARITIES:
        raise _invalid(
            "granularity", "not_allowed", allowed=list(ALLOWED_GRANULARITIES)
        )
    return value


def validate_limit(value: int, maximum: int, field: str = "limit") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > maximum:
        raise _invalid(field, "limit_out_of_range", min=1, max=maximum)
    return value


def validate_page(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > MAX_PAGE:
        raise _invalid("page", "page_out_of_range", min=1, max=MAX_PAGE)
    return value


def validate_model_version(value: str) -> str:
    if not isinstance(value, str) or not MODEL_VERSION_RE.match(value):
        raise _invalid(
            "model_version",
            "invalid_format",
            pattern="[A-Za-z0-9][A-Za-z0-9_.-]{0,63}",
        )
    return value


def normalize_borough(raw_value: str, borough_map: dict[str, str]) -> str:
    key = raw_value.strip().lower()
    if not key or key not in borough_map:
        raise _invalid(
            "borough", "not_in_reference", allowed=sorted(borough_map.keys())
        )
    return borough_map[key]


def previous_period(from_date: date, to_date: date) -> tuple[date, date]:
    duration_days = (to_date - from_date).days + 1
    previous_to = from_date - timedelta(days=1)
    previous_from = previous_to - timedelta(days=duration_days - 1)
    return previous_from, previous_to


def compute_period_variation(current_pickups: int, previous_pickups: int) -> dict:
    """Règle D-12 : référence nulle → null ; < 20 pickups → pourcentage masqué."""
    if previous_pickups <= 0:
        return {
            "variation_pct": None,
            "variation_pct_masked": False,
            "mask_reason": "REFERENCE_ZERO",
        }
    if previous_pickups < D12_REFERENCE_THRESHOLD:
        return {
            "variation_pct": None,
            "variation_pct_masked": True,
            "mask_reason": "REFERENCE_BELOW_THRESHOLD_20",
        }
    variation = (current_pickups - previous_pickups) / previous_pickups * 100.0
    return {
        "variation_pct": round(variation, 2),
        "variation_pct_masked": False,
        "mask_reason": None,
    }
