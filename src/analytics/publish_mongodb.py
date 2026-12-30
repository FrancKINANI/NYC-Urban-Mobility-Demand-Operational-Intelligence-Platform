"""Publication MongoDB versionnée et idempotente des agrégats validés (Mission 009, étape E).

Prérequis stricts : le manifeste de préparation et le manifeste analytique doivent être
`SUCCEEDED` et la réconciliation analytique doit être entièrement vraie. Les documents
sont construits à partir des JSONL HDFS validés, lus en flux (aucune collection complète
en RAM) et upsertés par `_id` logique stable, ce qui rend une réexécution idempotente.

Par défaut, la publication refuse d'écrire un autre `run_id` pour un `dataset_version`
déjà publié avec succès (versionnement) ; une réexécution du même `run_id` est autorisée.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from pymongo import MongoClient, ReplaceOne

from src.analytics.validate_outputs import (
    HdfsFileSource,
    ValidationError,
    _iter_validated_lines,
    _validate_demand_doc,
    _validate_od_doc,
    _validate_performance_doc,
)
from src.ingestion.contracts import DEFAULT_HDFS_ROOT
from src.ingestion.hdfs_utils import (
    HdfsClient,
    validate_dataset_version,
    validate_hdfs_path,
    validate_run_id,
)

PUBLISHER_VERSION = "mongo_publisher_v1"
DEFAULT_MONGO_URI = "mongodb://127.0.0.1:27017"
DEFAULT_MONGO_DB = "nyc_mobility"
HDFS_ROOT = DEFAULT_HDFS_ROOT


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def redact_mongo_uri(uri: str) -> str:
    """Retire d'éventuels identifiants avant de consigner l'URI dans un manifeste."""
    try:
        parts = urlsplit(uri)
    except ValueError:
        return "<redacted>"
    if "@" not in parts.netloc:
        return uri
    host = parts.netloc.rsplit("@", 1)[1]
    return urlunsplit((parts.scheme, f"<redacted>@{host}", parts.path, parts.query, parts.fragment))


def demand_id(dataset_version: str, hour_start: str, pickup_location_id: int) -> str:
    return f"{dataset_version}|{hour_start[:16]}|{pickup_location_id}"


def performance_id(dataset_version: str, hour_start: str, pickup_location_id: int) -> str:
    return demand_id(dataset_version, hour_start, pickup_location_id)


def od_id(
    dataset_version: str, period_grain: str, period_start: str,
    pickup_location_id: int, dropoff_location_id: int,
) -> str:
    return (
        f"{dataset_version}|{period_grain}|{period_start[:10]}|"
        f"{pickup_location_id}|{dropoff_location_id}"
    )


def _require_validated(manifest: dict[str, Any], label: str) -> None:
    if manifest.get("status") != "SUCCEEDED":
        raise ValidationError(f"{label} non SUCCEEDED : {manifest.get('status')!r}")
    recon = manifest.get("reconciliation") or {}
    failed = [key for key, value in recon.items() if isinstance(value, bool) and not value]
    if failed or not recon:
        raise ValidationError(f"{label} réconciliation non valide : {failed or recon}")


def _init_indexes(db: Any) -> list[dict[str, Any]]:
    specs = [
        ("demand_hourly_zone", [("dataset_version", 1), ("pickup_location_id", 1), ("hour_start", 1)], True),
        ("demand_hourly_zone", [("dataset_version", 1), ("hour_start", 1)], False),
        ("performance_hourly_zone", [("dataset_version", 1), ("pickup_location_id", 1), ("hour_start", 1)], True),
        ("performance_hourly_zone", [("dataset_version", 1), ("hour_start", 1)], False),
        (
            "od_flows",
            [("dataset_version", 1), ("period_grain", 1), ("period_start", 1),
             ("pickup_location_id", 1), ("dropoff_location_id", 1)],
            True,
        ),
        ("pipeline_runs", [("status", 1), ("started_at", -1)], False),
        ("zones", [("borough", 1)], False),
    ]
    created: list[dict[str, Any]] = []
    for collection_name, keys, unique in specs:
        name = db[collection_name].create_index(keys, unique=unique)
        created.append({"collection": collection_name, "name": name, "unique": unique,
                        "keys": [list(k) for k in keys]})
    return created


def _upsert_stream(
    collection: Any,
    source: HdfsFileSource,
    files: list[str],
    *,
    dataset_version: str,
    run_id: str,
    kind: str,
    batch_size: int,
) -> int:
    written = 0
    batch: list[ReplaceOne] = []
    for _line_no, doc in _iter_validated_lines(source, files, kind):
        if kind == "demand_hourly_zone":
            hour_start, loc = _validate_demand_doc(doc, run_id, dataset_version)
            doc_id = demand_id(dataset_version, hour_start, loc)
        elif kind == "performance_hourly_zone":
            hour_start, loc, _ = _validate_performance_doc(doc, run_id, dataset_version)
            doc_id = performance_id(dataset_version, hour_start, loc)
        elif kind == "od_flows":
            key, _count = _validate_od_doc(doc, run_id, dataset_version)
            doc_id = od_id(dataset_version, key[0], doc["period_grain"], key[1], key[2])
        else:  # pragma: no cover - appel interne uniquement
            raise ValueError(kind)
        payload = {"_id": doc_id, **doc}
        batch.append(ReplaceOne({"_id": doc_id}, payload, upsert=True))
        written += 1
        if len(batch) >= batch_size:
            collection.bulk_write(batch, ordered=False)
            batch.clear()
    if batch:
        collection.bulk_write(batch, ordered=False)
    return written


def _load_zones(db: Any, client: HdfsClient, hdfs_root: str) -> int:
    path = f"{hdfs_root}/reference/taxi_zone_lookup/taxi_zone_lookup.csv"
    text = client.read_text(path)
    reader = csv.DictReader(io.StringIO(text))
    ops: list[ReplaceOne] = []
    count = 0
    for row in reader:
        location_id = int(row["LocationID"])
        payload = {
            "_id": location_id,
            "location_id": location_id,
            "borough": row["Borough"],
            "zone": row["Zone"],
            "service_zone": row["service_zone"],
        }
        ops.append(ReplaceOne({"_id": location_id}, payload, upsert=True))
        count += 1
    if ops:
        db["zones"].bulk_write(ops, ordered=False)
    return count


def publish(
    *,
    analytics_manifest: dict[str, Any],
    prep_manifest: dict[str, Any],
    mongo_uri: str,
    mongo_db: str,
    hdfs_root: str,
    batch_size: int,
    allow_new_run_same_version: bool,
    client: HdfsClient | None = None,
) -> dict[str, Any]:
    _require_validated(prep_manifest, "Manifeste de préparation")
    _require_validated(analytics_manifest, "Manifeste analytique")
    run_id = validate_run_id(analytics_manifest["run_id"])
    dataset_version = validate_dataset_version(analytics_manifest["dataset_version"])
    hdfs_root = validate_hdfs_path(hdfs_root)
    if prep_manifest.get("dataset_version") != dataset_version:
        raise ValidationError("dataset_version incohérent entre préparation et analytique")
    if prep_manifest.get("run_id") != analytics_manifest.get("preparation", {}).get("run_id"):
        raise ValidationError("run_id de préparation incohérent avec le manifeste analytique")

    client = client or HdfsClient(
        container=os.environ.get("NYC_HDFS_CONTAINER", "nyc-mobility-lab-master"),
        webhdfs_url=os.environ.get(
            "NYC_WEBHDFS_URL", "http://127.0.0.1:19870/webhdfs/v1"
        ),
    )
    source = HdfsFileSource(client)
    outputs = analytics_manifest["outputs"]
    job_a_dir = outputs["job_a_dir"]
    job_b_dir = outputs["job_b_dir"]
    validation = analytics_manifest["validation"]
    collections = validation["collections"]
    expected = {
        "demand_hourly_zone": int(collections["job_a"]["demand_keys"]),
        "performance_hourly_zone": int(collections["job_a"]["performance_keys"]),
        "od_flows": int(collections["job_b"]["od_keys"]),
    }

    started_at = utc_now()
    t0 = time.perf_counter()
    report: dict[str, Any] = {
        "manifest_type": "mongodb_publication_manifest",
        "publisher_version": PUBLISHER_VERSION,
        "run_id": run_id,
        "dataset_version": dataset_version,
        "status": "RUNNING",
        "started_at": started_at,
        "completed_at": None,
        "duration_seconds": None,
        "mongo_uri": redact_mongo_uri(mongo_uri),
        "mongo_db": mongo_db,
        "hdfs_root": hdfs_root,
        "batch_size": batch_size,
        "counts_expected": expected,
        "counts_written": {},
        "counts_verified": {},
        "indexes": [],
        "zones": {},
        "idempotent_rerun_same_run": None,
        "errors": [],
    }

    mongo_client = MongoClient(mongo_uri, serverSelectionTimeoutMS=10000)
    try:
        mongo_client.admin.command("ping")
        db = mongo_client[mongo_db]
        existing_active = db["pipeline_runs"].find_one(
            {
                "dataset_version": dataset_version,
                "status": "SUCCEEDED",
                "run_id": {"$ne": run_id},
            }
        )
        if existing_active and not allow_new_run_same_version:
            raise ValidationError(
                "Un autre run est déjà publié SUCCEEDED pour "
                f"{dataset_version} (run_id={existing_active.get('run_id')}) ; "
                "utiliser un nouveau dataset_version ou --allow-new-run-same-version"
            )
        report["existing_active_run"] = (
            existing_active.get("run_id") if existing_active else None
        )

        report["indexes"] = _init_indexes(db)

        prep_counts = prep_manifest["counts"]
        analytics_cfg = analytics_manifest.get("config", {})
        pipeline_doc = {
            "_id": run_id,
            "run_id": run_id,
            "dataset_version": dataset_version,
            "started_at": analytics_manifest.get("started_at"),
            "completed_at": None,
            "status": "RUNNING",
            "code_version": (
                f"git:{analytics_manifest.get('code', {}).get('git_head') or 'unknown'}"
            ),
            "config_hash": prep_manifest.get("config_hash"),
            "input_files": prep_counts.get("input_files"),
            "raw_rows": prep_counts.get("raw_rows"),
            "valid_rows": prep_counts.get("valid_rows"),
            "flagged_rows": prep_counts.get("flagged_rows"),
            "rejected_rows": prep_counts.get("rejected_rows"),
            "stage_metrics": {
                "preparation": {
                    "run_id": prep_manifest.get("run_id"),
                    "duration_seconds": prep_manifest.get("duration_seconds"),
                    "peak_rss_mib": (prep_manifest.get("resources") or {}).get("peak_rss_mib"),
                },
                "analytics": analytics_manifest.get("resources", {}),
                "validation": {
                    "status": validation.get("status"),
                    "duration_seconds": validation.get("duration_seconds"),
                },
                "jobs": {
                    label: {
                        "application_id": job.get("application_id"),
                        "wall_seconds": job.get("wall_seconds"),
                    }
                    for label, job in analytics_manifest.get("jobs", {}).items()
                },
            },
            "notes": (
                "Publication Mission 009 après validation complète et réconciliation ; "
                "réexécution idempotente sur le même run_id."
            ),
        }
        db["pipeline_runs"].replace_one({"_id": run_id}, pipeline_doc, upsert=True)

        zones_count = _load_zones(db, client, hdfs_root)
        report["zones"] = {"expected": 265, "loaded": zones_count}

        job_a_dir = job_a_dir.rstrip("/")
        job_b_dir = job_b_dir.rstrip("/")
        demand_files = source.list_part_files(f"{job_a_dir}/demand_hourly_zone")
        performance_files = source.list_part_files(f"{job_a_dir}/performance_hourly_zone")
        od_files = source.list_part_files(f"{job_b_dir}/od_flows")

        report["counts_written"]["demand_hourly_zone"] = _upsert_stream(
            db["demand_hourly_zone"], source, demand_files,
            dataset_version=dataset_version, run_id=run_id,
            kind="demand_hourly_zone", batch_size=batch_size,
        )
        report["counts_written"]["performance_hourly_zone"] = _upsert_stream(
            db["performance_hourly_zone"], source, performance_files,
            dataset_version=dataset_version, run_id=run_id,
            kind="performance_hourly_zone", batch_size=batch_size,
        )
        report["counts_written"]["od_flows"] = _upsert_stream(
            db["od_flows"], source, od_files,
            dataset_version=dataset_version, run_id=run_id,
            kind="od_flows", batch_size=batch_size,
        )

        for name, expected_count in expected.items():
            verified = db[name].count_documents(
                {"dataset_version": dataset_version, "run_id": run_id}
            )
            total_version = db[name].count_documents({"dataset_version": dataset_version})
            report["counts_verified"][name] = {
                "expected": expected_count,
                "run_rows": verified,
                "version_rows": total_version,
                "unique_id_ok": total_version == expected_count,
            }
            if verified != expected_count or total_version != expected_count:
                raise ValidationError(
                    f"Comptage MongoDB incohérent pour {name} : "
                    f"expected={expected_count}, run={verified}, version={total_version}"
                )
        zones_verified = db["zones"].count_documents({})
        report["zones"]["verified"] = zones_verified
        if zones_verified != zones_count:
            raise ValidationError(f"Comptage zones incohérent : {zones_verified} != {zones_count}")

        pipeline_doc["status"] = "SUCCEEDED"
        pipeline_doc["completed_at"] = utc_now()
        pipeline_doc["notes"] = (
            "Publication validée (comptages vérifiés par collection et par version) ; "
            "upserts idempotents sur _id logique."
        )
        db["pipeline_runs"].replace_one({"_id": run_id}, pipeline_doc, upsert=True)
        report["status"] = "SUCCEEDED"
    except Exception as exc:  # noqa: BLE001
        report["status"] = "FAILED"
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        try:
            db["pipeline_runs"].update_one(
                {"_id": run_id},
                {"$set": {"status": "FAILED", "completed_at": utc_now(),
                          "error": f"{type(exc).__name__}: {exc}"}},
                upsert=False,
            )
        except Exception:  # noqa: BLE001
            pass
        raise
    finally:
        report["completed_at"] = utc_now()
        report["duration_seconds"] = round(time.perf_counter() - t0, 3)
        mongo_client.close()
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analytics-manifest", type=Path, required=True)
    parser.add_argument("--prep-manifest", type=Path, required=True)
    parser.add_argument("--mongo-uri", default=os.environ.get("MONGO_URI", DEFAULT_MONGO_URI))
    parser.add_argument("--mongo-db", default=DEFAULT_MONGO_DB)
    parser.add_argument("--hdfs-root", default=HDFS_ROOT)
    parser.add_argument("--batch-size", type=int, default=2000)
    parser.add_argument("--allow-new-run-same-version", action="store_true")
    parser.add_argument("--manifest-local-out", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    analytics_manifest: dict[str, Any] | None = None
    try:
        analytics_manifest = json.loads(args.analytics_manifest.read_text(encoding="utf-8"))
        prep_manifest = json.loads(args.prep_manifest.read_text(encoding="utf-8"))
        report = publish(
            analytics_manifest=analytics_manifest,
            prep_manifest=prep_manifest,
            mongo_uri=args.mongo_uri,
            mongo_db=args.mongo_db,
            hdfs_root=args.hdfs_root,
            batch_size=args.batch_size,
            allow_new_run_same_version=args.allow_new_run_same_version,
        )
    except Exception as exc:  # noqa: BLE001
        report = {
            "manifest_type": "mongodb_publication_manifest",
            "publisher_version": PUBLISHER_VERSION,
            "run_id": analytics_manifest.get("run_id") if isinstance(analytics_manifest, dict) else None,
            "dataset_version": (
                analytics_manifest.get("dataset_version")
                if isinstance(analytics_manifest, dict)
                else None
            ),
            "status": "FAILED",
            "errors": [f"{type(exc).__name__}: {exc}"],
        }
        if args.manifest_local_out is not None:
            args.manifest_local_out.parent.mkdir(parents=True, exist_ok=True)
            args.manifest_local_out.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        print(json.dumps(report, ensure_ascii=False))
        return 1
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.manifest_local_out is not None:
        args.manifest_local_out.parent.mkdir(parents=True, exist_ok=True)
        args.manifest_local_out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
