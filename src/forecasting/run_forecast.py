"""Orchestration CLI : audit séries, évaluation baselines/candidat, publication MongoDB.

Exemple :

    PYTHONPATH=. .venv/bin/python -m src.forecasting.run_forecast \
        --publish --evidence-dir reports/evidence/mission014
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from pymongo import MongoClient

from src.core.config import Settings
from src.forecasting.evaluation import (
    DEFAULT_MODEL_VERSION,
    FORECAST_ORIGIN,
    HORIZON_HOURS,
    LOW_VOLUME_PICKUPS_THRESHOLD,
    MODEL_TYPE,
    MODEL_TYPE_LABEL,
    MODEL_TYPE_LABEL_V2,
    MODEL_TYPE_V2,
    MODEL_VERSION,
    MODEL_VERSION_V2,
    ModelParams,
    PartitionData,
    TwoLagBlendParams,
    predict_seasonal_blend_v2,
    build_splits,
    fit_seasonal_profile,
    lag_source_indices,
    leakage_checks,
    low_volume_zone_ids,
    metrics,
    monthly_breakdown,
    partition_data,
    per_zone_metrics,
    predict_candidate,
    select_hyperparameters,
    subset_metrics,
    zone_metric_summary,
)
from src.forecasting.publish import (
    build_forecast_documents,
    explain_forecast_queries,
    publish_forecast,
    utc_now_iso,
)
from src.forecasting.series import (
    TIMEZONE_NAME,
    DemandSeries,
    inspect_series,
    load_demand_series,
)


def _evaluate_partition(
    series: DemandSeries,
    partition: PartitionData,
    model: Any,
    lag24_source: np.ndarray,
    lag168_source: np.ndarray,
    model_version: str = MODEL_VERSION,
) -> dict[str, Any]:
    if model_version == MODEL_VERSION_V2:
        candidate = predict_seasonal_blend_v2(
            model,
            series.hours,
            series.values,
            partition.split.indices,
            lag24_source,
            lag168_source,
            TwoLagBlendParams(),
        )
    else:
        candidate = predict_candidate(
            model,
            series.hours,
            series.values,
            partition.split.indices,
            lag168_source,
        )
    predictions = {
        "baseline_naive_t24": partition.lag24,
        "baseline_seasonal_t168": partition.lag168,
        "candidate_profile_only": candidate.profile,
        "candidate_seasonal_blend": candidate.prediction,
    }
    common = {
        name: metrics(partition.y, prediction, partition.common_mask)
        for name, prediction in predictions.items()
    }
    all_observed = {
        name: metrics(
            partition.y,
            prediction,
            partition.observed_mask & np.isfinite(prediction),
        )
        for name, prediction in predictions.items()
    }
    zones = series.zones
    low_volume = low_volume_zone_ids(partition, zones)
    zone_rows = {
        name: per_zone_metrics(partition, prediction, zones)
        for name, prediction in predictions.items()
    }
    improved = 0
    weekly_by_zone = {
        row["pickup_location_id"]: row["mae"]
        for row in zone_rows["baseline_seasonal_t168"]
    }
    for row in zone_rows["candidate_seasonal_blend"]:
        weekly_mae = weekly_by_zone.get(row["pickup_location_id"])
        if weekly_mae is not None and row["mae"] < weekly_mae:
            improved += 1
    return {
        "split": partition.split.to_dict(),
        "coverage": {
            "total_cells": int(partition.y.size),
            "observed_cells": int(partition.observed_mask.sum()),
            "observed_ratio": round(float(partition.observed_mask.mean()), 6),
            "common_mask_cells": int(partition.common_mask.sum()),
            "common_mask_ratio": round(float(partition.common_mask.mean()), 6),
            "note": (
                "common_mask = cible observée ET lags t-24 h ET t-168 h observés ; "
                "même ensemble d'observations pour baseline A, baseline B et candidat"
            ),
        },
        "metrics_common_mask": common,
        "metrics_all_observed_targets": all_observed,
        "zone_summary_common_mask": {
            name: zone_metric_summary(rows) for name, rows in zone_rows.items()
        },
        "zones_improved_vs_baseline_weekly": {
            "improved": improved,
            "evaluated": len(zone_rows["candidate_seasonal_blend"]),
        },
        "low_volume": {
            "threshold_total_observed_pickups": LOW_VOLUME_PICKUPS_THRESHOLD,
            "zone_ids": low_volume,
            "zones_count": len(low_volume),
            "metrics_common_mask": subset_metrics(
                partition, predictions, zones, zone_subset=low_volume
            ),
        },
        "monthly_common_mask": monthly_breakdown(partition, series.hours, predictions),
        "per_zone_common_mask": {
            name: rows for name, rows in zone_rows.items()
        },
    }


def _json_dump(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fit_forecast_model(
    series: DemandSeries,
    train: Any,
    validation: PartitionData,
    model_version: str,
) -> dict[str, Any]:
    """Entraîne le modèle demandé sur le train uniquement (aucune fuite)."""
    if model_version == MODEL_VERSION_V2:
        blend_params = TwoLagBlendParams()
        params = ModelParams(
            alpha_zone_hour=blend_params.alpha_zone_hour,
            alpha_zone_hour_dow=blend_params.alpha_zone_hour_dow,
            weekly_lag_weight=0.3,
            lag_hours=168,
        )
        model = fit_seasonal_profile(
            series,
            fit_start_index=train.start_index,
            fit_end_index=train.end_index,
            params=params,
        )
        model_type = MODEL_TYPE_V2
        model_type_label = MODEL_TYPE_LABEL_V2
        model_params = {**params.to_dict(), **blend_params.to_dict()}
        selection = {
            "selection_metric": "validation_independante_Mission_015",
            "parameters_source": (
                "poids fixes 0.6/0.1/0.3 et alphas 1.0/1.0 figés avant "
                "l'évaluation finale décembre ; validation non réutilisée pour régler"
            ),
            "selected": model_params,
            "grid_size": 1,
        }
    elif model_version == MODEL_VERSION:
        selection = select_hyperparameters(series, validation)
        params = ModelParams(**selection["selected"])
        model = fit_seasonal_profile(
            series,
            fit_start_index=train.start_index,
            fit_end_index=train.end_index,
            params=params,
        )
        model_type = MODEL_TYPE
        model_type_label = MODEL_TYPE_LABEL
        model_params = params.to_dict()
    else:
        raise RuntimeError(f"model_version inconnu : {model_version!r}")
    return {
        "params": params,
        "model": model,
        "model_type": model_type,
        "model_type_label": model_type_label,
        "model_params": model_params,
        "selection": selection,
    }


def generate_candidate_documents(
    db: Any,
    *,
    dataset_version: str,
    model_version: str = DEFAULT_MODEL_VERSION,
    forecast_timestamp: str | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Génère et retourne les documents candidats sans aucune écriture MongoDB."""
    run = db.pipeline_runs.find_one(
        {"status": "SUCCEEDED", "dataset_version": dataset_version},
        sort=[("started_at", -1)],
    )
    if not run or not run.get("run_id"):
        raise RuntimeError(
            f"Aucun run SUCCEEDED pour dataset_version={dataset_version!r}"
        )
    run_id = str(run["run_id"])
    dataset = str(run["dataset_version"])
    series = load_demand_series(db, dataset_version=dataset, run_id=run_id)
    splits = build_splits(series.hours)
    fitted = fit_forecast_model(series, splits["train"], partitions_validation(series), model_version)
    model = fitted["model"]
    origin = FORECAST_ORIGIN
    target_hours = [
        origin + timedelta(hours=step) for step in range(1, HORIZON_HOURS + 1)
    ]
    target_isos = [hour.isoformat() for hour in target_hours]
    timestamp = forecast_timestamp or utc_now_iso()
    generated = generated_at or timestamp
    prediction = None
    prediction_stats: dict[str, Any] | None = None
    if model_version == MODEL_VERSION_V2:
        target_indices = np.array(
            [series.hours.index(hour) for hour in target_hours], dtype=np.int32
        )
        two_lag = predict_seasonal_blend_v2(
            model,
            series.hours,
            series.values,
            target_indices,
            lag_source_indices(series.hours, 24),
            lag_source_indices(series.hours, 168),
            TwoLagBlendParams(),
        )
        prediction = two_lag.prediction
        lag24_missing = ~np.isfinite(two_lag.lag24)
        lag168_missing = ~np.isfinite(two_lag.lag168)
        prediction_stats = {
            "cells_total": int(prediction.size),
            "lag24_missing_cells": int(lag24_missing.sum()),
            "lag168_missing_cells": int(lag168_missing.sum()),
            "renormalized_cells": int(
                ((lag24_missing & ~lag168_missing) | (~lag24_missing & lag168_missing)).sum()
            ),
            "profile_only_cells": int((lag24_missing & lag168_missing).sum()),
            "finite_predictions": int(np.isfinite(prediction).sum()),
            "negative_predictions": int((prediction < 0).sum()),
            "zero_predictions_raw": int((prediction == 0.0).sum()),
        }
    documents = build_forecast_documents(
        series,
        model,
        forecast_timestamp=timestamp,
        generated_at=generated,
        origin=origin,
        horizon=HORIZON_HOURS,
        model_version=model_version,
        model_type=fitted["model_type"],
        model_params=fitted["model_params"],
        prediction=prediction,
    )
    return {
        "documents": documents,
        "run_id": run_id,
        "dataset_version": dataset,
        "model_version": model_version,
        "model_type": fitted["model_type"],
        "model_type_label": fitted["model_type_label"],
        "model_params": fitted["model_params"],
        "selection": fitted["selection"],
        "origin": origin,
        "target_hours": target_hours,
        "target_isos": target_isos,
        "zones": list(series.zones),
        "forecast_timestamp": timestamp,
        "generated_at": generated,
        "training_start": series.hours[model.fit_start_index].isoformat(),
        "training_end": series.hours[model.fit_end_index].isoformat(),
        "prediction_stats": prediction_stats,
    }


def partitions_validation(series: DemandSeries) -> PartitionData:
    """Partition validation (utilisée pour la sélection V1)."""
    splits = build_splits(series.hours)
    lag24_source = lag_source_indices(series.hours, 24)
    lag168_source = lag_source_indices(series.hours, 168)
    return partition_data(series, splits["validation"], lag24_source, lag168_source)


def run_forecast(
    *,
    mongo_uri: str,
    mongo_db: str,
    dataset_version: str,
    model_version: str = DEFAULT_MODEL_VERSION,
    publish: bool = False,
    replace_existing: bool = False,
    evidence_dir: Path | None = None,
) -> dict[str, Any]:
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=10_000)
    try:
        client.admin.command("ping")
        db = client[mongo_db]
        run = db.pipeline_runs.find_one(
            {"status": "SUCCEEDED", "dataset_version": dataset_version},
            sort=[("started_at", -1)],
        )
        if not run or not run.get("run_id"):
            raise RuntimeError(
                f"Aucun run SUCCEEDED pour dataset_version={dataset_version!r}"
            )
        run_id = str(run["run_id"])
        dataset = str(run["dataset_version"])

        series = load_demand_series(db, dataset_version=dataset, run_id=run_id)
        audit = inspect_series(series)
        audit["source_collection"] = "demand_hourly_zone"
        audit["run"] = {
            "run_id": run_id,
            "dataset_version": dataset,
            "status": run.get("status"),
            "started_at": run.get("started_at"),
            "completed_at": run.get("completed_at"),
        }

        splits = build_splits(series.hours)
        lag24_source = lag_source_indices(series.hours, 24)
        lag168_source = lag_source_indices(series.hours, 168)
        partitions = {
            name: partition_data(series, split, lag24_source, lag168_source)
            for name, split in splits.items()
        }
        validation = partitions["validation"]
        test = partitions["test"]
        train = splits["train"]

        fitted = fit_forecast_model(series, train, validation, model_version)
        params = fitted["params"]
        model = fitted["model"]
        model_type = fitted["model_type"]
        model_type_label = fitted["model_type_label"]
        model_params = fitted["model_params"]
        selection = fitted["selection"]
        leakage = leakage_checks(series, splits, lag24_source, lag168_source, model)
        if not leakage["all_passed"]:
            raise RuntimeError(f"Contrôles anti-leakage échoués : {leakage['checks']}")

        evaluation = {
            "manifest_type": "forecast_evaluation_manifest",
            "generated_at": utc_now_iso(),
            "dataset_version": dataset,
            "run_id": run_id,
            "timezone": TIMEZONE_NAME,
            "missing_policy": "heure/cellule absente = NaN, jamais assimilée à zéro",
            "model": {
                "model_version": model_version,
                "model_type": model_type,
                "model_type_label": model_type_label,
                "params": model_params,
                "training_range": {
                    "start": series.hours[model.fit_start_index].isoformat(),
                    "end": series.hours[model.fit_end_index].isoformat(),
                    "train_observed_cells": model.train_observed_cells,
                },
                "global_mean_pickups_observed_train": round(model.global_mean, 6),
                "selection": selection,
            },
            "splits": {
                name: {
                    **split.to_dict(),
                    "observed_cells": int(partitions[name].observed_mask.sum()),
                    "common_mask_cells": int(partitions[name].common_mask.sum()),
                }
                for name, split in splits.items()
            },
            "leakage_checks": leakage,
            "validation": _evaluate_partition(
                series, validation, model, lag24_source, lag168_source, model_version
            ),
            "test": _evaluate_partition(
                series, test, model, lag24_source, lag168_source, model_version
            ),
        }

        publication: dict[str, Any] | None = None
        if publish:
            origin = FORECAST_ORIGIN
            target_hours = [
                origin + timedelta(hours=step) for step in range(1, HORIZON_HOURS + 1)
            ]
            target_isos = [hour.isoformat() for hour in target_hours]
            forecast_timestamp = utc_now_iso()
            generated_at = forecast_timestamp
            target_indices = np.array(
                [series.hours.index(hour) for hour in target_hours], dtype=np.int32
            )
            publication_prediction = None
            if model_version == MODEL_VERSION_V2:
                publication_prediction = predict_seasonal_blend_v2(
                    model,
                    series.hours,
                    series.values,
                    target_indices,
                    lag24_source,
                    lag168_source,
                    TwoLagBlendParams(),
                ).prediction
            documents = build_forecast_documents(
                series,
                model,
                forecast_timestamp=forecast_timestamp,
                generated_at=generated_at,
                origin=origin,
                horizon=HORIZON_HOURS,
                model_version=model_version,
                model_type=model_type,
                model_params=model_params,
                prediction=publication_prediction,
            )
            first_report = publish_forecast(
                db,
                documents,
                expected_zones=series.zones,
                expected_targets=target_isos,
                horizon=HORIZON_HOURS,
                replace_existing=replace_existing,
            )
            # Réexécution idempotente : contenu métier identique, horodatages neufs.
            rerun_timestamp = utc_now_iso()
            rerun_documents = build_forecast_documents(
                series,
                model,
                forecast_timestamp=rerun_timestamp,
                generated_at=rerun_timestamp,
                origin=origin,
                horizon=HORIZON_HOURS,
                model_version=model_version,
                model_type=model_type,
                model_params=model_params,
                prediction=publication_prediction,
            )
            rerun_report = publish_forecast(
                db,
                rerun_documents,
                expected_zones=series.zones,
                expected_targets=target_isos,
                horizon=HORIZON_HOURS,
                replace_existing=False,
            )
            explain = explain_forecast_queries(
                db,
                dataset_version=dataset,
                run_id=run_id,
                model_version=model_version,
                zone_id=161 if 161 in series.zones else series.zones[0],
                start_iso=target_isos[0],
                end_exclusive_iso=(target_hours[0] + timedelta(days=1)).isoformat(),
            )
            sample_zone = 161 if 161 in series.zones else series.zones[0]
            sample_documents = [
                doc
                for doc in documents
                if int(doc["pickup_location_id"]) == int(sample_zone)
            ][:2]
            publication = {
                "manifest_type": "forecast_publication_manifest",
                "generated_at": utc_now_iso(),
                "dataset_version": dataset,
                "run_id": run_id,
                "model_version": model_version,
                "model_type": model_type,
                "model_params": model_params,
                "forecast_origin": origin.isoformat(),
                "horizon_hours": HORIZON_HOURS,
                "target_hours": target_isos,
                "first_publication": first_report,
                "idempotent_rerun": rerun_report,
                "explain_queries": explain,
                "sample_documents": sample_documents,
            }

        result = {
            "audit": audit,
            "evaluation": evaluation,
            "publication": publication,
        }
        if evidence_dir is not None:
            _json_dump(evidence_dir / "phase-a-audit.json", audit)
            _json_dump(evidence_dir / "forecast-evaluation.json", evaluation)
            if publication is not None:
                _json_dump(evidence_dir / "forecast-publication-manifest.json", publication)
        return result
    finally:
        client.close()


def build_parser() -> argparse.ArgumentParser:
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mongo-uri", default=settings.mongo_uri)
    parser.add_argument("--mongo-db", default=settings.mongodb_db)
    parser.add_argument("--dataset-version", default=settings.dataset_version)
    parser.add_argument("--model-version", default=DEFAULT_MODEL_VERSION)
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--replace-existing", action="store_true")
    parser.add_argument("--evidence-dir", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result = run_forecast(
        mongo_uri=args.mongo_uri,
        mongo_db=args.mongo_db,
        dataset_version=args.dataset_version,
        model_version=args.model_version,
        publish=args.publish,
        replace_existing=args.replace_existing,
        evidence_dir=args.evidence_dir,
    )
    summary: dict[str, Any] = {
        "dataset_version": result["audit"]["dataset_version"],
        "run_id": result["audit"]["run_id"],
        "zones": result["audit"]["zones"],
        "hours": result["audit"]["hours"],
        "documents_loaded": result["audit"]["documents_loaded"],
        "coverage_ratio": result["audit"]["coverage_ratio"],
        "selected_params": result["evaluation"]["model"]["params"],
        "validation_common_mask": {
            name: result["evaluation"]["validation"]["metrics_common_mask"][name]
            for name in (
                "baseline_naive_t24",
                "baseline_seasonal_t168",
                "candidate_seasonal_blend",
            )
        },
        "test_common_mask": {
            name: result["evaluation"]["test"]["metrics_common_mask"][name]
            for name in (
                "baseline_naive_t24",
                "baseline_seasonal_t168",
                "candidate_seasonal_blend",
            )
        },
        "leakage_all_passed": result["evaluation"]["leakage_checks"]["all_passed"],
    }
    if result["publication"] is not None:
        pub = result["publication"]
        summary["publication"] = {
            "action": pub["first_publication"]["action"],
            "documents": pub["first_publication"]["verification"]["counts"]["stored_total"],
            "integrity": pub["first_publication"]["verification"]["all_passed"],
            "rerun_action": pub["idempotent_rerun"]["action"],
            "rerun_written": pub["idempotent_rerun"]["counts_written"],
            "rerun_skipped": pub["idempotent_rerun"]["counts_skipped"],
        }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
