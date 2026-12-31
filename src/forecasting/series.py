"""Séries horaires par zone depuis `demand_hourly_zone` (heures absentes ≠ zéro).

La grille temporelle est construite en heures murales `America/New_York` (D-06) :
l'heure inexistante du passage à l'heure d'été (ex. 2025-03-09 02:00) est absente
de la grille, et l'heure répétée d'automne (2025-11-02 01:00) est fusionnée dans
un seul bucket mural. Une cellule zone × heure sans document reste `NaN` : elle
n'est jamais assimilée à zéro pickup.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Iterator
from zoneinfo import ZoneInfo

import numpy as np
from pymongo.database import Database

TIMEZONE_NAME = "America/New_York"
NY_TZ = ZoneInfo(TIMEZONE_NAME)
UTC_TZ = ZoneInfo("UTC")

DEFAULT_SERIES_START = datetime(2025, 1, 1, 0, 0, 0)
DEFAULT_SERIES_END = datetime(2025, 12, 31, 23, 0, 0)
LOW_VOLUME_TOTAL_THRESHOLD = 100


def wall_hours(
    start: datetime,
    end: datetime,
    tz: ZoneInfo = NY_TZ,
) -> list[datetime]:
    """Heures murales existantes entre `start` et `end` inclus (naïves, heure locale)."""
    if start > end:
        raise ValueError("start doit précéder ou égaler end")
    hours: list[datetime] = []
    current = start
    while current <= end:
        aware = current.replace(tzinfo=tz, fold=0)
        roundtrip = aware.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
        if roundtrip == current:
            hours.append(current)
        current += timedelta(hours=1)
    return hours


@dataclass(frozen=True)
class DemandSeries:
    """Matrice zones × heures ; `NaN` = aucune observation (jamais zéro)."""

    zones: list[int]
    hours: list[datetime]
    values: np.ndarray
    dataset_version: str
    run_id: str
    documents_loaded: int
    zero_observations: int = 0

    @property
    def shape(self) -> tuple[int, int]:
        return int(self.values.shape[0]), int(self.values.shape[1])

    @property
    def observed_mask(self) -> np.ndarray:
        return np.isfinite(self.values)


def build_series(
    records: Iterable[dict[str, Any]],
    *,
    zones: list[int],
    hours: list[datetime],
    dataset_version: str,
    run_id: str,
) -> DemandSeries:
    """Construit la matrice à partir de documents `demand_hourly_zone`."""
    hour_index = {hour: index for index, hour in enumerate(hours)}
    zone_index = {zone: index for index, zone in enumerate(zones)}
    values = np.full((len(zones), len(hours)), np.nan, dtype=np.float64)
    loaded = 0
    zeros = 0
    for record in records:
        try:
            hour = datetime.fromisoformat(str(record["hour_start"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"hour_start invalide : {record.get('hour_start')!r}") from exc
        if hour not in hour_index:
            raise ValueError(f"heure hors grille murale : {hour.isoformat()}")
        zone = record.get("pickup_location_id")
        if isinstance(zone, bool) or not isinstance(zone, int) or zone not in zone_index:
            raise ValueError(f"pickup_location_id invalide ou hors série : {zone!r}")
        raw_count = record.get("pickup_count")
        if isinstance(raw_count, bool) or not isinstance(raw_count, (int, float)):
            raise ValueError(f"pickup_count invalide pour {zone}/{hour.isoformat()}")
        count = float(raw_count)
        if not np.isfinite(count) or count < 0:
            raise ValueError(f"pickup_count négatif ou non fini pour {zone}/{hour.isoformat()}")
        row = zone_index[zone]
        col = hour_index[hour]
        if np.isfinite(values[row, col]):
            raise ValueError(
                f"doublon (zone, heure) : {zone}/{hour.isoformat()}"
            )
        values[row, col] = count
        loaded += 1
        if count == 0:
            zeros += 1
    return DemandSeries(
        zones=list(zones),
        hours=list(hours),
        values=values,
        dataset_version=dataset_version,
        run_id=run_id,
        documents_loaded=loaded,
        zero_observations=zeros,
    )


def load_demand_series(
    db: Database,
    *,
    dataset_version: str,
    run_id: str,
    start: datetime = DEFAULT_SERIES_START,
    end: datetime = DEFAULT_SERIES_END,
    batch_size: int = 50_000,
) -> DemandSeries:
    """Charge uniquement la collection agrégée `demand_hourly_zone` (jamais les lignes brutes)."""
    collection = db["demand_hourly_zone"]
    match = {"dataset_version": dataset_version, "run_id": run_id}
    zones = sorted(int(zone) for zone in collection.distinct("pickup_location_id", match))
    hours = wall_hours(start, end)
    projection = {
        "_id": 0,
        "hour_start": 1,
        "pickup_location_id": 1,
        "pickup_count": 1,
    }
    cursor: Iterator[dict[str, Any]] = collection.find(match, projection).batch_size(
        batch_size
    )
    return build_series(
        cursor,
        zones=zones,
        hours=hours,
        dataset_version=dataset_version,
        run_id=run_id,
    )


def inspect_series(series: DemandSeries) -> dict[str, Any]:
    """Statistiques d'audit : couverture, heures absentes, DST, saisonnalité, zones faibles."""
    values = series.values
    observed = series.observed_mask
    n_zones, n_hours = series.shape
    expected_cells = n_zones * n_hours
    observed_cells = int(observed.sum())

    hours_per_day: dict[str, list[str]] = {}
    for hour in series.hours:
        day = hour.date().isoformat()
        hours_per_day.setdefault(day, []).append(hour.strftime("%H:%M"))
    non_standard_days = [
        {"date": day, "hours": len(hour_list), "missing_hours": _missing_hours(hour_list)}
        for day, hour_list in sorted(hours_per_day.items())
        if len(hour_list) != 24
    ]

    per_zone_hours = observed.sum(axis=1)
    per_zone_totals = np.nansum(values, axis=1)
    zone_stats = [
        {
            "pickup_location_id": int(zone),
            "observed_hours": int(per_zone_hours[index]),
            "total_pickups": float(per_zone_totals[index]),
        }
        for index, zone in enumerate(series.zones)
    ]
    low_volume = [
        stat
        for stat in zone_stats
        if stat["total_pickups"] < LOW_VOLUME_TOTAL_THRESHOLD
    ]
    top_zones = sorted(
        zone_stats, key=lambda stat: (-stat["total_pickups"], stat["pickup_location_id"])
    )[:10]

    hour_slots = np.array([hour.hour for hour in series.hours])
    weekdays = np.array([hour.weekday() for hour in series.hours])
    hourly_profile = []
    for hour_of_day in range(24):
        column_mask = (hour_slots == hour_of_day)[None, :] & observed
        values_sel = values[column_mask]
        hourly_profile.append(
            {
                "hour": hour_of_day,
                "observed_cells": int(column_mask.sum()),
                "mean_pickups": float(values_sel.mean()) if values_sel.size else None,
            }
        )
    weekday_profile = []
    weekday_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    for day_of_week in range(7):
        column_mask = (weekdays == day_of_week)[None, :] & observed
        values_sel = values[column_mask]
        weekday_profile.append(
            {
                "weekday": weekday_names[day_of_week],
                "observed_cells": int(column_mask.sum()),
                "mean_pickups": float(values_sel.mean()) if values_sel.size else None,
            }
        )

    return {
        "dataset_version": series.dataset_version,
        "run_id": series.run_id,
        "documents_loaded": series.documents_loaded,
        "zero_observations": series.zero_observations,
        "zones": n_zones,
        "hours": n_hours,
        "first_hour": series.hours[0].isoformat() if series.hours else None,
        "last_hour": series.hours[-1].isoformat() if series.hours else None,
        "days": len(hours_per_day),
        "expected_cells": expected_cells,
        "observed_cells": observed_cells,
        "missing_cells": expected_cells - observed_cells,
        "coverage_ratio": round(observed_cells / expected_cells, 6) if expected_cells else 0.0,
        "missing_policy": "NaN (heure absente jamais assimilée à zéro)",
        "hours_per_day_min": min(len(v) for v in hours_per_day.values()),
        "hours_per_day_max": max(len(v) for v in hours_per_day.values()),
        "non_standard_days": non_standard_days,
        "dst_spring_forward_2025_03_09": {
            "hours": len(hours_per_day.get("2025-03-09", [])),
            "missing_hours": _missing_hours(hours_per_day.get("2025-03-09", [])),
        },
        "dst_fall_back_2025_11_02": {
            "hours": len(hours_per_day.get("2025-11-02", [])),
            "note": "heure 01:00 répétée fusionnée dans un seul bucket mural (D-06)",
        },
        "zone_observed_hours": {
            "min": int(per_zone_hours.min()) if n_zones else 0,
            "median": float(np.median(per_zone_hours)) if n_zones else 0.0,
            "max": int(per_zone_hours.max()) if n_zones else 0,
        },
        "low_volume_threshold_total_pickups": LOW_VOLUME_TOTAL_THRESHOLD,
        "low_volume_zones": low_volume,
        "top_zones": top_zones,
        "hourly_profile": hourly_profile,
        "weekday_profile": weekday_profile,
    }


def _missing_hours(present: list[str]) -> list[str]:
    expected = [f"{hour:02d}:00" for hour in range(24)]
    present_set = set(present)
    return [hour for hour in expected if hour not in present_set]
