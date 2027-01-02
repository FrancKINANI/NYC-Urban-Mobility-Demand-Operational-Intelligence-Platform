"""Déploiement staged et rollback de `forecast_hourly_zone` (Mission 015.1).

Le pipeline historique `publish_forecast` écrit par lots non transactionnels :
un échec intermédiaire peut laisser une version partiellement visible. Ce module
ajoute une voie de déploiement opérationnelle adaptée à MongoDB standalone :

1. construction d'une collection **staging** isolée contenant l'état cible
   complet (documents existants conservés + nouvelle version), index identiques
   et contrôles d'intégrité complets ;
2. bascule atomique par `renameCollection` (la collection active reste intacte
   jusqu'à l'opération de métadonnées, puis devient l'état cible complet) ;
3. sauvegarde/restauration exacte hors collection active pour le rollback.

Aucune collection active n'est modifiée avant la validation complète du staging.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bson import json_util
from pymongo.database import Database

from src.forecasting.publish import (
    FORECAST_COLLECTION,
    forecast_document_id,
    init_indexes,
    plan_publication,
    validate_forecast_documents,
    verify_publication,
)

STAGING_PREFIX = "forecast_hourly_zone_staging_"
RESTORE_PREFIX = "forecast_hourly_zone_restore_"


class ForecastDeploymentError(ValueError):
    """Erreur de déploiement/rollback (garde-fou, staging ou vérification)."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )


def documents_digest(
    documents: list[dict[str, Any]], fields: tuple[str, ...] | list[str] | None = None
) -> str:
    """Empreinte SHA-256 déterministe d'une liste de documents triés par `_id`."""
    ordered = sorted(documents, key=lambda doc: str(doc.get("_id", "")))
    digest = hashlib.sha256()
    for doc in ordered:
        selected = (
            {field: doc.get(field) for field in fields} if fields is not None else doc
        )
        digest.update(canonical_json(selected).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def _index_summary(collection: Any) -> dict[str, dict[str, Any]]:
    summary: dict[str, dict[str, Any]] = {}
    for name, info in collection.index_information().items():
        summary[name] = {
            "key": [[str(field), int(direction)] for field, direction in info.get("key", [])],
            "unique": bool(info.get("unique", False)),
        }
    return summary


def collection_state(
    db: Database, collection_name: str = FORECAST_COLLECTION
) -> dict[str, Any]:
    collection = db[collection_name]
    documents = list(collection.find({}).sort("_id", 1))
    by_model: dict[str, int] = {}
    for doc in documents:
        model_version = str(doc.get("model_version", "<missing>"))
        by_model[model_version] = by_model.get(model_version, 0) + 1
    return {
        "collection": collection_name,
        "count": len(documents),
        "count_by_model_version": dict(sorted(by_model.items())),
        "digest": documents_digest(documents),
        "indexes": _index_summary(collection),
    }


def _match_indexes(
    expected: dict[str, dict[str, Any]], actual: dict[str, dict[str, Any]]
) -> bool:
    expected_without_id = {name: info for name, info in expected.items() if name != "_id_"}
    actual_without_id = {name: info for name, info in actual.items() if name != "_id_"}
    return expected_without_id == actual_without_id


def export_collection_backup(
    db: Database,
    path: str | Path,
    *,
    collection_name: str = FORECAST_COLLECTION,
) -> dict[str, Any]:
    """Sauvegarde exacte d'une collection au format JSON Lines BSON étendu (hors dépôt)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    collection = db[collection_name]
    documents = list(collection.find({}).sort("_id", 1))
    lines = [json_util.dumps(doc, sort_keys=True, ensure_ascii=False) for doc in documents]
    content = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
    target.write_bytes(content)
    return {
        "collection": collection_name,
        "path": str(target.resolve()),
        "created_at": utc_now_iso(),
        "count": len(documents),
        "digest": documents_digest(documents),
        "sha256_file": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
        "indexes": _index_summary(collection),
    }


def _load_backup_documents(path: str | Path) -> list[dict[str, Any]]:
    source = Path(path)
    if not source.is_file():
        raise ForecastDeploymentError(f"Sauvegarde introuvable : {source}")
    documents: list[dict[str, Any]] = []
    for line_number, line in enumerate(
        source.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            doc = json_util.loads(line)
        except Exception as exc:  # sauvegarde corrompue : refus immédiat
            raise ForecastDeploymentError(
                f"Sauvegarde invalide ligne {line_number} : {type(exc).__name__}"
            ) from exc
        if not isinstance(doc, dict) or "_id" not in doc:
            raise ForecastDeploymentError(
                f"Document invalide dans la sauvegarde ligne {line_number}"
            )
        documents.append(doc)
    return documents


def _insert_batches(collection: Any, documents: list[dict[str, Any]], batch_size: int) -> int:
    inserted = 0
    for start in range(0, len(documents), batch_size):
        batch = documents[start : start + batch_size]
        if batch:
            collection.insert_many(batch, ordered=True)
            inserted += len(batch)
    return inserted


def stage_publication(
    db: Database,
    documents: list[dict[str, Any]],
    *,
    expected_zones: list[int],
    expected_targets: list[str],
    horizon: int = 24,
    replace_existing: bool = False,
    batch_size: int = 1000,
    staging_name: str | None = None,
) -> dict[str, Any]:
    """Valide et construit la collection staging complète sans toucher la collection active."""
    summary = validate_forecast_documents(
        documents,
        expected_zones=expected_zones,
        expected_targets=expected_targets,
        horizon=horizon,
    )
    first = documents[0]
    dataset_version = str(first["dataset_version"])
    run_id = str(first["run_id"])
    model_version = str(first["model_version"])
    live_exists = FORECAST_COLLECTION in db.list_collection_names()
    existing = list(db[FORECAST_COLLECTION].find({})) if live_exists else []
    same_model = [
        doc
        for doc in existing
        if doc.get("dataset_version") == dataset_version
        and doc.get("model_version") == model_version
    ]
    plan = plan_publication(same_model, documents, replace_existing=replace_existing)
    source_state = collection_state(db, FORECAST_COLLECTION)

    if plan["action"] == "noop":
        verification = verify_publication(
            db,
            dataset_version=dataset_version,
            run_id=run_id,
            model_version=model_version,
            expected_zones=expected_zones,
            expected_targets=expected_targets,
            horizon=horizon,
        )
        if not verification["all_passed"]:
            raise ForecastDeploymentError(
                f"Réexécution idempotente refusée : intégrité active non valide {verification['checks']}"
            )
        return {
            "status": "NOOP",
            "action": "noop",
            "idempotent_rerun": True,
            "dataset_version": dataset_version,
            "run_id": run_id,
            "model_version": model_version,
            "model_type": first["model_type"],
            "forecast_timestamp": first["forecast_timestamp"],
            "expected_zones": list(expected_zones),
            "expected_targets": list(expected_targets),
            "horizon": horizon,
            "staging_collection": None,
            "source_state": source_state,
            "target_state": source_state,
            "counts": {
                **summary,
                "existing_total": len(existing),
                "target_total": len(existing),
                "inserted": 0,
                "deleted": 0,
                "skipped": plan["skipped"],
            },
            "verification": verification,
            "created_at": utc_now_iso(),
        }

    new_by_id = {doc["_id"]: doc for doc in documents}
    target_by_id = {doc["_id"]: doc for doc in existing}
    for doc_id in plan["ids_to_delete"]:
        target_by_id.pop(doc_id, None)
    for doc_id in plan["ids_to_write"]:
        target_by_id[doc_id] = new_by_id[doc_id]
    target_documents = [target_by_id[doc_id] for doc_id in sorted(target_by_id)]
    target_digest = documents_digest(target_documents)

    resolved_name = staging_name or (
        f"{STAGING_PREFIX}{dataset_version}_{model_version}_{uuid.uuid4().hex[:10]}"
    )
    if not resolved_name.startswith(STAGING_PREFIX):
        raise ForecastDeploymentError(
            f"Nom de collection staging refusé (préfixe {STAGING_PREFIX!r} requis) : {resolved_name}"
        )
    if resolved_name in db.list_collection_names():
        raise ForecastDeploymentError(f"Collection staging déjà existante : {resolved_name}")

    try:
        staging = db[resolved_name]
        inserted = _insert_batches(staging, target_documents, batch_size)
        indexes = init_indexes(db, collection_name=resolved_name)
        verification = verify_publication(
            db,
            dataset_version=dataset_version,
            run_id=run_id,
            model_version=model_version,
            expected_zones=expected_zones,
            expected_targets=expected_targets,
            horizon=horizon,
            collection_name=resolved_name,
        )
        staged_state = collection_state(db, resolved_name)
        if not verification["all_passed"]:
            raise ForecastDeploymentError(
                f"Contrôles d'intégrité staging échoués : {verification['checks']}"
            )
        if staged_state["count"] != len(target_documents):
            raise ForecastDeploymentError(
                f"Comptage staging incohérent : {staged_state['count']} != {len(target_documents)}"
            )
        if staged_state["digest"] != target_digest:
            raise ForecastDeploymentError("Empreinte staging différente de l'état cible attendu")
        return {
            "status": "STAGED",
            "action": plan["action"],
            "idempotent_rerun": False,
            "dataset_version": dataset_version,
            "run_id": run_id,
            "model_version": model_version,
            "model_type": first["model_type"],
            "forecast_timestamp": first["forecast_timestamp"],
            "expected_zones": list(expected_zones),
            "expected_targets": list(expected_targets),
            "horizon": horizon,
            "staging_collection": resolved_name,
            "source_state": source_state,
            "target_state": staged_state,
            "counts": {
                **summary,
                "existing_total": len(existing),
                "target_total": len(target_documents),
                "inserted": len(plan["ids_to_write"]) if plan["action"] != "replace" else len(plan["ids_to_write"]),
                "deleted": len(plan["ids_to_delete"]),
                "skipped": plan["skipped"],
            },
            "indexes": indexes,
            "verification": verification,
            "created_at": utc_now_iso(),
        }
    except Exception:
        # Nettoyage ciblé du staging créé par cette tentative uniquement.
        try:
            db.drop_collection(resolved_name)
        except Exception:
            pass
        raise


def activate_staged_publication(
    db: Database, staged_report: dict[str, Any]
) -> dict[str, Any]:
    """Bascule atomique staging → collection active après revalidation complète."""
    if staged_report.get("status") == "NOOP":
        current = collection_state(db, FORECAST_COLLECTION)
        if (
            current["digest"] != staged_report["target_state"]["digest"]
            or current["count"] != staged_report["target_state"]["count"]
        ):
            raise ForecastDeploymentError(
                "La collection active a changé depuis la vérification idempotente"
            )
        return {
            "status": "NOOP_CONFIRMED",
            "activated": False,
            "activated_at": utc_now_iso(),
            "live_state": current,
        }
    if staged_report.get("status") != "STAGED":
        raise ForecastDeploymentError(
            f"Rapport staging inattendu : {staged_report.get('status')!r}"
        )
    staging_name = str(staged_report["staging_collection"])
    if not staging_name.startswith(STAGING_PREFIX):
        raise ForecastDeploymentError(f"Collection staging refusée : {staging_name}")
    if staging_name not in db.list_collection_names():
        raise ForecastDeploymentError(f"Collection staging absente : {staging_name}")

    current = collection_state(db, FORECAST_COLLECTION)
    if (
        current["digest"] != staged_report["source_state"]["digest"]
        or current["count"] != staged_report["source_state"]["count"]
    ):
        raise ForecastDeploymentError(
            "La collection active a changé depuis la préparation du staging ; bascule refusée"
        )
    staged = collection_state(db, staging_name)
    if (
        staged["digest"] != staged_report["target_state"]["digest"]
        or staged["count"] != staged_report["target_state"]["count"]
    ):
        raise ForecastDeploymentError("La collection staging ne correspond plus à l'état validé")
    if not _match_indexes(staged_report["target_state"]["indexes"], staged["indexes"]):
        raise ForecastDeploymentError("Index staging différents de l'état validé")
    staging_verify = verify_publication(
        db,
        dataset_version=staged_report["dataset_version"],
        run_id=staged_report["run_id"],
        model_version=staged_report["model_version"],
        expected_zones=staged_report["expected_zones"],
        expected_targets=staged_report["expected_targets"],
        horizon=staged_report["horizon"],
        collection_name=staging_name,
    )
    if not staging_verify["all_passed"]:
        raise ForecastDeploymentError(
            f"Revalidation staging échouée : {staging_verify['checks']}"
        )

    # Opération atomique de métadonnées MongoDB : aucun état partiel visible.
    db.client.admin.command(
        "renameCollection",
        f"{db.name}.{staging_name}",
        to=f"{db.name}.{FORECAST_COLLECTION}",
        dropTarget=True,
    )
    after = collection_state(db, FORECAST_COLLECTION)
    if (
        after["digest"] != staged_report["target_state"]["digest"]
        or after["count"] != staged_report["target_state"]["count"]
    ):
        raise ForecastDeploymentError(
            "État actif après bascule différent de l'état cible validé"
        )
    live_verify = verify_publication(
        db,
        dataset_version=staged_report["dataset_version"],
        run_id=staged_report["run_id"],
        model_version=staged_report["model_version"],
        expected_zones=staged_report["expected_zones"],
        expected_targets=staged_report["expected_targets"],
        horizon=staged_report["horizon"],
    )
    if not live_verify["all_passed"]:
        raise ForecastDeploymentError(
            f"Vérification active après bascule échouée : {live_verify['checks']}"
        )
    return {
        "status": "ACTIVATED",
        "activated": True,
        "activated_at": utc_now_iso(),
        "staging_collection": staging_name,
        "atomic_operation": "renameCollection dropTarget=true",
        "source_unchanged_before_switch": True,
        "before_state": current,
        "after_state": after,
        "verification": live_verify,
    }


def restore_collection_backup(
    db: Database,
    path: str | Path,
    *,
    expected_digest: str | None = None,
    expected_count: int | None = None,
    temp_name: str | None = None,
    batch_size: int = 1000,
) -> dict[str, Any]:
    """Restaure une sauvegarde dans une collection temporaire validée (sans bascule)."""
    documents = _load_backup_documents(path)
    backup_digest = documents_digest(documents)
    if expected_digest is not None and backup_digest != expected_digest:
        raise ForecastDeploymentError(
            "Empreinte de la sauvegarde différente de l'empreinte attendue"
        )
    if expected_count is not None and len(documents) != expected_count:
        raise ForecastDeploymentError(
            f"Comptage de la sauvegarde incohérent : {len(documents)} != {expected_count}"
        )
    resolved_name = temp_name or f"{RESTORE_PREFIX}{uuid.uuid4().hex[:10]}"
    if not resolved_name.startswith(RESTORE_PREFIX):
        raise ForecastDeploymentError(
            f"Nom de collection temporaire refusé (préfixe {RESTORE_PREFIX!r} requis) : {resolved_name}"
        )
    if resolved_name in db.list_collection_names():
        raise ForecastDeploymentError(f"Collection temporaire déjà existante : {resolved_name}")
    try:
        temp = db[resolved_name]
        inserted = _insert_batches(temp, documents, batch_size)
        init_indexes(db, collection_name=resolved_name)
        state = collection_state(db, resolved_name)
        if inserted != len(documents) or state["count"] != len(documents):
            raise ForecastDeploymentError("Comptage de restauration incohérent")
        if state["digest"] != backup_digest:
            raise ForecastDeploymentError("Empreinte restaurée différente de la sauvegarde")
        return {
            "status": "RESTORED_TEMP",
            "temp_collection": resolved_name,
            "count": len(documents),
            "digest": backup_digest,
            "state": state,
            "restored_at": utc_now_iso(),
        }
    except Exception:
        try:
            db.drop_collection(resolved_name)
        except Exception:
            pass
        raise


def rollback_to_backup(
    db: Database,
    path: str | Path,
    *,
    expected_digest: str | None = None,
    expected_count: int | None = None,
    batch_size: int = 1000,
) -> dict[str, Any]:
    """Restaure l'état de sauvegarde et bascule atomiquement la collection active."""
    before = collection_state(db, FORECAST_COLLECTION)
    restored = restore_collection_backup(
        db,
        path,
        expected_digest=expected_digest,
        expected_count=expected_count,
        batch_size=batch_size,
    )
    temp_name = restored["temp_collection"]
    try:
        # Revalider juste avant la bascule.
        temp_state = collection_state(db, temp_name)
        if (
            temp_state["digest"] != restored["digest"]
            or temp_state["count"] != restored["count"]
        ):
            raise ForecastDeploymentError(
                "Collection temporaire modifiée avant la bascule de rollback"
            )
        db.client.admin.command(
            "renameCollection",
            f"{db.name}.{temp_name}",
            to=f"{db.name}.{FORECAST_COLLECTION}",
            dropTarget=True,
        )
        after = collection_state(db, FORECAST_COLLECTION)
        if after["digest"] != restored["digest"] or after["count"] != restored["count"]:
            raise ForecastDeploymentError(
                "État actif après rollback différent de la sauvegarde"
            )
        return {
            "status": "ROLLED_BACK",
            "rolled_back_at": utc_now_iso(),
            "atomic_operation": "renameCollection dropTarget=true",
            "backup_path": str(Path(path).resolve()),
            "before_state": before,
            "after_state": after,
            "backup_digest": restored["digest"],
            "backup_count": restored["count"],
        }
    except Exception:
        try:
            if temp_name in db.list_collection_names():
                db.drop_collection(temp_name)
        except Exception:
            pass
        raise


def core_content_digest(documents: list[dict[str, Any]]) -> str:
    """Empreinte du contenu métier (hors horodatages de génération)."""
    from src.forecasting.publish import CORE_FIELDS

    return documents_digest(documents, fields=CORE_FIELDS)


def candidate_validation_summary(documents: list[dict[str, Any]]) -> dict[str, Any]:
    """Synthèse légère et vérifiable des documents candidats (sans dépendance DB)."""
    first = documents[0]
    values = [float(doc["predicted_pickups"]) for doc in documents]
    return {
        "count": len(documents),
        "zones": len({int(doc["pickup_location_id"]) for doc in documents}),
        "target_hours": len({doc["target_hour"] for doc in documents}),
        "horizons": sorted({int(doc["horizon_hour"]) for doc in documents}),
        "predicted_min": min(values),
        "predicted_max": max(values),
        "predicted_sum": round(sum(values), 3),
        "zero_predictions": sum(1 for value in values if value == 0.0),
        "model_version": first["model_version"],
        "model_type": first["model_type"],
        "dataset_version": first["dataset_version"],
        "run_id": first["run_id"],
        "forecast_origin": first["forecast_origin"],
        "forecast_timestamp": first["forecast_timestamp"],
        "generated_at": first["generated_at"],
        "training_start": first["training_start"],
        "training_end": first["training_end"],
        "model_params": first["model_params"],
        "canonical_sha256": documents_digest(documents),
        "core_content_sha256": core_content_digest(documents),
    }


def validate_candidate_artifact(documents: list[dict[str, Any]]) -> None:
    """Vérifie l'unicité et le format minimal d'un artefact candidat."""
    ids: set[str] = set()
    for doc in documents:
        expected_id = forecast_document_id(
            doc["dataset_version"],
            doc["model_version"],
            doc["target_hour"],
            int(doc["pickup_location_id"]),
        )
        if doc.get("_id") != expected_id:
            raise ForecastDeploymentError(f"_id candidat invalide : {doc.get('_id')!r}")
        if expected_id in ids:
            raise ForecastDeploymentError(f"_id candidat dupliqué : {expected_id}")
        ids.add(expected_id)


def write_candidate_artifact(
    documents: list[dict[str, Any]], path: str | Path
) -> dict[str, Any]:
    """Écrit un artefact candidat JSON Lines déterministe (hors collection active)."""
    validate_candidate_artifact(documents)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(documents, key=lambda doc: str(doc["_id"]))
    lines = [
        json.dumps(doc, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        for doc in ordered
    ]
    content = ("\n".join(lines) + "\n").encode("utf-8")
    target.write_bytes(content)
    return {
        "path": str(target.resolve()),
        "count": len(documents),
        "sha256_file": hashlib.sha256(content).hexdigest(),
        "canonical_sha256": documents_digest(documents),
        "core_content_sha256": core_content_digest(documents),
        "bytes": len(content),
    }


def load_candidate_artifact(path: str | Path) -> list[dict[str, Any]]:
    """Charge et valide un artefact candidat JSON Lines."""
    source = Path(path)
    if not source.is_file():
        raise ForecastDeploymentError(f"Artefact candidat introuvable : {source}")
    documents: list[dict[str, Any]] = []
    for line_number, line in enumerate(
        source.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            doc = json.loads(line)
        except Exception as exc:
            raise ForecastDeploymentError(
                f"Artefact candidat invalide ligne {line_number} : {type(exc).__name__}"
            ) from exc
        if not isinstance(doc, dict) or "_id" not in doc:
            raise ForecastDeploymentError(
                f"Document candidat invalide ligne {line_number}"
            )
        documents.append(doc)
    validate_candidate_artifact(documents)
    return documents
