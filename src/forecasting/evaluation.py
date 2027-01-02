"""Split chronologique, baselines naïves, modèle candidat et métriques (D-11)."""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

import numpy as np

from src.forecasting.series import DemandSeries

# Bornes chronologiques strictes (heures murales America/New_York).
TRAIN_START = datetime(2025, 1, 1, 0, 0, 0)
TRAIN_END = datetime(2025, 8, 31, 23, 0, 0)
VALIDATION_START = datetime(2025, 9, 1, 0, 0, 0)
VALIDATION_END = datetime(2025, 10, 31, 23, 0, 0)
TEST_START = datetime(2025, 11, 1, 0, 0, 0)
TEST_END = datetime(2025, 12, 31, 23, 0, 0)

# Fenêtre publiée : prévision rétrospective à 24 h au premier jour du test,
# à partir du modèle entraîné sur le train uniquement (aucune fuite).
FORECAST_ORIGIN = datetime(2025, 10, 31, 23, 0, 0)
FORECAST_TARGET_START = datetime(2025, 11, 1, 0, 0, 0)
HORIZON_HOURS = 24

MODEL_VERSION = "seasonal_blend_v1"
MODEL_TYPE = "seasonal_profile_blend"
MODEL_TYPE_LABEL = "profil saisonnier hiérarchique zone×heure×jour + lag hebdomadaire (t-168 h)"
# Mission 015 : modèle retenu après validation indépendante (R-021).
MODEL_VERSION_V2 = "seasonal_blend_v2"
MODEL_TYPE_V2 = "seasonal_two_lag_blend"
MODEL_TYPE_LABEL_V2 = (
    "profil saisonnier hiérarchique + lags t-24 h et t-168 h à poids fixes "
    "(0,6 / 0,1 / 0,3), repli pondéré si un lag est absent"
)
DEFAULT_MODEL_VERSION = MODEL_VERSION_V2
LOW_VOLUME_PICKUPS_THRESHOLD = 1000.0


@dataclass(frozen=True)
class Split:
    name: str
    start: datetime
    end: datetime
    start_index: int
    end_index: int

    @property
    def n_hours(self) -> int:
        return self.end_index - self.start_index + 1

    @property
    def indices(self) -> np.ndarray:
        return np.arange(self.start_index, self.end_index + 1, dtype=np.int32)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "start_index": self.start_index,
            "end_index": self.end_index,
            "n_hours": self.n_hours,
        }


def build_splits(hours: list[datetime]) -> dict[str, Split]:
    """Découpe le calendrier en train → validation → test sans chevauchement."""
    hour_index = {hour: index for index, hour in enumerate(hours)}
    boundaries = {
        "train": (TRAIN_START, TRAIN_END),
        "validation": (VALIDATION_START, VALIDATION_END),
        "test": (TEST_START, TEST_END),
    }
    splits: dict[str, Split] = {}
    for name, (start, end) in boundaries.items():
        if start not in hour_index or end not in hour_index:
            raise ValueError(f"borne de split absente de la grille : {name}")
        start_index = hour_index[start]
        end_index = hour_index[end]
        if start_index > end_index:
            raise ValueError(f"split vide ou inversé : {name}")
        splits[name] = Split(name, start, end, start_index, end_index)

    train, validation, test = splits["train"], splits["validation"], splits["test"]
    if not (train.end_index < validation.start_index <= validation.end_index < test.start_index):
        raise ValueError("les splits doivent être strictement chronologiques")
    if validation.start_index != train.end_index + 1:
        raise ValueError("trou entre train et validation")
    if test.start_index != validation.end_index + 1:
        raise ValueError("trou entre validation et test")
    if train.start_index != 0 or test.end_index != len(hours) - 1:
        raise ValueError("les splits doivent couvrir toute la grille")
    return splits


def lag_source_indices(hours: list[datetime], lag_hours: int) -> np.ndarray:
    """Indice source de `t - lag_hours` sur la grille murale, ou -1 si l'heure n'existe pas."""
    if lag_hours <= 0:
        raise ValueError("lag_hours doit être strictement positif")
    hour_index = {hour: index for index, hour in enumerate(hours)}
    source = np.full(len(hours), -1, dtype=np.int32)
    for index, hour in enumerate(hours):
        previous = hour - timedelta(hours=lag_hours)
        source[index] = hour_index.get(previous, -1)
    if np.any(source >= np.arange(len(hours), dtype=np.int32)):
        raise ValueError("un lag pointe vers une heure future ou elle-même")
    return source


def lagged_values(values: np.ndarray, source_indices: np.ndarray) -> np.ndarray:
    """Décale la matrice ; une source absente donne `NaN` (jamais zéro)."""
    lagged = np.full(values.shape, np.nan, dtype=np.float64)
    valid = source_indices >= 0
    if np.any(valid):
        lagged[:, valid] = values[:, source_indices[valid]]
    return lagged


@dataclass(frozen=True)
class PartitionData:
    split: Split
    y: np.ndarray
    lag24: np.ndarray
    lag168: np.ndarray
    observed_mask: np.ndarray
    common_mask: np.ndarray

    @property
    def coverage_common(self) -> float:
        return float(self.common_mask.mean()) if self.common_mask.size else 0.0

    @property
    def coverage_observed(self) -> float:
        return float(self.observed_mask.mean()) if self.observed_mask.size else 0.0


def partition_data(
    series: DemandSeries,
    split: Split,
    lag24_source: np.ndarray,
    lag168_source: np.ndarray,
) -> PartitionData:
    sl = slice(split.start_index, split.end_index + 1)
    y = series.values[:, sl]
    lag24 = lagged_values(series.values, lag24_source)[:, sl]
    lag168 = lagged_values(series.values, lag168_source)[:, sl]
    observed_mask = np.isfinite(y)
    # Même ensemble d'observations pour comparer baseline A, baseline B et candidat.
    common_mask = observed_mask & np.isfinite(lag24) & np.isfinite(lag168)
    return PartitionData(split, y, lag24, lag168, observed_mask, common_mask)


def metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    mask: np.ndarray,
) -> dict[str, Any]:
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "mae": None, "rmse": None}
    errors = y_true[mask] - y_pred[mask]
    return {
        "n": n,
        "mae": round(float(np.mean(np.abs(errors))), 6),
        "rmse": round(float(np.sqrt(np.mean(errors**2))), 6),
    }


def per_zone_metrics(
    partition: PartitionData,
    prediction: np.ndarray,
    zones: list[int],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, zone in enumerate(zones):
        row_mask = partition.common_mask[index]
        n = int(row_mask.sum())
        if n == 0:
            continue
        errors = partition.y[index, row_mask] - prediction[index, row_mask]
        rows.append(
            {
                "pickup_location_id": int(zone),
                "n": n,
                "mae": round(float(np.mean(np.abs(errors))), 6),
                "rmse": round(float(np.sqrt(np.mean(errors**2))), 6),
            }
        )
    return rows


def zone_metric_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"evaluated_zones": 0, "median_mae": None, "p90_mae": None, "max_mae": None, "worst_zone": None}
    maes = np.array([row["mae"] for row in rows], dtype=np.float64)
    worst = max(rows, key=lambda row: row["mae"])
    return {
        "evaluated_zones": len(rows),
        "median_mae": round(float(np.median(maes)), 6),
        "p90_mae": round(float(np.percentile(maes, 90)), 6),
        "max_mae": round(float(np.max(maes)), 6),
        "worst_zone": {
            "pickup_location_id": worst["pickup_location_id"],
            "mae": worst["mae"],
        },
    }


def low_volume_zone_ids(partition: PartitionData, zones: list[int]) -> list[int]:
    totals = np.nansum(partition.y, axis=1)
    return [
        int(zones[index])
        for index in range(len(zones))
        if float(totals[index]) < LOW_VOLUME_PICKUPS_THRESHOLD
    ]


def subset_metrics(
    partition: PartitionData,
    predictions: dict[str, np.ndarray],
    zones: list[int],
    zone_subset: list[int] | None = None,
) -> dict[str, Any]:
    mask = partition.common_mask
    if zone_subset is not None:
        allowed = set(zone_subset)
        row_mask = np.array([zone in allowed for zone in zones], dtype=bool)
        mask = mask & row_mask[:, None]
    return {
        "zones": len(zone_subset) if zone_subset is not None else len(zones),
        "n": int(mask.sum()),
        **{
            name: metrics(partition.y, prediction, mask)
            for name, prediction in predictions.items()
        },
    }


def monthly_breakdown(
    partition: PartitionData,
    hours: list[datetime],
    predictions: dict[str, np.ndarray],
) -> list[dict[str, Any]]:
    split_hours = hours[partition.split.start_index : partition.split.end_index + 1]
    months = sorted({(hour.year, hour.month) for hour in split_hours})
    rows: list[dict[str, Any]] = []
    for year, month in months:
        month_mask = np.array(
            [(hour.year == year and hour.month == month) for hour in split_hours],
            dtype=bool,
        )
        mask = partition.common_mask & month_mask[None, :]
        rows.append(
            {
                "month": f"{year:04d}-{month:02d}",
                **{
                    name: metrics(partition.y, prediction, mask)
                    for name, prediction in predictions.items()
                },
            }
        )
    return rows


@dataclass(frozen=True)
class ModelParams:
    alpha_zone_hour: float = 2.0
    alpha_zone_hour_dow: float = 2.0
    weekly_lag_weight: float = 0.3
    lag_hours: int = 168

    def to_dict(self) -> dict[str, Any]:
        return {
            "alpha_zone_hour": self.alpha_zone_hour,
            "alpha_zone_hour_dow": self.alpha_zone_hour_dow,
            "weekly_lag_weight": self.weekly_lag_weight,
            "lag_hours": self.lag_hours,
        }


@dataclass(frozen=True)
class FittedForecastModel:
    params: ModelParams
    zones: list[int]
    profile: np.ndarray  # (zones, 24, 7)
    zone_mean: np.ndarray  # (zones,)
    zone_hour: np.ndarray  # (zones, 24)
    global_mean: float
    fit_start_index: int
    fit_end_index: int
    train_observed_cells: int


def fit_seasonal_profile(
    series: DemandSeries,
    *,
    fit_start_index: int,
    fit_end_index: int,
    params: ModelParams,
) -> FittedForecastModel:
    """Ajuste le profil hiérarchique zone×heure×jour sur la seule plage fournie."""
    if fit_start_index < 0 or fit_end_index >= len(series.hours) or fit_start_index > fit_end_index:
        raise ValueError("plage d'entraînement invalide")
    train_values = series.values[:, fit_start_index : fit_end_index + 1]
    train_hours = series.hours[fit_start_index : fit_end_index + 1]
    observed = np.isfinite(train_values)
    zero_filled = np.where(observed, train_values, 0.0)
    n_zones = len(series.zones)
    hour_slots = np.array([hour.hour for hour in train_hours], dtype=np.int32)
    dow_slots = np.array([hour.weekday() for hour in train_hours], dtype=np.int32)

    zh_sum = np.zeros((n_zones, 24), dtype=np.float64)
    zh_count = np.zeros((n_zones, 24), dtype=np.float64)
    for hour_of_day in range(24):
        columns = hour_slots == hour_of_day
        if not np.any(columns):
            continue
        zh_sum[:, hour_of_day] = zero_filled[:, columns].sum(axis=1)
        zh_count[:, hour_of_day] = observed[:, columns].sum(axis=1)

    zhd_sum = np.zeros((n_zones, 24, 7), dtype=np.float64)
    zhd_count = np.zeros((n_zones, 24, 7), dtype=np.float64)
    for hour_of_day in range(24):
        for day_of_week in range(7):
            columns = (hour_slots == hour_of_day) & (dow_slots == day_of_week)
            if not np.any(columns):
                continue
            zhd_sum[:, hour_of_day, day_of_week] = zero_filled[:, columns].sum(axis=1)
            zhd_count[:, hour_of_day, day_of_week] = observed[:, columns].sum(axis=1)

    zone_sum = zero_filled.sum(axis=1)
    zone_count = observed.sum(axis=1)
    global_mean = float(train_values[observed].mean()) if observed.any() else 0.0
    zone_mean = np.where(zone_count > 0, zone_sum / np.maximum(zone_count, 1), global_mean)
    zone_hour = (zh_sum + params.alpha_zone_hour * zone_mean[:, None]) / (
        zh_count + params.alpha_zone_hour
    )
    profile = (zhd_sum + params.alpha_zone_hour_dow * zone_hour[:, :, None]) / (
        zhd_count + params.alpha_zone_hour_dow
    )
    return FittedForecastModel(
        params=params,
        zones=list(series.zones),
        profile=profile,
        zone_mean=zone_mean,
        zone_hour=zone_hour,
        global_mean=global_mean,
        fit_start_index=fit_start_index,
        fit_end_index=fit_end_index,
        train_observed_cells=int(observed.sum()),
    )


@dataclass(frozen=True)
class CandidatePrediction:
    profile: np.ndarray
    lag_weekly: np.ndarray
    prediction: np.ndarray


def predict_candidate(
    model: FittedForecastModel,
    hours: list[datetime],
    values: np.ndarray,
    target_indices: np.ndarray,
    lag_source: np.ndarray,
) -> CandidatePrediction:
    """Profil saisonnier + lag hebdomadaire (repli sur le profil si lag absent)."""
    target_indices = np.asarray(target_indices, dtype=np.int32)
    profile = np.empty((len(model.zones), len(target_indices)), dtype=np.float64)
    for column, index in enumerate(target_indices):
        hour = hours[int(index)]
        profile[:, column] = model.profile[:, hour.hour, hour.weekday()]
    lag_full = lagged_values(values, lag_source)
    lag_weekly = lag_full[:, target_indices]
    weight = model.params.weekly_lag_weight
    blend = np.where(
        np.isfinite(lag_weekly),
        (1.0 - weight) * profile + weight * lag_weekly,
        profile,
    )
    prediction = np.clip(blend, 0.0, None)
    return CandidatePrediction(profile=profile, lag_weekly=lag_weekly, prediction=prediction)


@dataclass(frozen=True)
class TwoLagBlendParams:
    """Poids fixes du blend `seasonal_blend_v2` (figés avant l'évaluation finale)."""

    profile_weight: float = 0.6
    lag24_weight: float = 0.1
    lag168_weight: float = 0.3
    alpha_zone_hour: float = 1.0
    alpha_zone_hour_dow: float = 1.0

    def __post_init__(self) -> None:
        weights = (self.profile_weight, self.lag24_weight, self.lag168_weight)
        if any(weight < 0.0 for weight in weights):
            raise ValueError("les poids du blend v2 doivent être positifs ou nuls")
        if abs(sum(weights) - 1.0) > 1e-9:
            raise ValueError("les poids du blend v2 doivent sommer à 1")

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_weight": self.profile_weight,
            "lag24_weight": self.lag24_weight,
            "lag168_weight": self.lag168_weight,
            "alpha_zone_hour": self.alpha_zone_hour,
            "alpha_zone_hour_dow": self.alpha_zone_hour_dow,
            "fallback_policy": "renormalisation sur composantes disponibles, sinon profil",
        }


@dataclass(frozen=True)
class TwoLagPrediction:
    profile: np.ndarray
    lag24: np.ndarray
    lag168: np.ndarray
    prediction: np.ndarray


def predict_seasonal_blend_v2(
    model: FittedForecastModel,
    hours: list[datetime],
    values: np.ndarray,
    target_indices: np.ndarray,
    lag24_source: np.ndarray,
    lag168_source: np.ndarray,
    params: TwoLagBlendParams = TwoLagBlendParams(),
) -> TwoLagPrediction:
    """Blend profil + lags t-24 h et t-168 h, sans fuite et sans zéro implicite.

    Si un lag est absent (`NaN` ou source hors grille), les poids sont
    renormalisés sur les composantes finies disponibles ; si aucun lag n'est
    disponible, la prédiction retombe sur le profil. Une valeur absente n'est
    jamais remplacée par zéro.
    """
    target_indices = np.asarray(target_indices, dtype=np.int32)
    profile = np.empty((len(model.zones), len(target_indices)), dtype=np.float64)
    for column, index in enumerate(target_indices):
        hour = hours[int(index)]
        profile[:, column] = model.profile[:, hour.hour, hour.weekday()]
    lag24 = lagged_values(values, lag24_source)[:, target_indices]
    lag168 = lagged_values(values, lag168_source)[:, target_indices]
    available = np.stack(
        [
            np.ones_like(profile, dtype=bool),
            np.isfinite(lag24),
            np.isfinite(lag168),
        ]
    )
    values_stack = np.stack(
        [
            profile,
            np.where(np.isfinite(lag24), lag24, 0.0),
            np.where(np.isfinite(lag168), lag168, 0.0),
        ]
    )
    weight_vector = np.array(
        [params.profile_weight, params.lag24_weight, params.lag168_weight],
        dtype=np.float64,
    ).reshape(3, 1, 1)
    effective = np.where(available, weight_vector, 0.0)
    weight_sum = effective.sum(axis=0)
    fallback = weight_sum <= 0.0
    if np.any(fallback):
        effective[0, fallback] = 1.0
        weight_sum = np.where(fallback, 1.0, weight_sum)
    blended = (effective * values_stack).sum(axis=0) / weight_sum
    prediction = np.clip(blended, 0.0, None)
    return TwoLagPrediction(
        profile=profile,
        lag24=lag24,
        lag168=lag168,
        prediction=prediction,
    )


def select_hyperparameters(
    series: DemandSeries,
    validation: PartitionData,
) -> dict[str, Any]:
    """Sélection sur la validation uniquement (le test n'intervient pas)."""
    grid: list[dict[str, Any]] = []
    best: dict[str, Any] | None = None
    target_indices = validation.split.indices
    alpha_grid = [(1.0, 1.0), (2.0, 2.0), (5.0, 5.0), (10.0, 10.0), (2.0, 5.0), (5.0, 2.0)]
    weight_grid = [0.0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
    lag_source = lag_source_indices(series.hours, 168)
    train_end_index = series.hours.index(TRAIN_END)
    for alpha_zh, alpha_zhd in alpha_grid:
        base_params = ModelParams(alpha_zone_hour=alpha_zh, alpha_zone_hour_dow=alpha_zhd)
        model = fit_seasonal_profile(
            series,
            fit_start_index=0,
            fit_end_index=train_end_index,
            params=base_params,
        )
        for weight in weight_grid:
            params = ModelParams(
                alpha_zone_hour=alpha_zh,
                alpha_zone_hour_dow=alpha_zhd,
                weekly_lag_weight=weight,
            )
            model_with_weight = replace(model, params=params)
            candidate = predict_candidate(
                model_with_weight,
                series.hours,
                series.values,
                target_indices,
                lag_source,
            )
            score = metrics(validation.y, candidate.prediction, validation.common_mask)
            entry = {
                "alpha_zone_hour": alpha_zh,
                "alpha_zone_hour_dow": alpha_zhd,
                "weekly_lag_weight": weight,
                "validation_mae": score["mae"],
                "validation_rmse": score["rmse"],
                "n": score["n"],
            }
            grid.append(entry)
            if best is None or (
                entry["validation_mae"],
                entry["alpha_zone_hour"] + entry["alpha_zone_hour_dow"],
                entry["weekly_lag_weight"],
            ) < (
                best["validation_mae"],
                best["alpha_zone_hour"] + best["alpha_zone_hour_dow"],
                best["weekly_lag_weight"],
            ):
                best = entry
    assert best is not None
    selected_params = ModelParams(
        alpha_zone_hour=float(best["alpha_zone_hour"]),
        alpha_zone_hour_dow=float(best["alpha_zone_hour_dow"]),
        weekly_lag_weight=float(best["weekly_lag_weight"]),
    )
    return {
        "selection_metric": "validation_mae_common_mask",
        "selected": selected_params.to_dict(),
        "selected_validation_metrics": {
            "mae": best["validation_mae"],
            "rmse": best["validation_rmse"],
            "n": best["n"],
        },
        "grid_size": len(grid),
        "grid": grid,
    }


def leakage_checks(
    series: DemandSeries,
    splits: dict[str, Split],
    lag24_source: np.ndarray,
    lag168_source: np.ndarray,
    model: FittedForecastModel,
) -> dict[str, Any]:
    train, validation, test = splits["train"], splits["validation"], splits["test"]
    target_indices = np.arange(len(series.hours), dtype=np.int32)
    lag24_valid = lag24_source[lag24_source >= 0]
    lag168_valid = lag168_source[lag168_source >= 0]
    checks = {
        "train_before_validation": train.end_index < validation.start_index,
        "validation_before_test": validation.end_index < test.start_index,
        "contiguous_splits": (
            validation.start_index == train.end_index + 1
            and test.start_index == validation.end_index + 1
        ),
        "train_validation_test_disjoint": (
            len(set(train.indices) & set(validation.indices)) == 0
            and len(set(validation.indices) & set(test.indices)) == 0
            and len(set(train.indices) & set(test.indices)) == 0
        ),
        "model_fit_ends_before_validation": (
            model.fit_start_index == train.start_index
            and model.fit_end_index == train.end_index
            and model.fit_end_index < validation.start_index
        ),
        "model_fit_excludes_test": model.fit_end_index < test.start_index,
        "lag24_sources_strictly_before_targets": bool(
            np.all(lag24_valid < target_indices[lag24_source >= 0])
        ),
        "lag168_sources_strictly_before_targets": bool(
            np.all(lag168_valid < target_indices[lag168_source >= 0])
        ),
        "lag_sources_never_in_future": bool(
            np.all(lag24_valid < target_indices[lag24_source >= 0])
            and np.all(lag168_valid < target_indices[lag168_source >= 0])
        ),
    }
    return {
        "checks": checks,
        "all_passed": all(checks.values()),
        "model_fit_range": {
            "start": series.hours[model.fit_start_index].isoformat(),
            "end": series.hours[model.fit_end_index].isoformat(),
            "end_index": model.fit_end_index,
        },
        "validation_start_index": validation.start_index,
        "test_start_index": test.start_index,
    }
