#!/usr/bin/env python3
"""Mission 015 — Lot A : diagnostic, comparaison de candidats et rolling-origin (lecture seule).

Lit `demand_hourly_zone` du run actif dans MongoDB (aucune écriture) et produit :

- `forecast-segment-analysis.json` : diagnostic du test de décembre Mission 014
  (protocole exact figé, 744 h, masque commun n=97 160) par segment, biais,
  composantes et sensibilité au poids fixe ;
- `forecast-candidate-comparison.json` : comparaison de candidats sur validation
  indépendante (split validation + rolling-origin antérieur à décembre) et
  évaluation finale décembre ; aucun réglage sur décembre ;
- `forecast-rolling-origin.json` : rolling-origin journalier dense
  (2025-02-05 → 2025-12-30, 328 origines) avec réajustement expansif à l'origine,
  contrôles anti-leakage, métriques mensuelles et par fenêtre.

Le modèle retenu `seasonal_blend_v2` (profil + lags t-24 h et t-168 h à poids
fixes) est importé de `src/forecasting/evaluation.py`. Le candidat adaptatif
`adaptive_blend_candidate` est importé de `src/forecasting/adaptive.py`. Les
paramètres v1 sont figés depuis `reports/evidence/mission014/forecast-evaluation.json`.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.config import Settings  # noqa: E402
from src.forecasting.adaptive import (  # noqa: E402
    ADAPTIVE_MODEL_TYPE,
    ADAPTIVE_MODEL_TYPE_LABEL,
    ADAPTIVE_MODEL_VERSION,
    AdaptiveBlendParams,
    convex_weight_grid,
    predict_adaptive_blend,
)
from src.forecasting.evaluation import (  # noqa: E402
    MODEL_VERSION,
    MODEL_VERSION_V2,
    ModelParams,
    TwoLagBlendParams,
    predict_seasonal_blend_v2,
    PartitionData,
    Split,
    build_splits,
    fit_seasonal_profile,
    lag_source_indices,
    lagged_values,
    metrics,
    partition_data,
    predict_candidate,
)
from src.forecasting.series import load_demand_series  # noqa: E402

DEFAULT_OUTPUT_DIR = ROOT / "reports" / "evidence" / "mission015"
ORIGINAL_EVALUATION = ROOT / "reports" / "evidence" / "mission014" / "forecast-evaluation.json"
DEC_START = datetime(2025, 12, 1, 0, 0, 0)
DEC_END = datetime(2025, 12, 31, 23, 0, 0)
DEMAND_BUCKETS = (
    ("1-5", 1.0, 5.0),
    ("6-20", 6.0, 20.0),
    ("21-50", 21.0, 50.0),
    ("51-100", 51.0, 100.0),
    ("101+", 101.0, None),
)
STATIC_CANDIDATES = (
    "baseline_naive_t24",
    "baseline_seasonal_t168",
    "profile_only",
    "seasonal_blend_v1",
    MODEL_VERSION_V2,
    "blend_daily_lag",
)
ALL_CANDIDATES = (*STATIC_CANDIDATES, ADAPTIVE_MODEL_VERSION)
ADAPTIVE_PARAMS = AdaptiveBlendParams(window_days=28, grid_step=0.1)
TWO_LAG_PARAMS = TwoLagBlendParams()
DAILY_LAG_WEIGHTS = (0.7, 0.0, 0.3)  # profil + lag24


def _round(value: float | None) -> float | None:
    if value is None:
        return None
    return round(float(value), 6)


def _stats(y: np.ndarray, prediction: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "mae": None, "rmse": None, "mean_error": None}
    error = y[mask] - prediction[mask]
    bias = prediction[mask] - y[mask]
    return {
        "n": n,
        "mae": _round(float(np.mean(np.abs(error)))),
        "rmse": _round(float(np.sqrt(np.mean(error**2)))),
        "mean_error": _round(float(np.mean(bias))),
    }


def _profile_matrix(model: Any, hours: list[datetime], indices: np.ndarray) -> np.ndarray:
    indices = np.asarray(indices, dtype=np.int32)
    profile = np.empty((len(model.zones), len(indices)), dtype=np.float64)
    for column, index in enumerate(indices):
        hour = hours[int(index)]
        profile[:, column] = model.profile[:, hour.hour, hour.weekday()]
    return profile


def _static_predictions(profile: np.ndarray, lag24: np.ndarray, lag168: np.ndarray) -> dict[str, np.ndarray]:
    return {
        "baseline_naive_t24": lag24,
        "baseline_seasonal_t168": lag168,
        "profile_only": profile,
        "seasonal_blend_v1": np.clip(0.7 * profile + 0.3 * lag168, 0.0, None),
        "blend_daily_lag": np.clip(
            DAILY_LAG_WEIGHTS[0] * profile + DAILY_LAG_WEIGHTS[2] * lag24, 0.0, None
        ),
    }


def load_series() -> tuple[Any, dict[str, Any]]:
    settings = Settings.from_env()
    client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=10_000)
    try:
        client.admin.command("ping")
        db = client[settings.mongodb_db]
        run = db.pipeline_runs.find_one(
            {"status": "SUCCEEDED", "dataset_version": settings.dataset_version},
            sort=[("started_at", -1)],
        )
        if not run or not run.get("run_id"):
            raise SystemExit("Aucun run SUCCEEDED pour le dataset demandé.")
        run_id = str(run["run_id"])
        dataset_version = str(run["dataset_version"])
        series = load_demand_series(db, dataset_version=dataset_version, run_id=run_id)
    finally:
        client.close()
    source = {
        "dataset_version": dataset_version,
        "run_id": run_id,
        "collection": "demand_hourly_zone",
        "zones": len(series.zones),
        "hours": len(series.hours),
        "first_hour": series.hours[0].isoformat(),
        "last_hour": series.hours[-1].isoformat(),
        "documents_loaded": series.documents_loaded,
        "write_policy": "lecture seule (aucune écriture MongoDB)",
    }
    return series, source


def frozen_params() -> dict[str, Any]:
    original = json.loads(ORIGINAL_EVALUATION.read_text(encoding="utf-8"))
    params = dict(original["model"]["params"])
    if original["model"]["model_version"] != MODEL_VERSION:
        raise RuntimeError("La référence Mission 014 n'utilise pas seasonal_blend_v1.")
    return params


def daily_origins_for_range(
    hours: list[datetime], start_day: datetime, end_day: datetime
) -> list[datetime]:
    hour_set = set(hours)
    hour_index = {hour: index for index, hour in enumerate(hours)}
    origins: list[datetime] = []
    current = start_day
    while current <= end_day:
        origin = current - timedelta(hours=1)
        if origin in hour_set:
            targets = [origin + timedelta(hours=k) for k in range(1, 25)]
            if all(target in hour_index for target in targets):
                origins.append(origin)
        current += timedelta(days=1)
    return origins


def evaluate_daily_frozen(
    series: Any,
    model: Any,
    hours: list[datetime],
    origins: list[datetime],
    lag24_source: np.ndarray,
    lag168_source: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray], list[dict[str, Any]]]:
    """Prédit chaque journée cible avec un modèle figé + poids adaptatifs causaux."""
    hour_index = {hour: index for index, hour in enumerate(hours)}
    y_blocks: list[np.ndarray] = []
    common_blocks: list[np.ndarray] = []
    pred_blocks: dict[str, list[np.ndarray]] = {name: [] for name in ALL_CANDIDATES}
    selections: list[dict[str, Any]] = []
    for origin in origins:
        origin_index = hour_index[origin]
        target_indices = np.array(
            [hour_index[origin + timedelta(hours=k)] for k in range(1, 25)], dtype=np.int32
        )
        y = series.values[:, target_indices]
        lag24_full = lagged_values(series.values, lag24_source)
        lag168_full = lagged_values(series.values, lag168_source)
        lag24 = lag24_full[:, target_indices]
        lag168 = lag168_full[:, target_indices]
        profile = _profile_matrix(model, hours, target_indices)
        predictions = _static_predictions(profile, lag24, lag168)
        predictions[MODEL_VERSION_V2] = predict_seasonal_blend_v2(
            model, hours, series.values, target_indices, lag24_source, lag168_source, TWO_LAG_PARAMS
        ).prediction
        adaptive = predict_adaptive_blend(
            series, model, origin_index, target_indices, lag24_source, lag168_source, ADAPTIVE_PARAMS
        )
        predictions[ADAPTIVE_MODEL_VERSION] = adaptive["prediction"]
        common = np.isfinite(y) & np.isfinite(lag24) & np.isfinite(lag168)
        y_blocks.append(y)
        common_blocks.append(common)
        for name in ALL_CANDIDATES:
            pred_blocks[name].append(predictions[name])
        selections.append(
            {
                "origin": origin.isoformat(),
                **adaptive["selection"].to_dict(),
            }
        )
    y = np.concatenate(y_blocks, axis=1)
    common = np.concatenate(common_blocks, axis=1)
    predictions = {name: np.concatenate(pred_blocks[name], axis=1) for name in ALL_CANDIDATES}
    return y, common, predictions, selections


def segment_masks(y: np.ndarray, hours: list[datetime], common: np.ndarray) -> list[dict[str, Any]]:
    hour_of_day = np.array([hour.hour for hour in hours])
    weekday = np.array([hour.weekday() < 5 for hour in hours])
    zone_total = np.nansum(np.where(np.isfinite(y), y, 0.0), axis=1)
    masks: list[dict[str, Any]] = []
    masks.append(
        {
            "segment": "day_type",
            "value": "weekday",
            "mask": common & weekday[None, :],
        }
    )
    masks.append(
        {
            "segment": "day_type",
            "value": "weekend",
            "mask": common & (~weekday)[None, :],
        }
    )
    for hour_of_day_value in range(24):
        masks.append(
            {
                "segment": "hour",
                "value": f"{hour_of_day_value:02d}",
                "mask": common & (hour_of_day == hour_of_day_value)[None, :],
            }
        )
    masks.append(
        {
            "segment": "hour_group",
            "value": "h15-22",
            "mask": common & ((hour_of_day >= 15) & (hour_of_day <= 22))[None, :],
        }
    )
    masks.append(
        {
            "segment": "hour_group",
            "value": "h00-06",
            "mask": common & (hour_of_day <= 6)[None, :],
        }
    )
    for label, low, high in DEMAND_BUCKETS:
        level_mask = common & np.isfinite(y) & (y >= low)
        if high is not None:
            level_mask &= y <= high
        masks.append({"segment": "demand_bucket", "value": label, "mask": level_mask})
    masks.append(
        {
            "segment": "zone_volume_tier",
            "value": "low_<1000",
            "mask": common & (zone_total < 1000.0)[:, None],
        }
    )
    masks.append(
        {
            "segment": "zone_volume_tier",
            "value": "medium_1000_9999",
            "mask": common & ((zone_total >= 1000.0) & (zone_total < 10000.0))[:, None],
        }
    )
    masks.append(
        {
            "segment": "zone_volume_tier",
            "value": "high_>=10000",
            "mask": common & (zone_total >= 10000.0)[:, None],
        }
    )
    return masks


def build_diagnostic(
    series: Any,
    source: dict[str, Any],
    params_dict: dict[str, Any],
    splits: dict[str, Split],
    lag24_source: np.ndarray,
    lag168_source: np.ndarray,
) -> dict[str, Any]:
    hours = series.hours
    train_end = splits["train"].end_index
    params = ModelParams(**params_dict)
    model = fit_seasonal_profile(
        series, fit_start_index=0, fit_end_index=train_end, params=params
    )
    hour_index = {hour: index for index, hour in enumerate(hours)}
    dec_split = Split(
        "test_december",
        DEC_START,
        DEC_END,
        hour_index[DEC_START],
        hour_index[DEC_END],
    )
    partition = partition_data(series, dec_split, lag24_source, lag168_source)
    origins = daily_origins_for_range(hours, DEC_START, DEC_END)
    y, common, predictions, selections = evaluate_daily_frozen(
        series, model, hours, origins, lag24_source, lag168_source
    )
    assert y.shape == partition.y.shape
    assert np.array_equal(y, partition.y, equal_nan=True)
    assert np.array_equal(common, partition.common_mask)
    dec_hours = [hours[index] for index in dec_split.indices]

    overall = {
        name: _stats(y, predictions[name], common) for name in ALL_CANDIDATES
    }
    segment_rows: list[dict[str, Any]] = []
    for item in segment_masks(y, dec_hours, common):
        mask = item["mask"]
        segment_rows.append(
            {
                "segment": item["segment"],
                "value": item["value"],
                "n": int(mask.sum()),
                "metrics": {
                    name: _stats(y, predictions[name], mask) for name in ALL_CANDIDATES
                },
            }
        )

    # Sensibilité au poids fixe du lag : deux familles (profil+lag168, profil+lag24).
    lag24_full = lagged_values(series.values, lag24_source)[:, dec_split.indices]
    lag168_full = lagged_values(series.values, lag168_source)[:, dec_split.indices]
    profile_frozen = _profile_matrix(model, hours, dec_split.indices)
    weight_sweep: list[dict[str, Any]] = []
    for weight in [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]:
        for lag_name, lag_matrix in (("lag168", lag168_full), ("lag24", lag24_full)):
            prediction = np.clip((1.0 - weight) * profile_frozen + weight * lag_matrix, 0.0, None)
            weight_sweep.append(
                {
                    "family": f"profile_plus_{lag_name}",
                    "lag_weight": weight,
                    **metrics(y, prediction, common),
                }
            )

    # Concentration des erreurs par zone (part de l'erreur absolue totale).
    concentration: dict[str, Any] = {}
    for name in ("baseline_naive_t24", "seasonal_blend_v1", ADAPTIVE_MODEL_VERSION):
        abs_error = np.abs(y - predictions[name])
        per_zone = np.array(
            [float(abs_error[row][common[row]].sum()) for row in range(y.shape[0])]
        )
        total = float(per_zone.sum())
        order = np.argsort(per_zone)[::-1]
        top10_share = float(per_zone[order[:10]].sum() / total) if total else 0.0
        better = worse = ties = 0
        for row in range(y.shape[0]):
            row_mask = common[row]
            if not row_mask.any():
                continue
            mae_candidate = float(np.mean(np.abs(y[row, row_mask] - predictions[name][row, row_mask])))
            mae_naive = float(
                np.mean(
                    np.abs(
                        y[row, row_mask] - predictions["baseline_naive_t24"][row, row_mask]
                    )
                )
            )
            if mae_candidate < mae_naive:
                better += 1
            elif mae_candidate > mae_naive:
                worse += 1
            else:
                ties += 1
        concentration[name] = {
            "total_absolute_error": _round(total),
            "top_10_zone_error_share": _round(top10_share),
            "zones_better_than_naive_t24": better,
            "zones_worse_than_naive_t24": worse,
            "zones_tied": ties,
        }

    # Diagnostic géographique par zone (même masque commun) : deltas vs naïve t-24.
    zone_rows: list[dict[str, Any]] = []
    for row_index, zone in enumerate(series.zones):
        row_mask = common[row_index]
        n_row = int(row_mask.sum())
        if n_row == 0:
            continue
        metrics_by_candidate = {
            name: _stats(
                y[row_index : row_index + 1],
                predictions[name][row_index : row_index + 1],
                row_mask[None, :],
            )
            for name in ("baseline_naive_t24", "seasonal_blend_v1", MODEL_VERSION_V2)
        }
        delta = float(metrics_by_candidate["seasonal_blend_v1"]["mae"]) - float(
            metrics_by_candidate["baseline_naive_t24"]["mae"]
        )
        zone_rows.append(
            {
                "pickup_location_id": int(zone),
                "n": n_row,
                "mae_naive_t24": metrics_by_candidate["baseline_naive_t24"]["mae"],
                "mae_seasonal_blend_v1": metrics_by_candidate["seasonal_blend_v1"]["mae"],
                "mae_seasonal_blend_v2": metrics_by_candidate[MODEL_VERSION_V2]["mae"],
                "delta_v1_minus_naive": _round(delta),
            }
        )
    worst_zones = sorted(
        zone_rows, key=lambda item: item["delta_v1_minus_naive"], reverse=True
    )[:15]
    best_zones = sorted(
        zone_rows, key=lambda item: item["delta_v1_minus_naive"]
    )[:15]
    zone_diagnostics = {
        "evaluated_zones": len(zone_rows),
        "v1_better_than_naive_zones": int(
            sum(1 for item in zone_rows if item["delta_v1_minus_naive"] < 0)
        ),
        "v1_worse_than_naive_zones": int(
            sum(1 for item in zone_rows if item["delta_v1_minus_naive"] > 0)
        ),
        "worst_zones_v1_minus_naive": worst_zones,
        "best_zones_v1_minus_naive": best_zones,
        "per_zone": sorted(zone_rows, key=lambda item: item["pickup_location_id"]),
    }

    return {
        "manifest_type": "forecast_segment_analysis",
        "mission": "015",
        "lot": "A — R-021 diagnostic",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source,
        "protocol": {
            "description": (
                "Test de décembre reconstitué avec le protocole exact Mission 014 : modèle "
                "figé ajusté sur TRAIN (2025-01-01 → 2025-08-31), cibles 2025-12-01 → 2025-12-31 "
                "(744 h), même masque commun (cible observée + lags t-24 h et t-168 h observés)."
            ),
            "frozen_model_version": MODEL_VERSION,
            "frozen_params": params_dict,
            "training_range": {
                "start": hours[model.fit_start_index].isoformat(),
                "end": hours[model.fit_end_index].isoformat(),
                "observed_cells": model.train_observed_cells,
            },
            "december_hours": dec_split.n_hours,
            "total_cells": int(y.size),
            "observed_cells": int(partition.observed_mask.sum()),
            "common_mask_cells": int(common.sum()),
            "missing_policy": "cellule absente = NaN, jamais zéro ; hors masque commun exclu",
            "adaptive_weights": {
                "model_version": ADAPTIVE_MODEL_VERSION,
                "model_type": ADAPTIVE_MODEL_TYPE,
                "params": ADAPTIVE_PARAMS.to_dict(),
                "grid_size": len(convex_weight_grid(ADAPTIVE_PARAMS.grid_step)),
                "note": (
                    "pour chaque jour cible, poids choisis sur les 28 jours strictement "
                    "antérieurs ou égaux à l'origine, avec le modèle figé ci-dessus"
                ),
            },
        },
        "metrics_common_mask": overall,
        "differences_vs_naive_t24": {
            name: {
                "mae_delta": _round(
                    float(overall[name]["mae"]) - float(overall["baseline_naive_t24"]["mae"])
                ),
                "mae_relative_pct": _round(
                    (float(overall[name]["mae"]) - float(overall["baseline_naive_t24"]["mae"]))
                    / float(overall["baseline_naive_t24"]["mae"])
                    * 100.0
                ),
                "rmse_delta": _round(
                    float(overall[name]["rmse"]) - float(overall["baseline_naive_t24"]["rmse"])
                ),
            }
            for name in ALL_CANDIDATES
            if name != "baseline_naive_t24"
        },
        "segments": segment_rows,
        "fixed_weight_sensitivity": weight_sweep,
        "error_concentration": concentration,
        "zone_diagnostics": zone_diagnostics,
        "adaptive_weight_selections": selections,
        "read_only": True,
    }


def build_rolling_and_comparison(
    series: Any,
    source: dict[str, Any],
    params_dict: dict[str, Any],
    splits: dict[str, Split],
    lag24_source: np.ndarray,
    lag168_source: np.ndarray,
) -> tuple[dict[str, Any], dict[str, Any]]:
    hours = series.hours
    hour_index = {hour: index for index, hour in enumerate(hours)}
    params = ModelParams(**params_dict)
    lag24_full = lagged_values(series.values, lag24_source)
    lag168_full = lagged_values(series.values, lag168_source)

    # --- 1) Split validation fixe (septembre-octobre), modèle figé TRAIN -------
    validation_model = fit_seasonal_profile(
        series, fit_start_index=0, fit_end_index=splits["train"].end_index, params=params
    )
    val_split = splits["validation"]
    val_partition = partition_data(series, val_split, lag24_source, lag168_source)
    val_origins = daily_origins_for_range(
        hours, val_split.start, val_split.end
    )
    val_y, val_common, val_pred, val_selections = evaluate_daily_frozen(
        series, validation_model, hours, val_origins, lag24_source, lag168_source
    )
    assert val_y.shape == val_partition.y.shape
    assert np.array_equal(val_y, val_partition.y, equal_nan=True)
    assert np.array_equal(val_common, val_partition.common_mask)
    val_hours = [hours[int(index)] for index in val_split.indices]
    validation_segments: list[dict[str, Any]] = []
    for item in segment_masks(val_y, val_hours, val_common):
        mask = item["mask"]
        validation_segments.append(
            {
                "segment": item["segment"],
                "value": item["value"],
                "n": int(mask.sum()),
                "metrics": {
                    name: _stats(val_y, val_pred[name], mask) for name in ALL_CANDIDATES
                },
            }
        )
    validation_fixed = {
        "protocol": {
            "description": (
                "Split validation 2025-09-01 → 2025-10-31 (1 464 h), modèle figé ajusté "
                "sur TRAIN uniquement, prédictions journalières (61 origines) ; "
                "le modèle adaptatif choisit ses poids sur les 28 jours précédant chaque origine."
            ),
            "n": int(val_common.sum()),
            "boundaries": val_split.to_dict(),
        },
        "metrics_common_mask": {
            name: _stats(val_y, val_pred[name], val_common) for name in ALL_CANDIDATES
        },
        "segments": validation_segments,
        "adaptive_weight_selections_count": len(val_selections),
    }

    # --- 2) Test décembre fixe Mission 014 (modèle figé TRAIN) ----------------
    dec_split = Split(
        "test_december", DEC_START, DEC_END, hour_index[DEC_START], hour_index[DEC_END]
    )
    dec_partition = partition_data(series, dec_split, lag24_source, lag168_source)
    dec_origins_fixed = daily_origins_for_range(hours, DEC_START, DEC_END)
    dec_y, dec_common, dec_pred, dec_selections_fixed = evaluate_daily_frozen(
        series, validation_model, hours, dec_origins_fixed, lag24_source, lag168_source
    )
    assert np.array_equal(dec_y, dec_partition.y, equal_nan=True)
    assert np.array_equal(dec_common, dec_partition.common_mask)
    december_fixed = {
        "protocol": {
            "description": (
                "Test décembre Mission 014 exact : modèle figé TRAIN (2025-01→2025-08), "
                "744 h, masque commun inchangé."
            ),
            "n": int(dec_common.sum()),
        },
        "metrics_common_mask": {
            name: _stats(dec_y, dec_pred[name], dec_common) for name in ALL_CANDIDATES
        },
        "adaptive_weight_selections_count": len(dec_selections_fixed),
    }

    # --- 3) Rolling-origin dense journalier (février → décembre) --------------
    origin_start = datetime(2025, 2, 5, 23, 0, 0)
    origin_end = datetime(2025, 12, 30, 23, 0, 0)
    origins: list[datetime] = []
    current = origin_start
    while current <= origin_end:
        if current in hour_index:
            targets = [current + timedelta(hours=k) for k in range(1, 25)]
            if all(target in hour_index for target in targets):
                origins.append(current)
        current += timedelta(days=1)

    leakage = {
        "fit_ends_at_origin": True,
        "targets_strictly_after_origin": True,
        "lag24_sources_not_after_origin": True,
        "lag168_sources_not_after_origin": True,
        "trailing_window_strictly_not_after_origin": True,
        "violations": [],
    }
    monthly_acc: dict[int, dict[str, list[float]]] = defaultdict(
        lambda: {name: [0.0, 0, 0.0] for name in ALL_CANDIDATES}
    )
    windows: list[dict[str, Any]] = []
    dec_y_blocks: list[np.ndarray] = []
    dec_common_blocks: list[np.ndarray] = []
    dec_pred_blocks: dict[str, list[np.ndarray]] = {name: [] for name in ALL_CANDIDATES}
    dec_hour_labels: list[datetime] = []

    for origin in origins:
        origin_index = hour_index[origin]
        target_indices = np.array(
            [hour_index[origin + timedelta(hours=k)] for k in range(1, 25)], dtype=np.int32
        )
        model = fit_seasonal_profile(
            series, fit_start_index=0, fit_end_index=origin_index, params=params
        )
        if model.fit_end_index != origin_index:
            leakage["fit_ends_at_origin"] = False
            leakage["violations"].append(f"{origin.isoformat()}: fit_end != origin")
        if not bool(np.all(target_indices > origin_index)):
            leakage["targets_strictly_after_origin"] = False
            leakage["violations"].append(f"{origin.isoformat()}: cible <= origine")
        for key, source_indices in (
            ("lag24_sources_not_after_origin", lag24_source),
            ("lag168_sources_not_after_origin", lag168_source),
        ):
            sources = source_indices[target_indices]
            valid_sources = sources[sources >= 0]
            if np.any(valid_sources > origin_index):
                leakage[key] = False
                leakage["violations"].append(f"{origin.isoformat()}: {key}")
        y = series.values[:, target_indices]
        lag24 = lag24_full[:, target_indices]
        lag168 = lag168_full[:, target_indices]
        profile = _profile_matrix(model, hours, target_indices)
        predictions = _static_predictions(profile, lag24, lag168)
        predictions[MODEL_VERSION_V2] = predict_seasonal_blend_v2(
            model, hours, series.values, target_indices, lag24_source, lag168_source, TWO_LAG_PARAMS
        ).prediction
        adaptive = predict_adaptive_blend(
            series, model, origin_index, target_indices, lag24_source, lag168_source, ADAPTIVE_PARAMS
        )
        predictions[ADAPTIVE_MODEL_VERSION] = adaptive["prediction"]
        selection = adaptive["selection"]
        if selection.trailing_end_index > origin_index:
            leakage["trailing_window_strictly_not_after_origin"] = False
            leakage["violations"].append(f"{origin.isoformat()}: trailing window future")
        common = np.isfinite(y) & np.isfinite(lag24) & np.isfinite(lag168)
        n = int(common.sum())
        for column in range(24):
            month = hours[int(target_indices[column])].month
            mask_col = common[:, column]
            n_col = int(mask_col.sum())
            if n_col == 0:
                continue
            for name in ALL_CANDIDATES:
                error = y[mask_col, column] - predictions[name][mask_col, column]
                acc = monthly_acc[month][name]
                acc[0] += float(np.abs(error).sum())
                acc[1] += n_col
                acc[2] += float((error**2).sum())
        window_metrics = {
            name: _stats(y, predictions[name], common) for name in ALL_CANDIDATES
        }
        windows.append(
            {
                "origin": origin.isoformat(),
                "target_start": hours[int(target_indices[0])].isoformat(),
                "target_end": hours[int(target_indices[-1])].isoformat(),
                "n": n,
                "adaptive_weights": list(selection.weights),
                "adaptive_trailing_mae": _round(selection.trailing_mae),
                "metrics": window_metrics,
            }
        )
        target_hours = [hours[int(index)] for index in target_indices]
        if all(hour.month == 12 for hour in target_hours):
            dec_y_blocks.append(y)
            dec_common_blocks.append(common)
            dec_hour_labels.extend(target_hours)
            for name in ALL_CANDIDATES:
                dec_pred_blocks[name].append(predictions[name])

    monthly_rows: dict[str, dict[str, Any]] = {}
    for month in sorted(monthly_acc):
        month_metrics: dict[str, Any] = {}
        for name in ALL_CANDIDATES:
            sabs, n, ssq = monthly_acc[month][name]
            month_metrics[name] = {
                "n": n,
                "mae": _round(sabs / n) if n else None,
                "rmse": _round(float(np.sqrt(ssq / n))) if n else None,
            }
        monthly_rows[f"2025-{month:02d}"] = month_metrics

    predec_totals: dict[str, list[float]] = {name: [0.0, 0, 0.0] for name in ALL_CANDIDATES}
    for month in sorted(monthly_acc):
        if month == 12:
            continue
        for name in ALL_CANDIDATES:
            for index in range(3):
                predec_totals[name][index] += monthly_acc[month][name][index]
    predec_aggregate = {
        name: {
            "n": int(predec_totals[name][1]),
            "mae": _round(predec_totals[name][0] / predec_totals[name][1]),
            "rmse": _round(float(np.sqrt(predec_totals[name][2] / predec_totals[name][1]))),
        }
        for name in ALL_CANDIDATES
    }
    dec_aggregate = {
        name: {
            "n": int(monthly_acc[12][name][1]),
            "mae": _round(monthly_acc[12][name][0] / monthly_acc[12][name][1]),
            "rmse": _round(
                float(np.sqrt(monthly_acc[12][name][2] / monthly_acc[12][name][1]))
            ),
        }
        for name in ALL_CANDIDATES
    }

    dec_y = np.concatenate(dec_y_blocks, axis=1)
    dec_common = np.concatenate(dec_common_blocks, axis=1)
    dec_pred = {name: np.concatenate(dec_pred_blocks[name], axis=1) for name in ALL_CANDIDATES}
    dec_segments: list[dict[str, Any]] = []
    for item in segment_masks(dec_y, dec_hour_labels, dec_common):
        mask = item["mask"]
        dec_segments.append(
            {
                "segment": item["segment"],
                "value": item["value"],
                "n": int(mask.sum()),
                "metrics": {
                    name: _stats(dec_y, dec_pred[name], mask) for name in ALL_CANDIDATES
                },
            }
        )

    leakage["all_passed"] = not leakage["violations"] and all(
        value for key, value in leakage.items() if key not in ("violations", "all_passed")
    )
    leakage["origins_checked"] = len(origins)

    rolling_report = {
        "manifest_type": "forecast_rolling_origin_mission015",
        "mission": "015",
        "lot": "A — R-021",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source,
        "design": {
            "origins": len(origins),
            "origin_start": origins[0].isoformat(),
            "origin_end": origins[-1].isoformat(),
            "step_days": 1,
            "horizon_hours": 24,
            "fit_mode": "expanding window [2025-01-01, origine] puis cibles strictement postérieures",
            "common_mask": "cible observée ET lags t-24 h ET t-168 h observés",
            "frozen_profile_params": params_dict,
            "adaptive_model": {
                "model_version": ADAPTIVE_MODEL_VERSION,
                "model_type": ADAPTIVE_MODEL_TYPE,
                "model_type_label": ADAPTIVE_MODEL_TYPE_LABEL,
                "params": ADAPTIVE_PARAMS.to_dict(),
                "grid_size": len(convex_weight_grid(ADAPTIVE_PARAMS.grid_step)),
            },
            "december_coverage": {
                "target_start": dec_hour_labels[0].isoformat(),
                "target_end": dec_hour_labels[-1].isoformat(),
                "days": len({hour.date() for hour in dec_hour_labels}),
                "hours": len(dec_hour_labels),
            },
        },
        "leakage_checks": leakage,
        "monthly_metrics": monthly_rows,
        "predecember_aggregate": predec_aggregate,
        "december_aggregate": dec_aggregate,
        "december_segments": dec_segments,
        "windows": windows,
    }

    comparison_report = {
        "manifest_type": "forecast_candidate_comparison",
        "mission": "015",
        "lot": "A — R-021",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source,
        "candidates": {
            "baseline_naive_t24": "baseline naïve : même heure du jour précédent (t-24 h)",
            "baseline_seasonal_t168": "baseline saisonnière : même heure semaine précédente (t-168 h)",
            "profile_only": "profil saisonnier hiérarchique zone×heure×jour (alphas 1.0/1.0)",
            "seasonal_blend_v1": "modèle actuel : 0.7·profil + 0.3·lag t-168 h (poids fixe)",
            MODEL_VERSION_V2: {
                "description": (
                    "0.6·profil + 0.1·lag t-24 h + 0.3·lag t-168 h (poids fixes), "
                    "repli pondéré si un lag est absent"
                ),
                "model_type": "seasonal_two_lag_blend",
                "params": TWO_LAG_PARAMS.to_dict(),
            },
            "blend_daily_lag": "0.7·profil + 0.3·lag t-24 h (poids fixe)",
            ADAPTIVE_MODEL_VERSION: {
                "description": ADAPTIVE_MODEL_TYPE_LABEL,
                "model_type": ADAPTIVE_MODEL_TYPE,
                "params": ADAPTIVE_PARAMS.to_dict(),
                "grid_size": len(convex_weight_grid(ADAPTIVE_PARAMS.grid_step)),
            },
        },
        "validation_independent": {
            "fixed_validation_split": validation_fixed,
            "rolling_origin_predecember": predec_aggregate,
            "note": (
                "Aucun paramètre ni candidat n'est sélectionné sur décembre : la grille "
                "convexe, la fenêtre de 28 jours et les poids fixes du blend à deux lags "
                "sont figés avant l'évaluation finale ; validation et décembre complet "
                "sont rapportés séparément."
            ),
        },
        "final_evaluation_december": {
            "fixed_mission014_protocol": december_fixed,
            "rolling_origin_full_month": dec_aggregate,
        },
        "leakage_checks": {
            "rolling_origin_all_passed": leakage["all_passed"],
            "origins_checked": leakage["origins_checked"],
            "violations": leakage["violations"],
        },
        "reproducibility": {
            "script": "scripts/analyze_forecast_mission015.py",
            "read_only": True,
            "deterministic": True,
        },
    }
    return comparison_report, rolling_report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    params_dict = frozen_params()
    series, source = load_series()
    splits = build_splits(series.hours)
    lag24_source = lag_source_indices(series.hours, 24)
    lag168_source = lag_source_indices(series.hours, 168)

    diagnostic = build_diagnostic(
        series, source, params_dict, splits, lag24_source, lag168_source
    )
    comparison, rolling = build_rolling_and_comparison(
        series, source, params_dict, splits, lag24_source, lag168_source
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    payloads = {
        "forecast-segment-analysis.json": diagnostic,
        "forecast-candidate-comparison.json": comparison,
        "forecast-rolling-origin.json": rolling,
    }
    for filename, payload in payloads.items():
        (args.output_dir / filename).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    summary = {
        "output_dir": str(args.output_dir),
        "files": list(payloads),
        "diagnostic_common_n": diagnostic["protocol"]["common_mask_cells"],
        "diagnostic_metrics": diagnostic["metrics_common_mask"],
        "validation_fixed": comparison["validation_independent"]["fixed_validation_split"][
            "metrics_common_mask"
        ],
        "rolling_predecember": comparison["validation_independent"][
            "rolling_origin_predecember"
        ],
        "december_rolling": comparison["final_evaluation_december"][
            "rolling_origin_full_month"
        ],
        "december_fixed": comparison["final_evaluation_december"][
            "fixed_mission014_protocol"
        ]["metrics_common_mask"],
        "rolling_leakage_all_passed": rolling["leakage_checks"]["all_passed"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
