"""Validation temporelle rolling-origin (Mission 014.1, R-020..R-023).

Paramètres **figés** issus de la sélection validation Mission 014
(`alpha_zone_hour=1.0`, `alpha_zone_hour_dow=1.0`, `weekly_lag_weight=0.3`,
`lag_hours=168`) : aucune réutilisation du test final pour re-sélectionner.
Chaque fenêtre ajuste le profil sur `[2025-01-01, origine]` puis prédit les
24 heures strictement postérieures à l'origine ; les baselines A/B, le profil
seul et le blend sont comparés sur le même masque commun.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import numpy as np

from src.forecasting.evaluation import (
    HORIZON_HOURS,
    MODEL_VERSION,
    ModelParams,
    fit_seasonal_profile,
    lag_source_indices,
    lagged_values,
    metrics,
    predict_candidate,
)
from src.forecasting.series import TIMEZONE_NAME, DemandSeries

FROZEN_PARAMS = ModelParams(
    alpha_zone_hour=1.0,
    alpha_zone_hour_dow=1.0,
    weekly_lag_weight=0.3,
    lag_hours=168,
)
DEFAULT_ORIGIN_START = datetime(2025, 2, 5, 23, 0, 0)
DEFAULT_ORIGIN_END = datetime(2025, 12, 15, 23, 0, 0)
# Pas de 10 jours (non multiple de 7) pour couvrir tous les jours de la semaine.
DEFAULT_STEP_DAYS = 10
PEAK_HOURS = frozenset({7, 8, 9, 16, 17, 18, 19})
VOLUME_LOW_THRESHOLD = 1000.0
VOLUME_HIGH_THRESHOLD = 10000.0
PREDICTION_NAMES = (
    "baseline_naive_t24",
    "baseline_seasonal_t168",
    "profile_only",
    "candidate_seasonal_blend",
)


def rolling_origins(
    hours: list[datetime],
    *,
    start: datetime = DEFAULT_ORIGIN_START,
    end: datetime = DEFAULT_ORIGIN_END,
    step_days: int = DEFAULT_STEP_DAYS,
) -> list[datetime]:
    """Origines espacées de `step_days` dont les 24 cibles existent dans la grille."""
    if step_days <= 0:
        raise ValueError("step_days doit être strictement positif")
    hour_set = set(hours)
    origins: list[datetime] = []
    current = start
    while current <= end:
        if current in hour_set:
            targets = [current + timedelta(hours=h) for h in range(1, HORIZON_HOURS + 1)]
            if all(target in hour_set for target in targets):
                origins.append(current)
        current += timedelta(days=step_days)
    return origins


def evaluate_rolling_origin(
    series: DemandSeries,
    *,
    params: ModelParams = FROZEN_PARAMS,
    origins: list[datetime] | None = None,
) -> dict[str, Any]:
    hour_index = {hour: index for index, hour in enumerate(series.hours)}
    if origins is None:
        origins = rolling_origins(series.hours)
    if not origins:
        raise ValueError("aucune origine rolling-origin évaluable")
    lag24_source = lag_source_indices(series.hours, 24)
    lag168_source = lag_source_indices(series.hours, 168)
    lag24_full = lagged_values(series.values, lag24_source)
    lag168_full = lagged_values(series.values, lag168_source)

    windows: list[dict[str, Any]] = []
    y_parts: list[np.ndarray] = []
    common_parts: list[np.ndarray] = []
    observed_parts: list[np.ndarray] = []
    pred_parts: dict[str, list[np.ndarray]] = {name: [] for name in PREDICTION_NAMES}
    zone_parts: list[np.ndarray] = []
    hour_parts: list[np.ndarray] = []
    leakage_violations: list[str] = []
    leakage_checks = {
        "fit_ends_at_origin": True,
        "targets_strictly_after_origin": True,
        "lag24_sources_not_after_origin": True,
        "lag168_sources_not_after_origin": True,
    }

    for origin in origins:
        if origin not in hour_index:
            raise ValueError(f"origine absente de la grille : {origin.isoformat()}")
        origin_index = hour_index[origin]
        target_hours = [
            origin + timedelta(hours=step) for step in range(1, HORIZON_HOURS + 1)
        ]
        missing = [hour.isoformat() for hour in target_hours if hour not in hour_index]
        if missing:
            raise ValueError(f"cibles absentes de la grille pour {origin.isoformat()} : {missing}")
        target_indices = np.array(
            [hour_index[hour] for hour in target_hours], dtype=np.int32
        )

        model = fit_seasonal_profile(
            series,
            fit_start_index=0,
            fit_end_index=origin_index,
            params=params,
        )
        candidate = predict_candidate(
            model,
            series.hours,
            series.values,
            target_indices,
            lag168_source,
        )
        y = series.values[:, target_indices]
        lag24 = lag24_full[:, target_indices]
        lag168 = lag168_full[:, target_indices]
        predictions = {
            "baseline_naive_t24": lag24,
            "baseline_seasonal_t168": lag168,
            "profile_only": candidate.profile,
            "candidate_seasonal_blend": candidate.prediction,
        }
        observed = np.isfinite(y)
        common = observed & np.isfinite(lag24) & np.isfinite(lag168)

        if model.fit_end_index != origin_index:
            leakage_checks["fit_ends_at_origin"] = False
            leakage_violations.append(f"{origin.isoformat()}: fit_end != origin")
        if not bool(np.all(target_indices > origin_index)):
            leakage_checks["targets_strictly_after_origin"] = False
            leakage_violations.append(f"{origin.isoformat()}: cible <= origine")
        for name, source in (("lag24_sources_not_after_origin", lag24_source),
                             ("lag168_sources_not_after_origin", lag168_source)):
            sources = source[target_indices]
            if not bool(np.all(sources <= origin_index)):
                leakage_checks[name] = False
                leakage_violations.append(f"{origin.isoformat()}: {name}")

        windows.append(
            {
                "origin": origin.isoformat(),
                "target_start": target_hours[0].isoformat(),
                "target_end": target_hours[-1].isoformat(),
                "fit_start": series.hours[model.fit_start_index].isoformat(),
                "fit_end": series.hours[model.fit_end_index].isoformat(),
                "fit_observed_cells": model.train_observed_cells,
                "observed_ratio": round(float(observed.mean()), 6),
                "common_mask_cells": int(common.sum()),
                "metrics_common_mask": {
                    name: metrics(y, prediction, common)
                    for name, prediction in predictions.items()
                },
            }
        )

        y_parts.append(y.ravel())
        common_parts.append(common.ravel())
        observed_parts.append(observed.ravel())
        for name in PREDICTION_NAMES:
            pred_parts[name].append(predictions[name].ravel())
        zone_parts.append(np.repeat(np.asarray(series.zones, dtype=np.int32), HORIZON_HOURS))
        hour_parts.append(np.tile(np.array(target_hours, dtype=object), len(series.zones)))

    y_flat = np.concatenate(y_parts)
    common_flat = np.concatenate(common_parts)
    observed_flat = np.concatenate(observed_parts)
    pred_flat = {name: np.concatenate(parts) for name, parts in pred_parts.items()}
    zone_flat = np.concatenate(zone_parts)
    hour_flat = np.concatenate(hour_parts)

    months = np.array([hour.month for hour in hour_flat], dtype=np.int32)
    weekdays = np.array([hour.weekday() for hour in hour_flat], dtype=np.int32)
    hour_of_day = np.array([hour.hour for hour in hour_flat], dtype=np.int32)
    is_weekend = weekdays >= 5
    is_peak = (~is_weekend) & np.isin(hour_of_day, list(PEAK_HOURS))
    is_off_peak_weekday = (~is_weekend) & (~is_peak)

    def segment(mask: np.ndarray) -> dict[str, Any]:
        return {
            "n": int((common_flat & mask).sum()),
            "metrics": {
                name: metrics(y_flat, pred, common_flat & mask)
                for name, pred in pred_flat.items()
            },
        }

    zone_total = np.zeros(len(series.zones), dtype=np.float64)
    zone_position = {int(zone): index for index, zone in enumerate(series.zones)}
    for index, zone in enumerate(series.zones):
        zone_mask = (zone_flat == zone) & np.isfinite(y_flat)
        zone_total[index] = float(np.nansum(y_flat[zone_mask]))
    low_zones = [int(series.zones[i]) for i in range(len(series.zones)) if zone_total[i] < VOLUME_LOW_THRESHOLD]
    high_zones = [int(series.zones[i]) for i in range(len(series.zones)) if zone_total[i] >= VOLUME_HIGH_THRESHOLD]
    mid_zones = [
        int(series.zones[i])
        for i in range(len(series.zones))
        if VOLUME_LOW_THRESHOLD <= zone_total[i] < VOLUME_HIGH_THRESHOLD
    ]

    def _zone_mask(zone_ids: list[int]) -> np.ndarray:
        allowed = set(zone_ids)
        return np.fromiter(
            (int(zone) in allowed for zone in zone_flat),
            dtype=bool,
            count=len(zone_flat),
        )

    is_low_zone = _zone_mask(low_zones)
    is_mid_zone = _zone_mask(mid_zones)
    is_high_zone = _zone_mask(high_zones)

    def zones_segment(zone_ids: list[int]) -> dict[str, Any]:
        mask = _zone_mask(zone_ids)
        return {"zones": len(zone_ids), **segment(mask)}

    month_rows = [
        {"month": f"2025-{month:02d}", **segment(months == month)}
        for month in sorted(set(int(value) for value in months))
    ]
    day_type_rows = [
        {"day_type": "weekend", **segment(is_weekend)},
        {"day_type": "weekday", **segment(~is_weekend)},
    ]
    hour_period_rows = [
        {"period": "peak_weekday", **segment(is_peak)},
        {"period": "off_peak_weekday", **segment(is_off_peak_weekday)},
        {"period": "weekend", **segment(is_weekend)},
    ]

    all_observed_metrics = {
        name: metrics(y_flat, pred, observed_flat & np.isfinite(pred))
        for name, pred in pred_flat.items()
    }

    def _bias_stats(y: np.ndarray, pred: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
        """Statistiques d'erreur signée (pred - observé ; positif = surestimation)."""
        y_sel = y[mask]
        p_sel = pred[mask]
        n = int(mask.sum())
        if n == 0:
            return {"n": 0, "mae": None, "rmse": None, "bias": None, "median_error": None}
        diff = p_sel - y_sel
        return {
            "n": n,
            "mae": round(float(np.mean(np.abs(diff))), 6),
            "rmse": round(float(np.sqrt(np.mean(diff ** 2))), 6),
            "bias": round(float(np.mean(diff)), 6),
            "median_error": round(float(np.median(diff)), 6),
        }

    # --- Diagnostics R-022 : couverture, biais, comportement sur demande nulle ---
    total_cells = int(y_flat.size)
    observed_cells = int(observed_flat.sum())
    coverage_by_method = {
        name: {
            "finite_predictions_all_cells": int(np.isfinite(pred).sum()),
            "total_target_cells": total_cells,
            "coverage_all_cells_ratio": round(float(np.isfinite(pred).mean()), 6),
            "finite_predictions_observed_cells": int(
                (np.isfinite(pred) & observed_flat).sum()
            ),
            "observed_target_cells": observed_cells,
            "coverage_observed_cells_ratio": round(
                float((np.isfinite(pred) & observed_flat).sum() / observed_cells), 6
            )
            if observed_cells
            else None,
        }
        for name, pred in pred_flat.items()
    }
    bias_all_observed = {
        name: _bias_stats(y_flat, pred, observed_flat & np.isfinite(pred))
        for name, pred in pred_flat.items()
    }
    bias_by_volume_tier = {
        tier: {
            name: _bias_stats(y_flat, pred, common_flat & tier_mask)
            for name, pred in pred_flat.items()
        }
        for tier, tier_mask in (
            ("low", is_low_zone),
            ("medium", is_mid_zone),
            ("high", is_high_zone),
        )
    }
    bias_by_day_type = {
        "weekday": {
            name: _bias_stats(y_flat, pred, common_flat & (~is_weekend))
            for name, pred in pred_flat.items()
        },
        "weekend": {
            name: _bias_stats(y_flat, pred, common_flat & is_weekend)
            for name, pred in pred_flat.items()
        },
    }

    def _prediction_profile(pred: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
        values = pred[mask]
        finite = values[np.isfinite(values)]
        n = int(finite.size)
        return {
            "cells": int(mask.sum()),
            "predicted_finite_cells": n,
            "predicted_gt_zero": int((finite > 0).sum()) if n else 0,
            "share_predicted_gt_zero": round(float((finite > 0).mean()), 6) if n else None,
            "mean_prediction": round(float(finite.mean()), 6) if n else None,
            "p95_prediction": round(float(np.percentile(finite, 95)), 6) if n else None,
        }

    def _low_demand_profile(pred: np.ndarray, threshold: float) -> dict[str, Any]:
        mask = observed_flat & (y_flat <= threshold) & np.isfinite(pred)
        n = int(mask.sum())
        if n == 0:
            return {
                "n": 0,
                "mean_observed": None,
                "mean_prediction": None,
                "bias": None,
                "mae": None,
                "predicted_gt_zero": 0,
                "share_predicted_gt_zero": None,
            }
        diff = pred[mask] - y_flat[mask]
        return {
            "n": n,
            "mean_observed": round(float(y_flat[mask].mean()), 6),
            "mean_prediction": round(float(pred[mask].mean()), 6),
            "bias": round(float(diff.mean()), 6),
            "mae": round(float(np.mean(np.abs(diff))), 6),
            "predicted_gt_zero": int((pred[mask] > 0).sum()),
            "share_predicted_gt_zero": round(float((pred[mask] > 0).mean()), 6),
        }

    observed_values = y_flat[observed_flat]
    unobserved_mask = ~observed_flat
    low_zone_mask = is_low_zone
    off_peak_weekday = is_off_peak_weekday
    low_volume_diagnostics = {
        "definition": (
            "zones faible volume = total observé < "
            f"{VOLUME_LOW_THRESHOLD:.0f} pickups sur les cibles rolling-origin ; "
            "aucune cellule observée à 0 pickup n'existe dans la source publiée "
            "(les heures sans pickup sont absentes de demand_hourly_zone) ; "
            "le comportement sur heures creuses est donc mesuré via les cellules "
            "observées à 1-2 pickups et via les cellules cibles non observées, "
            "qui reçoivent néanmoins une prédiction finie"
        ),
        "coverage_observed_cells": {
            name: coverage_by_method[name] for name in PREDICTION_NAMES
        },
        "bias_all_observed_targets": bias_all_observed,
        "bias_by_volume_tier": bias_by_volume_tier,
        "bias_by_day_type": bias_by_day_type,
        "observed_value_profile": {
            "observed_cells": observed_cells,
            "min_observed": int(observed_values.min()) if observed_cells else None,
            "median_observed": round(float(np.median(observed_values)), 6)
            if observed_cells
            else None,
            "observed_zero_cells": int((observed_values == 0).sum()),
            "observed_le_1_cells": int((observed_values <= 1).sum()),
            "share_observed_le_1": round(float((observed_values <= 1).mean()), 6)
            if observed_cells
            else None,
            "share_observed_le_2": round(float((observed_values <= 2).mean()), 6)
            if observed_cells
            else None,
            "share_observed_le_5": round(float((observed_values <= 5).mean()), 6)
            if observed_cells
            else None,
        },
        "low_demand_cells_le_1": {
            name: _low_demand_profile(pred, 1.0) for name, pred in pred_flat.items()
        },
        "low_demand_cells_le_2": {
            name: _low_demand_profile(pred, 2.0) for name, pred in pred_flat.items()
        },
        "unobserved_target_cells": {
            "count": int(unobserved_mask.sum()),
            "share_of_all_target_cells": round(float(unobserved_mask.mean()), 6),
            "all_zones": {
                name: _prediction_profile(pred, unobserved_mask)
                for name, pred in pred_flat.items()
            },
            "low_volume_zones": {
                name: _prediction_profile(pred, unobserved_mask & low_zone_mask)
                for name, pred in pred_flat.items()
            },
        },
        "off_peak_weekday_low_volume": {
            name: _bias_stats(
                y_flat, pred, common_flat & low_zone_mask & off_peak_weekday
            )
            for name, pred in pred_flat.items()
        },
        "off_peak_weekday_low_volume_predictions": {
            name: _prediction_profile(pred, low_zone_mask & off_peak_weekday)
            for name, pred in pred_flat.items()
        },
    }

    return {
        "manifest_type": "forecast_rolling_origin_validation",
        "dataset_version": series.dataset_version,
        "run_id": series.run_id,
        "timezone": TIMEZONE_NAME,
        "model": {
            "model_version": MODEL_VERSION,
            "params": params.to_dict(),
            "parameters_source": (
                "figés depuis la sélection validation Mission 014 "
                "(aucune nouvelle sélection, test final non utilisé)"
            ),
        },
        "design": {
            "origin_start": origins[0].isoformat(),
            "origin_end": origins[-1].isoformat(),
            "origin_count": len(origins),
            "step_days": DEFAULT_STEP_DAYS,
            "horizon_hours": HORIZON_HOURS,
            "fit_mode": "expanding window [2025-01-01, origine] puis cibles strictement postérieures",
            "common_mask": "cible observée ET lags t-24 h ET t-168 h observés",
            "peak_weekday_definition": (
                "lundi-vendredi, heures murales 07-09 et 16-19 ; "
                "off_peak_weekday = reste des heures en semaine ; weekend = samedi-dimanche"
            ),
            "volume_tier_definition": (
                f"total observé par zone sur les heures cibles rolling-origin : "
                f"low < {VOLUME_LOW_THRESHOLD:.0f}, medium < {VOLUME_HIGH_THRESHOLD:.0f}, "
                f"high >= {VOLUME_HIGH_THRESHOLD:.0f} pickups"
            ),
            "volume_tier_zones": {
                "low": len(low_zones),
                "medium": len(mid_zones),
                "high": len(high_zones),
            },
        },
        "leakage_checks": {
            "checks": leakage_checks,
            "violations": leakage_violations,
            "all_passed": all(leakage_checks.values()) and not leakage_violations,
            "windows_checked": len(origins),
        },
        "windows": windows,
        "aggregate_common_mask": {
            "n": int(common_flat.sum()),
            "metrics": {
                name: metrics(y_flat, pred, common_flat)
                for name, pred in pred_flat.items()
            },
            "metrics_all_observed_targets": all_observed_metrics,
        },
        "segments": {
            "month": month_rows,
            "day_type": day_type_rows,
            "hour_period": hour_period_rows,
            "volume_tier": {
                "low": zones_segment(low_zones),
                "medium": zones_segment(mid_zones),
                "high": zones_segment(high_zones),
            },
        },
        "diagnostics_low_volume": low_volume_diagnostics,
    }
