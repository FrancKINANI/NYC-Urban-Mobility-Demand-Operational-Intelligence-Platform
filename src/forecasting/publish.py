"""Publication MongoDB versionnée et idempotente de `forecast_hourly_zone` (T064).

Politique :
- clé logique unique `(dataset_version, model_version, pickup_location_id, target_hour)` ;
- un même `model_version` publié avec des prédictions, paramètres, origine ou run
  différents n'est jamais écrasé silencieusement : la publication échoue sauf
  option explicite `replace_existing=True` ;
- une réexécution strictement identique est un no-op idempotent (aucune écriture,
  `forecast_timestamp`/`generated_at` d'origine conservés) ;
- contrôles d'intégrité après écriture (comptages global/zone/heure, horizons,
  valeurs finies >= 0, index unique présent).
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from pymongo import ReplaceOne
from pymongo.database import Database

from src.forecasting.evaluation import (
    FORECAST_ORIGIN,
    HORIZON_HOURS,
    MODEL_TYPE,
    MODEL_TYPE_V2,
    MODEL_VERSION,
    MODEL_VERSION_V2,
    FittedForecastModel,
    TwoLagBlendParams,
    lag_source_indices,
    predict_candidate,
    predict_seasonal_blend_v2,
)
from src.forecasting.series import TIMEZONE_NAME, DemandSeries

FORECAST_COLLECTION = "forecast_hourly_zone"

UNIQUE_INDEX_NAME = "forecast_unique_logical_key"
UNIQUE_INDEX_KEYS = [
    ("dataset_version", 1),
    ("model_version", 1),
    ("pickup_location_id", 1),
    ("target_hour", 1),
]
QUERY_INDEX_NAME = "forecast_query_by_run_target"
QUERY_INDEX_KEYS = [
    ("dataset_version", 1),
    ("run_id", 1),
    ("model_version", 1),
    ("target_hour", 1),
    ("pickup_location_id", 1),
]
LATEST_INDEX_NAME = "forecast_latest_model"
LATEST_INDEX_KEYS = [
    ("dataset_version", 1),
    ("run_id", 1),
    ("forecast_timestamp", -1),
    ("model_version", -1),
]

CORE_FIELDS = (
    "dataset_version",
    "run_id",
    "model_version",
    "model_type",
    "forecast_origin",
    "horizon_hour",
    "target_hour",
    "timezone",
    "pickup_location_id",
    "predicted_pickups",
    "training_start",
    "training_end",
    "model_params",
)

DOCUMENT_FIELDS = CORE_FIELDS + ("forecast_timestamp", "generated_at")


class ForecastPublicationError(ValueError):
    """Erreur de validation ou de politique de publication des prévisions."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def forecast_document_id(
    dataset_version: str,
    model_version: str,
    target_hour: str,
    pickup_location_id: int,
) -> str:
    return f"{dataset_version}|{model_version}|{target_hour[:16]}|{pickup_location_id}"


def build_forecast_documents(
    series: DemandSeries,
    model: FittedForecastModel,
    *,
    forecast_timestamp: str | None = None,
    generated_at: str | None = None,
    origin: datetime = FORECAST_ORIGIN,
    horizon: int = HORIZON_HOURS,
    model_version: str = MODEL_VERSION,
    model_type: str | None = None,
    model_params: dict[str, Any] | None = None,
    prediction: np.ndarray | None = None,
) -> list[dict[str, Any]]:
    """Construit les documents de prévision pour une fenêtre de `horizon` heures."""
    hour_index = {hour: index for index, hour in enumerate(series.hours)}
    if origin not in hour_index:
        raise ForecastPublicationError(f"origine absente de la grille : {origin.isoformat()}")
    origin_index = hour_index[origin]
    target_hours = [origin + timedelta(hours=step) for step in range(1, horizon + 1)]
    missing = [hour.isoformat() for hour in target_hours if hour not in hour_index]
    if missing:
        raise ForecastPublicationError(f"heures cibles absentes de la grille : {missing}")
    target_indices = np.array([hour_index[hour] for hour in target_hours], dtype=np.int32)
    if not np.all(target_indices > origin_index):
        raise ForecastPublicationError("une cible doit être strictement postérieure à l'origine")
    if not np.all(np.diff(target_indices) == 1):
        raise ForecastPublicationError("les heures cibles doivent être contiguës dans la grille")
    lags_to_check = {int(model.params.lag_hours)}
    if model_version == MODEL_VERSION_V2 or (model_type or "") == MODEL_TYPE_V2:
        lags_to_check.update({24, 168})
    for lag_hours in sorted(lags_to_check):
        lag_source = lag_source_indices(series.hours, lag_hours)
        valid_sources = lag_source[target_indices]
        valid_sources = valid_sources[valid_sources >= 0]
        if np.any(valid_sources > origin_index):
            raise ForecastPublicationError(
                "une source de lag est postérieure à l'origine de prévision (fuite)"
            )
    if prediction is None:
        if model_version == MODEL_VERSION_V2 or (model_type or "") == MODEL_TYPE_V2:
            candidate_v2 = predict_seasonal_blend_v2(
                model,
                series.hours,
                series.values,
                target_indices,
                lag_source_indices(series.hours, 24),
                lag_source_indices(series.hours, 168),
                TwoLagBlendParams(),
            )
            prediction_values = candidate_v2.prediction
        else:
            candidate = predict_candidate(
                model,
                series.hours,
                series.values,
                target_indices,
                lag_source_indices(series.hours, model.params.lag_hours),
            )
            prediction_values = candidate.prediction
    else:
        prediction_values = np.asarray(prediction, dtype=np.float64)
        if prediction_values.shape != (len(series.zones), horizon):
            raise ForecastPublicationError(
                "prédiction fournie de dimension incompatible (zones × horizon)"
            )
    timestamp = forecast_timestamp or utc_now_iso()
    generated = generated_at or timestamp
    resolved_model_type = model_type or (
        MODEL_TYPE_V2 if model_version == MODEL_VERSION_V2 else MODEL_TYPE
    )
    if model_params is not None:
        resolved_model_params = model_params
    elif model_version == MODEL_VERSION_V2:
        resolved_model_params = {
            **model.params.to_dict(),
            **TwoLagBlendParams().to_dict(),
        }
    else:
        resolved_model_params = model.params.to_dict()
    training_start = series.hours[model.fit_start_index].isoformat()
    training_end = series.hours[model.fit_end_index].isoformat()
    documents: list[dict[str, Any]] = []
    for horizon_hour, (target_hour, column) in enumerate(zip(target_hours, range(horizon)), start=1):
        target_iso = target_hour.isoformat()
        for row, zone in enumerate(series.zones):
            predicted = max(0.0, round(float(prediction_values[row, column]), 3))
            document_id = forecast_document_id(
                series.dataset_version, model_version, target_iso, zone
            )
            documents.append(
                {
                    "_id": document_id,
                    "dataset_version": series.dataset_version,
                    "run_id": series.run_id,
                    "model_version": model_version,
                    "model_type": resolved_model_type,
                    "forecast_origin": origin.isoformat(),
                    "forecast_timestamp": timestamp,
                    "horizon_hour": horizon_hour,
                    "target_hour": target_iso,
                    "timezone": TIMEZONE_NAME,
                    "pickup_location_id": int(zone),
                    "predicted_pickups": predicted,
                    "generated_at": generated,
                    "training_start": training_start,
                    "training_end": training_end,
                    "model_params": resolved_model_params,
                }
            )
    return documents


def _core(doc: dict[str, Any]) -> dict[str, Any]:
    return {field: doc.get(field) for field in CORE_FIELDS}


def plan_publication(
    existing_docs: list[dict[str, Any]],
    new_docs: list[dict[str, Any]],
    *,
    replace_existing: bool = False,
) -> dict[str, Any]:
    """Décide insert / no-op / refus / remplacement explicite (aucun écrasement silencieux)."""
    if not new_docs:
        raise ForecastPublicationError("Aucun document de prévision à publier.")
    existing_by_id = {doc["_id"]: doc for doc in existing_docs}
    new_by_id = {doc["_id"]: doc for doc in new_docs}
    if not existing_by_id:
        return {
            "action": "insert",
            "ids_to_write": list(new_by_id.keys()),
            "ids_to_delete": [],
            "skipped": 0,
        }
    same_ids = set(existing_by_id) == set(new_by_id)
    same_core = same_ids and all(
        _core(existing_by_id[doc_id]) == _core(new_by_id[doc_id])
        for doc_id in new_by_id
    )
    if same_core:
        return {
            "action": "noop",
            "ids_to_write": [],
            "ids_to_delete": [],
            "skipped": len(new_by_id),
        }
    if not replace_existing:
        differing = [
            doc_id
            for doc_id in sorted(set(existing_by_id) & set(new_by_id))
            if _core(existing_by_id[doc_id]) != _core(new_by_id[doc_id])
        ][:5]
        raise ForecastPublicationError(
            "Publication refusée : des documents existent déjà pour "
            f"dataset_version={new_docs[0]['dataset_version']!r}, "
            f"model_version={new_docs[0]['model_version']!r} avec un contenu, "
            "une origine, un run ou un jeu de clés différent "
            f"(exemples d'_id divergents : {differing or 'clés différentes'}). "
            "Utiliser un nouveau model_version ou --replace-existing explicitement."
        )
    return {
        "action": "replace",
        "ids_to_write": list(new_by_id.keys()),
        "ids_to_delete": sorted(set(existing_by_id) - set(new_by_id)),
        "skipped": 0,
    }


def validate_forecast_documents(
    documents: list[dict[str, Any]],
    *,
    expected_zones: list[int] | None = None,
    expected_targets: list[str] | None = None,
    horizon: int = HORIZON_HOURS,
) -> dict[str, Any]:
    if not documents:
        raise ForecastPublicationError("Aucun document de prévision à publier.")
    ids: set[str] = set()
    consistent: dict[str, Any] = {}
    zones: set[int] = set()
    targets: set[str] = set()
    per_zone_horizons: dict[int, set[int]] = {}
    for doc in documents:
        missing = [field for field in DOCUMENT_FIELDS if field not in doc]
        if missing:
            raise ForecastPublicationError(f"Champs manquants dans {doc.get('_id')} : {missing}")
        doc_id = doc["_id"]
        if doc_id in ids:
            raise ForecastPublicationError(f"_id dupliqué : {doc_id}")
        ids.add(doc_id)
        predicted = doc["predicted_pickups"]
        if isinstance(predicted, bool) or not isinstance(predicted, (int, float)):
            raise ForecastPublicationError(f"predicted_pickups invalide : {doc_id}")
        if predicted != predicted or predicted < 0 or predicted == float("inf"):
            raise ForecastPublicationError(f"predicted_pickups invalide : {doc_id}")
        horizon_hour = doc["horizon_hour"]
        if (
            isinstance(horizon_hour, bool)
            or not isinstance(horizon_hour, int)
            or not (1 <= horizon_hour <= horizon)
        ):
            raise ForecastPublicationError(f"horizon_hour invalide : {doc_id}")
        zone = doc["pickup_location_id"]
        if isinstance(zone, bool) or not isinstance(zone, int):
            raise ForecastPublicationError(f"pickup_location_id invalide : {doc_id}")
        try:
            target = datetime.fromisoformat(doc["target_hour"])
            origin = datetime.fromisoformat(doc["forecast_origin"])
        except (TypeError, ValueError) as exc:
            raise ForecastPublicationError(f"horodatage invalide : {doc_id}") from exc
        if int((target - origin).total_seconds() // 3600) != horizon_hour:
            raise ForecastPublicationError(f"horizon_hour incohérent avec target_hour : {doc_id}")
        if doc["timezone"] != TIMEZONE_NAME:
            raise ForecastPublicationError(f"timezone incohérente : {doc_id}")
        expected_id = forecast_document_id(
            doc["dataset_version"],
            doc["model_version"],
            doc["target_hour"],
            zone,
        )
        if doc_id != expected_id:
            raise ForecastPublicationError(f"_id non conforme à la clé logique : {doc_id}")
        for field in (
            "dataset_version",
            "run_id",
            "model_version",
            "model_type",
            "forecast_origin",
            "forecast_timestamp",
            "timezone",
            "training_start",
            "training_end",
            "model_params",
            "generated_at",
        ):
            value = doc[field]
            if field not in consistent:
                consistent[field] = value
            elif consistent[field] != value:
                raise ForecastPublicationError(f"Champ {field} incohérent entre documents.")
        zones.add(zone)
        targets.add(doc["target_hour"])
        per_zone_horizons.setdefault(zone, set()).add(horizon_hour)

    if expected_zones is not None and zones != set(expected_zones):
        raise ForecastPublicationError(
            f"Zones publiées ({len(zones)}) différentes des zones attendues ({len(expected_zones)})."
        )
    if expected_targets is not None and targets != set(expected_targets):
        raise ForecastPublicationError(
            f"Heures cibles publiées ({len(targets)}) différentes des cibles attendues."
        )
    if len(documents) != len(zones) * len(targets):
        raise ForecastPublicationError(
            "Couverture incomplète : chaque couple (zone, target_hour) doit exister une fois."
        )
    expected_horizons = set(range(1, horizon + 1))
    for zone, horizon_set in per_zone_horizons.items():
        if horizon_set != expected_horizons:
            raise ForecastPublicationError(
                f"Horizons incomplets pour la zone {zone} : {sorted(horizon_set)}"
            )
    return {
        "documents": len(documents),
        "zones": len(zones),
        "target_hours": len(targets),
        "horizons_per_zone": horizon,
    }


def init_indexes(
    db: Database, *, collection_name: str = FORECAST_COLLECTION
) -> list[dict[str, Any]]:
    collection = db[collection_name]
    specs = [
        (UNIQUE_INDEX_NAME, UNIQUE_INDEX_KEYS, True),
        (QUERY_INDEX_NAME, QUERY_INDEX_KEYS, False),
        (LATEST_INDEX_NAME, LATEST_INDEX_KEYS, False),
    ]
    created: list[dict[str, Any]] = []
    for name, keys, unique in specs:
        created_name = collection.create_index(keys, name=name, unique=unique)
        created.append(
            {
                "collection": collection_name,
                "name": created_name,
                "unique": unique,
                "keys": [list(key) for key in keys],
            }
        )
    return created


def _write_batches(collection: Any, documents: list[dict[str, Any]], batch_size: int) -> int:
    written = 0
    batch: list[ReplaceOne] = []
    for doc in documents:
        batch.append(ReplaceOne({"_id": doc["_id"]}, doc, upsert=True))
        written += 1
        if len(batch) >= batch_size:
            collection.bulk_write(batch, ordered=False)
            batch.clear()
    if batch:
        collection.bulk_write(batch, ordered=False)
    return written


def verify_publication(
    db: Database,
    *,
    dataset_version: str,
    run_id: str,
    model_version: str,
    expected_zones: list[int],
    expected_targets: list[str],
    horizon: int = HORIZON_HOURS,
    collection_name: str = FORECAST_COLLECTION,
) -> dict[str, Any]:
    collection = db[collection_name]
    match = {"dataset_version": dataset_version, "model_version": model_version}
    total = collection.count_documents(match)
    run_total = collection.count_documents({**match, "run_id": run_id})
    expected_total = len(expected_zones) * len(expected_targets)

    zone_counts = {
        int(row["_id"]): int(row["count"])
        for row in collection.aggregate(
            [
                {"$match": match},
                {"$group": {"_id": "$pickup_location_id", "count": {"$sum": 1}}},
            ]
        )
    }
    horizon_counts = {
        int(row["_id"]): int(row["count"])
        for row in collection.aggregate(
            [
                {"$match": match},
                {"$group": {"_id": "$horizon_hour", "count": {"$sum": 1}}},
            ]
        )
    }
    distinct_targets = sorted(collection.distinct("target_hour", match))
    duplicates = list(
        collection.aggregate(
            [
                {"$match": match},
                {
                    "$group": {
                        "_id": {
                            "zone": "$pickup_location_id",
                            "target_hour": "$target_hour",
                        },
                        "count": {"$sum": 1},
                    }
                },
                {"$match": {"count": {"$gt": 1}}},
                {"$limit": 5},
            ]
        )
    )
    invalid_predicted = collection.count_documents(
        {**match, "$or": [{"predicted_pickups": {"$lt": 0}}, {"predicted_pickups": None}]}
    )
    missing_fields = collection.count_documents(
        {
            **match,
            "$or": [
                {field: {"$exists": False}} for field in DOCUMENT_FIELDS
            ],
        }
    )
    index_info = collection.index_information()
    unique_index = index_info.get(UNIQUE_INDEX_NAME)
    unique_index_ok = bool(unique_index and unique_index.get("unique") is True)
    expected_zone_set = set(expected_zones)
    per_zone_ok = set(zone_counts) == expected_zone_set and all(
        count == len(expected_targets) for count in zone_counts.values()
    )
    per_horizon_ok = set(horizon_counts) == set(range(1, horizon + 1)) and all(
        count == len(expected_zones) for count in horizon_counts.values()
    )
    checks = {
        "total_count_matches": total == expected_total,
        "run_count_matches": run_total == expected_total,
        "per_zone_complete": per_zone_ok,
        "per_horizon_complete": per_horizon_ok,
        "target_hours_match": distinct_targets == sorted(expected_targets),
        "no_duplicate_logical_key": len(duplicates) == 0,
        "predicted_pickups_valid": invalid_predicted == 0,
        "required_fields_present": missing_fields == 0,
        "unique_index_present": unique_index_ok,
    }
    return {
        "checks": checks,
        "all_passed": all(checks.values()),
        "counts": {
            "expected": expected_total,
            "stored_total": total,
            "stored_run": run_total,
            "zones": len(zone_counts),
            "expected_zones": len(expected_zones),
            "target_hours": len(distinct_targets),
            "expected_target_hours": len(expected_targets),
            "horizons": sorted(horizon_counts),
        },
        "duplicate_groups_sample": len(duplicates),
        "unique_index": {
            "name": UNIQUE_INDEX_NAME,
            "present": unique_index is not None,
            "unique": bool(unique_index and unique_index.get("unique") is True),
        },
    }


def publish_forecast(
    db: Database,
    documents: list[dict[str, Any]],
    *,
    expected_zones: list[int] | None = None,
    expected_targets: list[str] | None = None,
    horizon: int = HORIZON_HOURS,
    replace_existing: bool = False,
    batch_size: int = 1000,
) -> dict[str, Any]:
    started_at = utc_now_iso()
    t0 = time.perf_counter()
    summary = validate_forecast_documents(
        documents,
        expected_zones=expected_zones,
        expected_targets=expected_targets,
        horizon=horizon,
    )
    first = documents[0]
    dataset_version = first["dataset_version"]
    run_id = first["run_id"]
    model_version = first["model_version"]
    collection = db[FORECAST_COLLECTION]
    indexes = init_indexes(db)
    existing = list(
        collection.find(
            {"dataset_version": dataset_version, "model_version": model_version}
        )
    )
    plan = plan_publication(existing, documents, replace_existing=replace_existing)
    new_by_id = {doc["_id"]: doc for doc in documents}
    written = 0
    deleted = 0
    if plan["action"] == "replace" and plan["ids_to_delete"]:
        result = collection.delete_many({"_id": {"$in": plan["ids_to_delete"]}})
        deleted = int(result.deleted_count)
    if plan["ids_to_write"]:
        written = _write_batches(
            collection, [new_by_id[doc_id] for doc_id in plan["ids_to_write"]], batch_size
        )
    verification = verify_publication(
        db,
        dataset_version=dataset_version,
        run_id=run_id,
        model_version=model_version,
        expected_zones=expected_zones or sorted({int(d["pickup_location_id"]) for d in documents}),
        expected_targets=expected_targets or sorted({d["target_hour"] for d in documents}),
        horizon=horizon,
    )
    if not verification["all_passed"]:
        raise ForecastPublicationError(
            f"Contrôles d'intégrité échoués : {verification['checks']}"
        )
    completed_at = utc_now_iso()
    return {
        "status": "SUCCEEDED",
        "collection": FORECAST_COLLECTION,
        "dataset_version": dataset_version,
        "run_id": run_id,
        "model_version": model_version,
        "model_type": first["model_type"],
        "forecast_origin": first["forecast_origin"],
        "forecast_timestamp": first["forecast_timestamp"],
        "generated_at": first["generated_at"],
        "action": plan["action"],
        "idempotent_rerun": plan["action"] == "noop",
        "replace_existing": replace_existing,
        "counts_expected": summary,
        "counts_written": written,
        "counts_skipped": plan["skipped"],
        "counts_deleted": deleted,
        "verification": verification,
        "indexes": indexes,
        "started_at": started_at,
        "completed_at": completed_at,
        "duration_seconds": round(time.perf_counter() - t0, 3),
    }


def _plan_stages(plan: dict[str, Any]) -> list[str]:
    stages: list[str] = []
    current: Any = plan
    while isinstance(current, dict):
        if "stage" in current:
            stages.append(str(current["stage"]))
        if "inputStage" in current:
            current = current["inputStage"]
        elif "queryPlan" in current:
            current = current["queryPlan"]
        elif "winningPlan" in current:
            current = current["winningPlan"]
        elif "inputStages" in current and current["inputStages"]:
            for sub in current["inputStages"]:
                stages.extend(_plan_stages(sub))
            break
        else:
            break
    return stages


def _index_names(plan: dict[str, Any]) -> list[str]:
    names: list[str] = []
    if isinstance(plan, dict):
        if "indexName" in plan:
            names.append(str(plan["indexName"]))
        for key in ("inputStage", "queryPlan", "winningPlan"):
            if key in plan:
                names.extend(_index_names(plan[key]))
        if "inputStages" in plan and isinstance(plan["inputStages"], list):
            for sub in plan["inputStages"]:
                names.extend(_index_names(sub))
    return names


def explain_forecast_queries(
    db: Database,
    *,
    dataset_version: str,
    run_id: str,
    model_version: str,
    zone_id: int,
    start_iso: str,
    end_exclusive_iso: str,
) -> list[dict[str, Any]]:
    collection = db[FORECAST_COLLECTION]
    base = {
        "dataset_version": dataset_version,
        "run_id": run_id,
        "model_version": model_version,
        "target_hour": {"$gte": start_iso, "$lt": end_exclusive_iso},
    }
    queries = [
        (
            "forecast_zone_day",
            collection.find({**base, "pickup_location_id": zone_id})
            .sort([("target_hour", 1), ("pickup_location_id", 1)]),
        ),
        (
            "forecast_all_zones_day",
            collection.find(base).sort([("target_hour", 1), ("pickup_location_id", 1)]),
        ),
        (
            "forecast_latest_model",
            collection.find(
                {"dataset_version": dataset_version, "run_id": run_id},
                {"_id": 0, "model_version": 1},
            )
            .sort([("forecast_timestamp", -1), ("model_version", -1)])
            .limit(1),
        ),
    ]
    results: list[dict[str, Any]] = []
    for label, cursor in queries:
        explain = cursor.explain()
        winning = explain.get("queryPlanner", {}).get("winningPlan", {})
        stats = explain.get("executionStats", {})
        results.append(
            {
                "query": label,
                "stages": _plan_stages(winning),
                "index_names": _index_names(winning),
                "n_returned": stats.get("nReturned"),
                "total_keys_examined": stats.get("totalKeysExamined"),
                "total_docs_examined": stats.get("totalDocsExamined"),
                "execution_time_millis": stats.get("executionTimeMillis"),
            }
        )
    return results
