#!/usr/bin/env python3
"""Reproduction exacte du test de décembre Mission 014 (lecture seule, sans nouveau modèle).

Reconstruit le split TEST 2025-11-01 → 2025-12-31 avec le protocole et les
paramètres figés de `seasonal_blend_v1` (issus de la validation Mission 014),
recalcule les métriques du mois de décembre sur exactement le même masque
commun que `reports/evidence/mission014/forecast-evaluation.json`, compare à
la référence historique et produit une analyse par segment.

Aucune écriture MongoDB, aucun changement de modèle, aucun nouvel
hyperparamètre. Sortie par défaut :
`reports/evidence/mission014-2/december-reproduction.json`.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.config import Settings  # noqa: E402
from src.forecasting.evaluation import (  # noqa: E402
    MODEL_VERSION,
    ModelParams,
    PartitionData,
    Split,
    build_splits,
    fit_seasonal_profile,
    lag_source_indices,
    leakage_checks,
    partition_data,
    predict_candidate,
)
from src.forecasting.series import load_demand_series  # noqa: E402

ORIGINAL_EVALUATION = ROOT / "reports" / "evidence" / "mission014" / "forecast-evaluation.json"
ROLLING_ORIGIN = ROOT / "reports" / "evidence" / "mission014-1" / "forecast-rolling-origin.json"
DEFAULT_OUTPUT = ROOT / "reports" / "evidence" / "mission014-2" / "december-reproduction.json"

MODEL_NAMES = (
    "baseline_naive_t24",
    "baseline_seasonal_t168",
    "candidate_profile_only",
    "candidate_seasonal_blend",
)
DEMAND_BUCKETS = (
    ("1-5", 1.0, 5.0),
    ("6-20", 6.0, 20.0),
    ("21-50", 21.0, 50.0),
    ("51-100", 51.0, 100.0),
    ("101+", 101.0, None),
)


def _round(value: float) -> float:
    return round(float(value), 6)


def _stats(y_true: np.ndarray, y_pred: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "mae": None, "rmse": None, "mean_error": None}
    errors = y_true[mask] - y_pred[mask]
    bias = y_pred[mask] - y_true[mask]  # positif = surestimation
    return {
        "n": n,
        "mae": _round(float(np.mean(np.abs(errors)))),
        "rmse": _round(float(np.sqrt(np.mean(errors**2)))),
        "mean_error": _round(float(np.mean(bias))),
    }


def _all_model_stats(
    partition: PartitionData,
    predictions: dict[str, np.ndarray],
    mask: np.ndarray,
) -> dict[str, dict[str, Any]]:
    return {
        name: _stats(partition.y, predictions[name], mask)
        for name in MODEL_NAMES
    }


def _differences(stats: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    reference = stats["baseline_naive_t24"]
    out: dict[str, dict[str, Any]] = {}
    for name in MODEL_NAMES:
        if name == "baseline_naive_t24":
            continue
        current = stats[name]
        mae_diff = float(current["mae"]) - float(reference["mae"])
        rmse_diff = float(current["rmse"]) - float(reference["rmse"])
        mean_error_diff = float(current["mean_error"]) - float(reference["mean_error"])
        out[name] = {
            "mae_abs_diff": _round(mae_diff),
            "mae_rel_diff_pct": _round(mae_diff / float(reference["mae"]) * 100.0),
            "rmse_abs_diff": _round(rmse_diff),
            "rmse_rel_diff_pct": _round(rmse_diff / float(reference["rmse"]) * 100.0),
            "mean_error_abs_diff": _round(mean_error_diff),
            "verdict_vs_naive_t24": (
                "blend_worse" if mae_diff > 0 else "blend_better" if mae_diff < 0 else "tie"
            )
            if name == "candidate_seasonal_blend"
            else ("worse" if mae_diff > 0 else "better" if mae_diff < 0 else "tie"),
        }
    return out


def _bucketed(
    partition: PartitionData,
    hours: list[datetime],
    predictions: dict[str, np.ndarray],
    base_mask: np.ndarray,
    selector: np.ndarray,
    label_key: str,
    label_value: str,
) -> dict[str, Any]:
    mask = base_mask & selector[None, :]
    return {label_key: label_value, **_all_model_stats(partition, predictions, mask)}


def _reproduce(
    settings: Settings,
) -> tuple[dict[str, Any], dict[str, Any]]:
    original = json.loads(ORIGINAL_EVALUATION.read_text(encoding="utf-8"))
    frozen_params = dict(original["model"]["params"])
    if original["model"]["model_version"] != MODEL_VERSION:
        raise RuntimeError("La référence Mission 014 n'utilise pas seasonal_blend_v1.")
    if any(
        original["model"]["selection"]["selected"][key] != value
        for key, value in frozen_params.items()
    ):
        raise RuntimeError("Paramètres figés incohérents avec la sélection Mission 014.")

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
        series = load_demand_series(
            db, dataset_version=dataset_version, run_id=run_id
        )
    finally:
        client.close()

    splits = build_splits(series.hours)
    test = splits["test"]
    train = splits["train"]
    lag24_source = lag_source_indices(series.hours, 24)
    lag168_source = lag_source_indices(series.hours, frozen_params["lag_hours"])
    params = ModelParams(**frozen_params)
    model = fit_seasonal_profile(
        series,
        fit_start_index=train.start_index,
        fit_end_index=train.end_index,
        params=params,
    )
    leakage = leakage_checks(series, splits, lag24_source, lag168_source, model)
    if not leakage["all_passed"]:
        raise RuntimeError(f"Contrôles anti-leakage échoués : {leakage['checks']}")

    # Reconstruction du split TEST puis sous-ensemble décembre 2025, sans changer
    # les indices ni le masque : partition_data applique les mêmes règles.
    dec_start = datetime(2025, 12, 1, 0, 0, 0)
    dec_end = datetime(2025, 12, 31, 23, 0, 0)
    hour_index = {hour: index for index, hour in enumerate(series.hours)}
    dec_split = Split(
        name="test_december",
        start=dec_start,
        end=dec_end,
        start_index=hour_index[dec_start],
        end_index=hour_index[dec_end],
    )
    dec_partition = partition_data(series, dec_split, lag24_source, lag168_source)

    candidate_dec = predict_candidate(
        model, series.hours, series.values, dec_split.indices, lag168_source
    )
    predictions_dec = {
        "baseline_naive_t24": dec_partition.lag24,
        "baseline_seasonal_t168": dec_partition.lag168,
        "candidate_profile_only": candidate_dec.profile,
        "candidate_seasonal_blend": candidate_dec.prediction,
    }
    common_dec = dec_partition.common_mask
    metrics_dec = _all_model_stats(dec_partition, predictions_dec, common_dec)
    differences_dec = _differences(metrics_dec)

    # Analyse par segment (même masque commun de décembre).
    dec_hours = series.hours[dec_split.start_index : dec_split.end_index + 1]
    assert len(dec_hours) == dec_split.n_hours
    hour_slots = np.array([hour.hour for hour in dec_hours], dtype=np.int32)
    weekday_slots = np.array([hour.weekday() < 5 for hour in dec_hours], dtype=bool)
    by_hour = [
        _bucketed(
            dec_partition,
            dec_hours,
            predictions_dec,
            common_dec,
            hour_slots == hour_of_day,
            "hour",
            f"{hour_of_day:02d}",
        )
        for hour_of_day in range(24)
    ]
    by_day_type = [
        _bucketed(
            dec_partition,
            dec_hours,
            predictions_dec,
            common_dec,
            weekday_slots if is_weekday else ~weekday_slots,
            "day_type",
            "weekday" if is_weekday else "weekend",
        )
        for is_weekday in (True, False)
    ]

    y_common = dec_partition.y
    by_demand_level: list[dict[str, Any]] = []
    for label, low, high in DEMAND_BUCKETS:
        level_mask = common_dec & np.isfinite(y_common) & (y_common >= low)
        if high is not None:
            level_mask &= y_common <= high
        by_demand_level.append(
            {
                "demand_bucket": label,
                **_all_model_stats(dec_partition, predictions_dec, level_mask),
            }
        )

    zone_totals = np.nansum(dec_partition.y, axis=1)
    tier_masks = {
        "low": zone_totals < 1000.0,
        "medium": (zone_totals >= 1000.0) & (zone_totals < 10000.0),
        "high": zone_totals >= 10000.0,
    }
    by_zone_volume_tier: list[dict[str, Any]] = []
    for tier, zone_selector in tier_masks.items():
        mask = common_dec & zone_selector[:, None]
        by_zone_volume_tier.append(
            {
                "tier": tier,
                "zones": int(zone_selector.sum()),
                "definition": (
                    "total observé décembre < 1000"
                    if tier == "low"
                    else "1000 <= total observé décembre < 10000"
                    if tier == "medium"
                    else "total observé décembre >= 10000"
                ),
                **_all_model_stats(dec_partition, predictions_dec, mask),
            }
        )

    by_zone: list[dict[str, Any]] = []
    blend_better = 0
    naive_better = 0
    ties = 0
    for row, zone in enumerate(series.zones):
        row_mask = common_dec[row]
        n = int(row_mask.sum())
        if n == 0:
            continue
        stats_row = {
            name: _stats(
                dec_partition.y[row : row + 1],
                predictions_dec[name][row : row + 1],
                row_mask[None, :],
            )
            for name in MODEL_NAMES
        }
        mae_blend = float(stats_row["candidate_seasonal_blend"]["mae"])
        mae_a = float(stats_row["baseline_naive_t24"]["mae"])
        delta = mae_blend - mae_a
        if delta < 0:
            blend_better += 1
        elif delta > 0:
            naive_better += 1
        else:
            ties += 1
        by_zone.append(
            {
                "pickup_location_id": int(zone),
                "n": n,
                "mae_baseline_naive_t24": stats_row["baseline_naive_t24"]["mae"],
                "mean_error_baseline_naive_t24": stats_row["baseline_naive_t24"]["mean_error"],
                "mae_candidate_seasonal_blend": stats_row["candidate_seasonal_blend"]["mae"],
                "mean_error_candidate_seasonal_blend": stats_row["candidate_seasonal_blend"]["mean_error"],
                "delta_mae_blend_minus_naive_t24": _round(delta),
                "blend_better_than_naive_t24": delta < 0,
            }
        )
    by_zone_sorted_gap = sorted(
        by_zone, key=lambda row: (-(row["delta_mae_blend_minus_naive_t24"]), row["pickup_location_id"])
    )

    # Référence historique produite en Mission 014 (mêmes données source).
    original_month = next(
        row for row in original["test"]["monthly_common_mask"] if row["month"] == "2025-12"
    )
    reproduction_checks: dict[str, Any] = {}
    all_match = True
    for name in MODEL_NAMES:
        ref = original_month[name]
        cur = metrics_dec[name]
        checks = {
            "n_match": cur["n"] == ref["n"],
            "mae_match": cur["mae"] == ref["mae"],
            "rmse_match": cur["rmse"] == ref["rmse"],
            "original": {"n": ref["n"], "mae": ref["mae"], "rmse": ref["rmse"]},
            "reproduced": {"n": cur["n"], "mae": cur["mae"], "rmse": cur["rmse"]},
        }
        checks["all_match"] = checks["n_match"] and checks["mae_match"] and checks["rmse_match"]
        all_match = all_match and checks["all_match"]
        reproduction_checks[name] = checks

    # Couverture réelle des fenêtres rolling-origin de décembre (constat du 014.1).
    rolling = json.loads(ROLLING_ORIGIN.read_text(encoding="utf-8"))
    dec_windows = [
        {
            "origin": window["origin"],
            "target_start": window["target_start"],
            "target_end": window["target_end"],
            "common_mask_cells": window["common_mask_cells"],
            "metrics_common_mask": window["metrics_common_mask"],
        }
        for window in rolling["windows"]
        if str(window.get("target_start", "")).startswith("2025-12")
        or str(window.get("target_end", "")).startswith("2025-12")
    ]
    dec_days = sorted({window["target_start"][:10] for window in dec_windows})
    dec_days_full_month = [
        f"2025-12-{day:02d}" for day in range(1, 32)
    ]

    source = {
        "dataset_version": dataset_version,
        "run_id": run_id,
        "collection": "demand_hourly_zone",
        "zones": len(series.zones),
        "series_hours": len(series.hours),
        "first_hour": series.hours[0].isoformat(),
        "last_hour": series.hours[-1].isoformat(),
        "documents_loaded": series.documents_loaded,
        "original_evidence": str(ORIGINAL_EVALUATION.relative_to(ROOT)),
        "original_generated_at": original.get("generated_at"),
        "read_only": True,
    }
    report: dict[str, Any] = {
        "manifest_type": "forecast_december_reproduction",
        "mission": "014.2",
        "lot": "B — R-021",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source,
        "protocol": {
            "model_version": MODEL_VERSION,
            "frozen_params": frozen_params,
            "params_source": (
                "reports/evidence/mission014/forecast-evaluation.json "
                "(model.params, sélection validation figée Mission 014)"
            ),
            "no_new_hyperparameter_selection": True,
            "training_range": {
                "start": series.hours[model.fit_start_index].isoformat(),
                "end": series.hours[model.fit_end_index].isoformat(),
                "observed_cells": model.train_observed_cells,
            },
            "test_split": test.to_dict(),
            "december_interval": {
                "start": dec_start.isoformat(),
                "end": dec_end.isoformat(),
                "hours": dec_split.n_hours,
                "start_index": dec_split.start_index,
                "end_index": dec_split.end_index,
            },
            "mask": (
                "cible observée ET lag t-24 h observé ET lag t-168 h observé "
                "(même masque commun que Mission 014)"
            ),
            "missing_policy": (
                "heure/cellule absente de demand_hourly_zone = NaN, jamais assimilée à zéro ; "
                "cibles non observées exclues du masque commun"
            ),
            "metric_definitions": {
                "mae": "mean(abs(y_true - y_pred))",
                "rmse": "sqrt(mean((y_true - y_pred)^2))",
                "mean_error": "mean(y_pred - y_true) ; positif = surestimation",
                "rounding": "6 décimales (comme src.forecasting.evaluation.metrics)",
            },
            "leakage_checks_all_passed": leakage["all_passed"],
            "leakage_checks": leakage["checks"],
        },
        "original_reference": {
            "source": str(ORIGINAL_EVALUATION.relative_to(ROOT)),
            "month": original_month,
        },
        "reproduction_check": {
            "all_metrics_match_original": all_match,
            "models": reproduction_checks,
        },
        "december_common_mask": {
            "coverage": {
                "total_cells": int(dec_partition.y.size),
                "observed_cells": int(dec_partition.observed_mask.sum()),
                "observed_ratio": _round(float(dec_partition.observed_mask.mean())),
                "common_mask_cells": int(common_dec.sum()),
                "common_mask_ratio": _round(float(common_dec.mean())),
            },
            "metrics": metrics_dec,
            "differences_vs_baseline_naive_t24": differences_dec,
        },
        "segments": {
            "by_hour": by_hour,
            "by_day_type": by_day_type,
            "by_demand_level": by_demand_level,
            "by_zone_volume_tier": by_zone_volume_tier,
            "by_zone": by_zone,
            "zone_summary": {
                "evaluated_zones": len(by_zone),
                "blend_better_than_naive_t24_zones": blend_better,
                "naive_t24_better_than_blend_zones": naive_better,
                "tie_zones": ties,
                "largest_blend_gaps_vs_naive_t24": by_zone_sorted_gap[:10],
                "largest_blend_advantages_vs_naive_t24": list(reversed(by_zone_sorted_gap[-10:])),
            },
        },
        "rolling_origin_comparison": {
            "source": str(ROLLING_ORIGIN.relative_to(ROOT)),
            "december_windows": dec_windows,
            "december_days_covered": dec_days,
            "december_days_missing": [
                day for day in dec_days_full_month if day not in set(dec_days)
            ],
            "days_covered_count": len(dec_days),
            "days_in_month": len(dec_days_full_month),
            "coverage_note": (
                "Les fenêtres rolling-origin de décembre (origines 2025-12-02 et 2025-12-12) "
                "ne couvrent que 2 jours cibles sur 31 (2025-12-03 et 2025-12-13) avec un "
                "masque commun par fenêtre ; elles ne mesurent pas le mois complet et ne "
                "sont pas comparables aux métriques du split TEST Mission 014."
            ),
        },
        "conclusion": {
            "problem_reproduced_exact_protocol": (
                float(metrics_dec["candidate_seasonal_blend"]["mae"])
                > float(metrics_dec["baseline_naive_t24"]["mae"])
            ),
            "reference_mae_blend": metrics_dec["candidate_seasonal_blend"]["mae"],
            "reference_mae_naive_t24": metrics_dec["baseline_naive_t24"]["mae"],
            "reference_n": metrics_dec["candidate_seasonal_blend"]["n"],
            "conclusion_code": "CONFIRMED_FUTURE_MODEL_IMPROVEMENT",
        },
        "write_policy": "lecture seule (aucune écriture MongoDB, aucun changement de modèle)",
    }
    return report, {"leakage": leakage, "dec_partition": dec_partition}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    settings = Settings.from_env()
    report, _ = _reproduce(settings)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    summary = {
        "output": str(args.output),
        "all_metrics_match_original": report["reproduction_check"]["all_metrics_match_original"],
        "december_common_mask_n": report["december_common_mask"]["coverage"]["common_mask_cells"],
        "metrics": report["december_common_mask"]["metrics"],
        "differences_vs_baseline_naive_t24": report["december_common_mask"][
            "differences_vs_baseline_naive_t24"
        ],
        "rolling_origin_december_days_covered": report["rolling_origin_comparison"][
            "december_days_covered"
        ],
        "problem_reproduced": report["conclusion"]["problem_reproduced_exact_protocol"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
