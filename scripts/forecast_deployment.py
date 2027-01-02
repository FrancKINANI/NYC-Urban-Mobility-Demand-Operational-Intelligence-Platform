#!/usr/bin/env python3
"""Déploiement opérationnel de `forecast_hourly_zone` (Mission 015.1).

Sous-commandes :
- `candidate` : génère et valide les documents candidats sans aucune écriture ;
- `publish` : sauvegarde, staging validé, bascule atomique `renameCollection`,
  réexécution idempotente et vérification post-publication ;
- `verify` : vérifie l'état actif d'une version publiée ;
- `rollback` : restaure une sauvegarde exacte et bascule atomiquement ;
- `invalidate-cache` : invalidation Redis ciblée `SCAN` + `DEL` (jamais FLUSHDB).

Aucune opération destructive sur la collection active n'a lieu avant validation
complète du staging. Les preuves JSON et artefacts sont écrits aux chemins fournis.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pymongo import MongoClient

from src.cache.maintenance import invalidate_forecast_cache, make_redis_client
from src.core.config import Settings
from src.forecasting.deployment import (
    activate_staged_publication,
    candidate_validation_summary,
    collection_state,
    documents_digest,
    export_collection_backup,
    load_candidate_artifact,
    rollback_to_backup,
    stage_publication,
    validate_candidate_artifact,
    write_candidate_artifact,
)
from src.forecasting.evaluation import (
    HORIZON_HOURS,
    MODEL_TYPE_V2,
    MODEL_VERSION_V2,
    TwoLagBlendParams,
)
from src.forecasting.publish import (
    CORE_FIELDS,
    DOCUMENT_FIELDS,
    FORECAST_COLLECTION,
    explain_forecast_queries,
    validate_forecast_documents,
    verify_publication,
)
from src.forecasting.run_forecast import generate_candidate_documents


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _db_hash(db: Any) -> str:
    return str(db.command("dbHash")["md5"])


def _count_model(db: Any, model_version: str) -> int:
    return int(
        db[FORECAST_COLLECTION].count_documents({"model_version": model_version})
    )


def _default_resolution(db: Any, dataset_version: str, run_id: str) -> str | None:
    doc = db[FORECAST_COLLECTION].find_one(
        {"dataset_version": dataset_version, "run_id": run_id},
        {"_id": 0, "model_version": 1},
        sort=[("forecast_timestamp", -1), ("model_version", -1)],
    )
    return str(doc["model_version"]) if doc and doc.get("model_version") else None


def cmd_candidate(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    client = MongoClient(args.mongo_uri or settings.mongo_uri, serverSelectionTimeoutMS=10_000)
    try:
        db = client[args.mongo_db or settings.mongodb_db]
        before_count = db[FORECAST_COLLECTION].count_documents({})
        before_dbhash = _db_hash(db)
        generated = generate_candidate_documents(
            db,
            dataset_version=args.dataset_version,
            model_version=args.model_version,
        )
        documents = generated["documents"]
        summary = validate_forecast_documents(
            documents,
            expected_zones=generated["zones"],
            expected_targets=generated["target_isos"],
            horizon=HORIZON_HOURS,
        )
        validate_candidate_artifact(documents)
        artifact = write_candidate_artifact(documents, args.artifact)
        after_count = db[FORECAST_COLLECTION].count_documents({})
        after_dbhash = _db_hash(db)
        stats = candidate_validation_summary(documents)
        # Vérifications détaillées A3 (lecture seule, aucune publication).
        values = [float(doc["predicted_pickups"]) for doc in documents]
        origins = sorted({doc["forecast_origin"] for doc in documents})
        targets = sorted({doc["target_hour"] for doc in documents})
        expected_params = TwoLagBlendParams().to_dict()
        model_params = generated["model_params"]
        checks = {
            "count_6288": len(documents) == 6288 == 262 * 24,
            "zones_262": summary["zones"] == 262 and len(generated["zones"]) == 262,
            "horizons_24_each": stats["horizons"] == list(range(1, 25))
            and all(
                sum(1 for d in documents if d["horizon_hour"] == h) == 262
                for h in range(1, 25)
            ),
            "unique_logical_keys": len({doc["_id"] for doc in documents}) == len(documents),
            "required_fields_present": all(
                all(field in doc for field in DOCUMENT_FIELDS) for doc in documents
            ),
            "values_finite_non_negative_numeric": all(
                isinstance(doc["predicted_pickups"], (int, float))
                and not isinstance(doc["predicted_pickups"], bool)
                and float(doc["predicted_pickups"]) == float(doc["predicted_pickups"])
                and float(doc["predicted_pickups"]) >= 0
                and float(doc["predicted_pickups"]) != float("inf")
                for doc in documents
            ),
            "model_version_v2": all(
                doc["model_version"] == MODEL_VERSION_V2 for doc in documents
            )
            and generated["model_version"] == MODEL_VERSION_V2,
            "model_type_v2": all(doc["model_type"] == MODEL_TYPE_V2 for doc in documents)
            and generated["model_type"] == MODEL_TYPE_V2,
            "model_params_conform_mission015": all(
                all(doc["model_params"].get(key) == value for key, value in expected_params.items())
                and doc["model_params"].get("weekly_lag_weight") == 0.3
                and doc["model_params"].get("lag_hours") == 168
                for doc in documents
            )
            and model_params.get("profile_weight") == 0.6
            and model_params.get("lag24_weight") == 0.1
            and model_params.get("lag168_weight") == 0.3
            and model_params.get("alpha_zone_hour") == 1.0
            and model_params.get("alpha_zone_hour_dow") == 1.0
            and model_params.get("weekly_lag_weight") == 0.3
            and model_params.get("lag_hours") == 168,
            "provenance_matches_active_run": all(
                doc["dataset_version"] == generated["dataset_version"]
                and doc["run_id"] == generated["run_id"]
                for doc in documents
            ),
            "origin_and_targets_exact": origins == ["2025-10-31T23:00:00"]
            and targets
            == [
                f"2025-11-01T{hour:02d}:00:00" for hour in range(24)
            ],
            "training_dates_exact": all(
                doc["training_start"] == "2025-01-01T00:00:00"
                and doc["training_end"] == "2025-08-31T23:00:00"
                and doc["timezone"] == "America/New_York"
                for doc in documents
            ),
            "forecast_timestamp_consistent": len(
                {doc["forecast_timestamp"] for doc in documents}
            )
            == 1
            and len({doc["generated_at"] for doc in documents}) == 1,
            "absence_not_implicit_zero": stats["zero_predictions"]
            == (generated["prediction_stats"] or {}).get("zero_predictions_raw", 0)
            and (generated["prediction_stats"] or {}).get("finite_predictions") == 6288,
            "no_publication_performed": before_count == after_count
            and before_dbhash == after_dbhash,
        }
        all_passed = all(checks.values())
        evidence = {
            "manifest_type": "forecast_v2_prepublication_validation",
            "captured_at": utc_now_iso(),
            "mongo_uri": args.mongo_uri or settings.mongo_uri,
            "database": db.name,
            "collection": FORECAST_COLLECTION,
            "publication_performed": not (
                before_count == after_count and before_dbhash == after_dbhash
            ),
            "collection_state_before": {
                "count": before_count,
                "dbHash": before_dbhash,
            },
            "collection_state_after": {
                "count": after_count,
                "dbHash": after_dbhash,
            },
            "artifact": artifact,
            "candidate_summary": stats,
            "validation_summary": summary,
            "prediction_stats": generated["prediction_stats"],
            "provenance": {
                "dataset_version": generated["dataset_version"],
                "run_id": generated["run_id"],
                "model_version": generated["model_version"],
                "model_type": generated["model_type"],
                "model_type_label": generated["model_type_label"],
                "model_params": generated["model_params"],
                "selection": generated["selection"],
                "forecast_origin": generated["origin"].isoformat(),
                "forecast_timestamp": generated["forecast_timestamp"],
                "generated_at": generated["generated_at"],
                "target_hours": generated["target_isos"],
                "training_start": generated["training_start"],
                "training_end": generated["training_end"],
            },
            "checks": checks,
            "all_passed": all_passed,
        }
        _write_json(Path(args.evidence), evidence)
        print(
            json.dumps(
                {
                    "all_passed": all_passed,
                    "checks": checks,
                    "artifact": artifact,
                    "predicted_min": stats["predicted_min"],
                    "predicted_max": stats["predicted_max"],
                    "zero_predictions": stats["zero_predictions"],
                    "prediction_stats": generated["prediction_stats"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if all_passed else 1
    finally:
        client.close()


def cmd_publish(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    client = MongoClient(args.mongo_uri or settings.mongo_uri, serverSelectionTimeoutMS=10_000)
    try:
        db = client[args.mongo_db or settings.mongodb_db]
        backup_path = Path(args.backup)
        if backup_path.exists() and not args.overwrite_backup:
            raise SystemExit(
                f"Sauvegarde déjà existante (refus d'écraser) : {backup_path}"
            )
        documents = load_candidate_artifact(args.artifact)
        validate_candidate_artifact(documents)
        first = documents[0]
        dataset_version = str(first["dataset_version"])
        run_id = str(first["run_id"])
        model_version = str(first["model_version"])
        expected_zones = sorted({int(doc["pickup_location_id"]) for doc in documents})
        expected_targets = sorted({str(doc["target_hour"]) for doc in documents})

        backup_report = export_collection_backup(db, backup_path)
        source_state = collection_state(db, FORECAST_COLLECTION)
        staged = stage_publication(
            db,
            documents,
            expected_zones=expected_zones,
            expected_targets=expected_targets,
            horizon=HORIZON_HOURS,
            replace_existing=False,
        )
        activation = activate_staged_publication(db, staged)

        # Réexécution idempotente : doit être un NOOP confirmé sans écriture.
        rerun_stage = stage_publication(
            db,
            documents,
            expected_zones=expected_zones,
            expected_targets=expected_targets,
            horizon=HORIZON_HOURS,
            replace_existing=False,
        )
        rerun_activation = activate_staged_publication(db, rerun_stage)

        live_state = collection_state(db, FORECAST_COLLECTION)
        live_docs = list(
            db[FORECAST_COLLECTION].find({}).sort("_id", 1)
        )
        v2_docs = [
            doc for doc in live_docs if doc.get("model_version") == model_version
        ]
        v1_docs = [
            doc
            for doc in live_docs
            if doc.get("model_version") != model_version
        ]
        verification = verify_publication(
            db,
            dataset_version=dataset_version,
            run_id=run_id,
            model_version=model_version,
            expected_zones=expected_zones,
            expected_targets=expected_targets,
            horizon=HORIZON_HOURS,
        )
        candidate_summary = candidate_validation_summary(documents)
        stored_v2_summary = candidate_validation_summary(v2_docs)
        counts_by_model: dict[str, int] = {}
        for doc in live_docs:
            mv = str(doc.get("model_version"))
            counts_by_model[mv] = counts_by_model.get(mv, 0) + 1

        # Cohérence de l'échantillon candidat / stocké.
        sample_zone = 161 if 161 in expected_zones else expected_zones[0]
        sample_candidate = sorted(
            [
                doc
                for doc in documents
                if int(doc["pickup_location_id"]) == sample_zone
            ],
            key=lambda doc: doc["_id"],
        )[:2]
        sample_stored = sorted(
            [
                doc
                for doc in v2_docs
                if int(doc["pickup_location_id"]) == sample_zone
            ],
            key=lambda doc: doc["_id"],
        )[:2]

        # Empreinte V1 avant/après : la sauvegarde contient l'état pré-bascule.
        from src.forecasting.deployment import _load_backup_documents

        backup_documents = _load_backup_documents(backup_path)
        v1_digest_before = documents_digest(backup_documents)
        v1_digest_after = documents_digest(v1_docs)

        numeric_values = [float(doc["predicted_pickups"]) for doc in v2_docs]
        null_predicted = sum(
            1 for doc in v2_docs if doc.get("predicted_pickups") is None
        )
        non_numeric = sum(
            1
            for doc in v2_docs
            if isinstance(doc.get("predicted_pickups"), bool)
            or not isinstance(doc.get("predicted_pickups"), (int, float))
        )
        index_names = sorted(
            name for name in db[FORECAST_COLLECTION].index_information() if name != "_id_"
        )
        expected_index_names = sorted(
            ["forecast_unique_logical_key", "forecast_query_by_run_target", "forecast_latest_model"]
        )
        leftover_temporary = sorted(
            name
            for name in db.list_collection_names()
            if name.startswith(("forecast_hourly_zone_staging_", "forecast_hourly_zone_restore_"))
        )
        default_model = _default_resolution(db, dataset_version, run_id)
        explain = explain_forecast_queries(
            db,
            dataset_version=dataset_version,
            run_id=run_id,
            model_version=model_version,
            zone_id=sample_zone,
            start_iso=expected_targets[0],
            end_exclusive_iso="2025-11-02T00:00:00",
        )
        post_checks = {
            "staging_verified_before_activation": staged["status"] == "STAGED"
            and staged["verification"]["all_passed"],
            "activation_atomic": activation["status"] == "ACTIVATED"
            and activation.get("atomic_operation") == "renameCollection dropTarget=true",
            "source_unchanged_before_switch": activation.get(
                "source_unchanged_before_switch"
            )
            is True,
            "idempotent_rerun_noop": rerun_stage["status"] == "NOOP"
            and rerun_stage.get("idempotent_rerun") is True
            and rerun_activation["status"] == "NOOP_CONFIRMED",
            "v2_count_6288": len(v2_docs) == 6288,
            "v1_preserved_6288": len(v1_docs) == 6288
            and counts_by_model.get("seasonal_blend_v1") == 6288,
            "total_12576": len(live_docs) == 12576,
            "v1_digest_unchanged": v1_digest_before == v1_digest_after,
            "v2_digest_matches_candidate": stored_v2_summary["canonical_sha256"]
            == candidate_summary["canonical_sha256"],
            "v2_core_digest_matches_candidate": stored_v2_summary["core_content_sha256"]
            == candidate_summary["core_content_sha256"],
            "verification_all_passed": verification["all_passed"],
            "unique_index_and_all_indexes_present": index_names
            == expected_index_names
            and verification["unique_index"]["unique"] is True,
            "model_version_consistent": stored_v2_summary["model_version"]
            == MODEL_VERSION_V2
            and stored_v2_summary["model_type"] == MODEL_TYPE_V2,
            "provenance_consistent": stored_v2_summary["dataset_version"]
            == dataset_version
            and stored_v2_summary["run_id"] == run_id,
            "dates_consistent": stored_v2_summary["forecast_origin"]
            == "2025-10-31T23:00:00"
            and stored_v2_summary["forecast_timestamp"]
            == candidate_summary["forecast_timestamp"]
            and stored_v2_summary["generated_at"] == candidate_summary["generated_at"],
            "values_numeric_finite_non_negative": null_predicted == 0
            and non_numeric == 0
            and all(
                value == value and value >= 0 and value != float("inf")
                for value in numeric_values
            ),
            "sample_matches_candidate": sample_candidate == sample_stored
            and len(sample_stored) == 2,
            "default_resolves_to_v2": default_model == MODEL_VERSION_V2,
            "no_leftover_temporary_collections": leftover_temporary == [],
            "live_digest_matches_target": live_state["digest"]
            == activation["after_state"]["digest"],
        }
        all_passed = all(post_checks.values())
        evidence = {
            "manifest_type": "forecast_v2_publication_validation",
            "captured_at": utc_now_iso(),
            "mongo_uri": args.mongo_uri or settings.mongo_uri,
            "database": db.name,
            "collection": FORECAST_COLLECTION,
            "deployment_strategy": "staging isolé + bascule atomique renameCollection(dropTarget=true)",
            "backup": backup_report,
            "staging": staged,
            "activation": activation,
            "idempotent_rerun": {
                "stage": rerun_stage,
                "activation": rerun_activation,
            },
            "post_publication": {
                "count_total": len(live_docs),
                "count_by_model_version": dict(sorted(counts_by_model.items())),
                "v2_verification": verification,
                "v1_preserved": {
                    "count": len(v1_docs),
                    "digest_before": v1_digest_before,
                    "digest_after": v1_digest_after,
                    "unchanged": v1_digest_before == v1_digest_after,
                },
                "v2_stored": stored_v2_summary,
                "candidate": candidate_summary,
                "candidate_matches_stored": {
                    "canonical_sha256": stored_v2_summary["canonical_sha256"]
                    == candidate_summary["canonical_sha256"],
                    "core_content_sha256": stored_v2_summary["core_content_sha256"]
                    == candidate_summary["core_content_sha256"],
                },
                "sample_zone": sample_zone,
                "sample_candidate_documents": sample_candidate,
                "sample_stored_documents": sample_stored,
                "sample_matches_candidate": sample_candidate == sample_stored,
                "values": {
                    "null_predicted": null_predicted,
                    "non_numeric": non_numeric,
                    "min": min(numeric_values),
                    "max": max(numeric_values),
                    "sum": round(sum(numeric_values), 3),
                    "zero_predictions": sum(1 for v in numeric_values if v == 0.0),
                },
                "indexes": live_state["indexes"],
                "index_names": index_names,
                "leftover_temporary_collections": leftover_temporary,
                "default_resolution": default_model,
                "explain_queries": explain,
                "live_state": live_state,
            },
            "checks": post_checks,
            "all_passed": all_passed,
        }
        _write_json(Path(args.evidence), evidence)
        print(
            json.dumps(
                {
                    "all_passed": all_passed,
                    "checks": post_checks,
                    "backup": backup_report,
                    "counts": counts_by_model,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if all_passed else 1
    finally:
        client.close()


def cmd_verify(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    client = MongoClient(args.mongo_uri or settings.mongo_uri, serverSelectionTimeoutMS=10_000)
    try:
        db = client[args.mongo_db or settings.mongodb_db]
        run_id = args.run_id
        if not run_id:
            run = db.pipeline_runs.find_one(
                {"status": "SUCCEEDED", "dataset_version": args.dataset_version},
                sort=[("started_at", -1)],
            )
            run_id = str(run["run_id"])
        collection = db[FORECAST_COLLECTION]
        zones = sorted(
            int(value)
            for value in collection.distinct(
                "pickup_location_id",
                {"dataset_version": args.dataset_version, "model_version": args.model_version},
            )
        )
        targets = sorted(
            collection.distinct(
                "target_hour",
                {"dataset_version": args.dataset_version, "model_version": args.model_version},
            )
        )
        verification = verify_publication(
            db,
            dataset_version=args.dataset_version,
            run_id=run_id,
            model_version=args.model_version,
            expected_zones=zones,
            expected_targets=targets,
            horizon=HORIZON_HOURS,
        )
        payload = {
            "manifest_type": "forecast_publication_verify",
            "captured_at": utc_now_iso(),
            "database": db.name,
            "dataset_version": args.dataset_version,
            "run_id": run_id,
            "model_version": args.model_version,
            "default_resolution": _default_resolution(db, args.dataset_version, run_id),
            "counts_by_model_version": {
                str(row["_id"]): int(row["count"])
                for row in collection.aggregate(
                    [{"$group": {"_id": "$model_version", "count": {"$sum": 1}}}]
                )
            },
            "verification": verification,
            "state": collection_state(db, FORECAST_COLLECTION),
            "all_passed": verification["all_passed"],
        }
        if args.evidence:
            _write_json(Path(args.evidence), payload)
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return 0 if verification["all_passed"] else 1
    finally:
        client.close()


def cmd_rollback(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    client = MongoClient(args.mongo_uri or settings.mongo_uri, serverSelectionTimeoutMS=10_000)
    try:
        db = client[args.mongo_db or settings.mongodb_db]
        from src.forecasting.deployment import _load_backup_documents

        backup_documents = _load_backup_documents(args.backup)
        backup_digest = documents_digest(backup_documents)
        result = rollback_to_backup(
            db,
            args.backup,
            expected_digest=backup_digest,
            expected_count=len(backup_documents),
        )
        state = collection_state(db, FORECAST_COLLECTION)
        by_model: dict[str, int] = {}
        for doc in backup_documents:
            mv = str(doc.get("model_version"))
            by_model[mv] = by_model.get(mv, 0) + 1
        payload = {
            "manifest_type": "forecast_rollback_validation",
            "captured_at": utc_now_iso(),
            "database": db.name,
            "backup_path": str(Path(args.backup).resolve()),
            "backup_digest": backup_digest,
            "backup_count": len(backup_documents),
            "backup_counts_by_model": dict(sorted(by_model.items())),
            "result": result,
            "live_state": state,
            "checks": {
                "active_digest_equals_backup": state["digest"] == backup_digest,
                "active_count_equals_backup": state["count"] == len(backup_documents),
                "indexes_restored": sorted(
                    name for name in state["indexes"] if name != "_id_"
                )
                == [
                    "forecast_latest_model",
                    "forecast_query_by_run_target",
                    "forecast_unique_logical_key",
                ],
            },
            "all_passed": state["digest"] == backup_digest
            and state["count"] == len(backup_documents)
            and sorted(name for name in state["indexes"] if name != "_id_")
            == [
                "forecast_latest_model",
                "forecast_query_by_run_target",
                "forecast_unique_logical_key",
            ],
        }
        if args.evidence:
            _write_json(Path(args.evidence), payload)
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return 0 if payload["all_passed"] else 1
    finally:
        client.close()


def cmd_invalidate_cache(args: argparse.Namespace) -> int:
    client = make_redis_client(args.redis_url)
    try:
        result = invalidate_forecast_cache(
            client,
            prefix=args.prefix,
            dataset_version=args.dataset_version,
            run_id=args.run_id,
            endpoint=args.endpoint,
            dry_run=args.dry_run,
        )
        result["captured_at"] = utc_now_iso()
        result["redis_url"] = args.redis_url
        result["dataset_version"] = args.dataset_version
        result["run_id"] = args.run_id
        result["endpoint"] = args.endpoint
        if args.evidence:
            _write_json(Path(args.evidence), result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    finally:
        client.close()


def build_parser() -> argparse.ArgumentParser:
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(subparser: argparse.ArgumentParser) -> None:
        subparser.add_argument("--mongo-uri", default=settings.mongo_uri)
        subparser.add_argument("--mongo-db", default=settings.mongodb_db)

    p = sub.add_parser("candidate")
    add_common(p)
    p.add_argument("--dataset-version", default=settings.dataset_version)
    p.add_argument("--model-version", default=MODEL_VERSION_V2)
    p.add_argument("--artifact", required=True)
    p.add_argument("--evidence", required=True)
    p.set_defaults(func=cmd_candidate)

    p = sub.add_parser("publish")
    add_common(p)
    p.add_argument("--artifact", required=True)
    p.add_argument("--backup", required=True)
    p.add_argument("--overwrite-backup", action="store_true")
    p.add_argument("--evidence", required=True)
    p.set_defaults(func=cmd_publish)

    p = sub.add_parser("verify")
    add_common(p)
    p.add_argument("--dataset-version", default=settings.dataset_version)
    p.add_argument("--run-id", default="")
    p.add_argument("--model-version", default=MODEL_VERSION_V2)
    p.add_argument("--evidence", default="")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("rollback")
    add_common(p)
    p.add_argument("--backup", required=True)
    p.add_argument("--evidence", default="")
    p.set_defaults(func=cmd_rollback)

    p = sub.add_parser("invalidate-cache")
    p.add_argument("--redis-url", default=settings.redis_url)
    p.add_argument("--prefix", default=settings.redis_key_prefix)
    p.add_argument("--dataset-version", default=settings.dataset_version)
    p.add_argument("--run-id", required=True)
    p.add_argument("--endpoint", default="forecast")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--evidence", default="")
    p.set_defaults(func=cmd_invalidate_cache)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
