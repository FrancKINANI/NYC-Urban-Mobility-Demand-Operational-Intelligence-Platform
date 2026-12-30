#!/usr/bin/env python3
"""Mission 004 — ingestion fiable des 12 Parquet Yellow Taxi 2025 + lookup dans HDFS.

Principes :
- contrôles locaux complets avant transfert (taille, SHA-256 streaming, footer Parquet,
  schéma variante C, lignes, row groups, lookup 1..265) ;
- transfert séquentiel hôte -> conteneur -> HDFS dans un répertoire temporaire du run ;
- vérification du fichier HDFS (taille, SHA-256, métadonnées Parquet) avant publication ;
- publication par renommage HDFS, refus catégorique d'écraser un fichier existant ;
- idempotence : un fichier final identique (même SHA-256) est laissé intact ;
- manifeste d'ingestion dans `runs/{run_id}/ingestion_manifest.json` ;
- données chargées par flux (hash par blocs de 1 MiB, aucun DataFrame).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import resource
import shutil
import sys
import tempfile
import time
import traceback
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ingestion import INGESTION_SCRIPT_VERSION
from src.ingestion.contracts import (
    DATASET,
    DATASET_VERSION,
    DEFAULT_HDFS_ROOT,
    EXPECTED_COLUMNS,
    EXPECTED_FILE_COUNT,
    EXPECTED_MONTHS,
    EXPECTED_ROW_GROUPS,
    EXPECTED_TOTAL_BYTES,
    EXPECTED_TOTAL_ROWS,
    SCHEMA_VERSION,
    YEAR,
    inspect_parquet,
    month_filename,
    sha256_file,
    validate_lookup_csv,
    validate_variant_c_signature,
)
from src.ingestion.hdfs_utils import HdfsClient, HdfsError, validate_hdfs_path, validate_run_id

class IngestionError(RuntimeError):
    pass


class OverwriteConflictError(IngestionError):
    pass


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def default_run_id() -> str:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"run_{stamp}_{uuid.uuid4().hex[:6]}"


def peak_rss_kib() -> dict[str, int]:
    return {
        "self_ru_maxrss_kib": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
        "children_ru_maxrss_kib": int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss),
    }


def disk_snapshot(path: Path) -> dict[str, int]:
    usage = shutil.disk_usage(path)
    return {
        "total_bytes": usage.total,
        "used_bytes": usage.used,
        "free_bytes": usage.free,
    }


def safe_hdfs_df(client: HdfsClient) -> dict[str, int] | None:
    try:
        return client.hdfs_df_bytes()
    except HdfsError:
        return None


def preflight_source(data_dir: Path, lookup_path: Path) -> dict[str, Any]:
    """Contrôles avant transfert : aucune écriture HDFS, aucune donnée chargée en RAM."""
    if not data_dir.is_dir():
        raise IngestionError(f"Répertoire source introuvable : {data_dir}")
    if not lookup_path.is_file():
        raise IngestionError(f"Taxi Zone Lookup introuvable : {lookup_path}")

    found = sorted(p.name for p in data_dir.glob("yellow_tripdata_2025-*.parquet"))
    expected_names = [month_filename(m) for m in EXPECTED_MONTHS]
    if found != expected_names:
        missing = sorted(set(expected_names) - set(found))
        extra = sorted(set(found) - set(expected_names))
        raise IngestionError(
            f"Fichiers 2025 inattendus : manquants={missing}, supplémentaires={extra}, trouvés={found}"
        )

    files: list[dict[str, Any]] = []
    for month in EXPECTED_MONTHS:
        filename = month_filename(month)
        path = data_dir / filename
        if not path.is_file() or not path.stat().st_size:
            raise IngestionError(f"Fichier source absent, illisible ou vide : {path}")
        stat = path.stat()
        t0 = time.perf_counter()
        digest = sha256_file(path)
        hash_seconds = time.perf_counter() - t0
        meta = inspect_parquet(path)
        validate_variant_c_signature(meta["schema_columns"])
        files.append(
            {
                "month": month,
                "source_name": filename,
                "source_path": str(path.resolve()),
                "source_size_bytes": meta["size_bytes"],
                "source_mtime_ns": stat.st_mtime_ns,
                "source_mtime_iso": dt.datetime.fromtimestamp(
                    stat.st_mtime, dt.timezone.utc
                ).isoformat(),
                "sha256_source": digest,
                "local_sha256_seconds": round(hash_seconds, 6),
                "rows": meta["rows"],
                "row_groups": meta["row_groups"],
                "columns_count": meta["columns_count"],
                "parquet_created_by": meta["created_by"],
                "schema_columns": meta["schema_columns"],
                "schema_fingerprint": meta["schema_fingerprint"],
            }
        )

    fingerprints = {entry["schema_fingerprint"] for entry in files}
    if len(fingerprints) != 1:
        raise IngestionError(f"Schémas Parquet hétérogènes entre les 12 fichiers : {sorted(fingerprints)}")

    total_rows = sum(entry["rows"] for entry in files)
    total_bytes = sum(entry["source_size_bytes"] for entry in files)
    total_row_groups = sum(entry["row_groups"] for entry in files)
    if len(files) != EXPECTED_FILE_COUNT:
        raise IngestionError(f"Nombre de fichiers {len(files)} != {EXPECTED_FILE_COUNT}")
    if total_rows != EXPECTED_TOTAL_ROWS:
        raise IngestionError(f"Total lignes {total_rows} != {EXPECTED_TOTAL_ROWS}")
    if total_bytes != EXPECTED_TOTAL_BYTES:
        raise IngestionError(f"Total octets {total_bytes} != {EXPECTED_TOTAL_BYTES}")
    if total_row_groups != EXPECTED_ROW_GROUPS:
        raise IngestionError(f"Total row groups {total_row_groups} != {EXPECTED_ROW_GROUPS}")

    lookup_stat = lookup_path.stat()
    t0 = time.perf_counter()
    lookup_sha = sha256_file(lookup_path)
    lookup_hash_seconds = time.perf_counter() - t0
    lookup_meta = validate_lookup_csv(lookup_path)
    lookup = {
        "dataset": "tlc_taxi_zone_lookup",
        "source_name": lookup_path.name,
        "source_path": str(lookup_path.resolve()),
        "source_size_bytes": lookup_stat.st_size,
        "source_mtime_ns": lookup_stat.st_mtime_ns,
        "sha256_source": lookup_sha,
        "local_sha256_seconds": round(lookup_hash_seconds, 6),
        **lookup_meta,
    }

    return {
        "files": files,
        "lookup": lookup,
        "totals": {
            "files": len(files),
            "rows": total_rows,
            "source_bytes": total_bytes,
            "row_groups": total_row_groups,
            "schema_fingerprint": next(iter(fingerprints)),
            "all_schemas_identical": True,
            "lookup_rows": lookup_meta["rows"],
        },
    }


def measure_hdfs_file(
    client: HdfsClient,
    hdfs_path: str,
    host_tmp_dir: Path,
    *,
    parquet: bool,
) -> dict[str, Any]:
    """Relit un fichier HDFS vers l'hôte (une fois) : taille, SHA-256 et métadonnées."""
    host_file = host_tmp_dir / f"check-{uuid.uuid4().hex}-{Path(hdfs_path).name}"
    t0 = time.perf_counter()
    try:
        download = client.download_to_host(hdfs_path, host_file)
        size = host_file.stat().st_size
        hash_start = time.perf_counter()
        digest = sha256_file(host_file)
        hash_seconds = time.perf_counter() - hash_start
        meta: dict[str, Any] | None = None
        metadata_error: str | None = None
        if parquet:
            try:
                meta = inspect_parquet(host_file)
            except Exception as exc:  # noqa: BLE001 - fichier existant illisible
                metadata_error = f"{type(exc).__name__}: {exc}"
        return {
            "hdfs_size_bytes": size,
            "sha256_hdfs": digest,
            "hdfs_metadata": meta,
            "metadata_error": metadata_error,
            "timings": {
                **download,
                "local_sha256_seconds": round(hash_seconds, 6),
                "measure_seconds": round(time.perf_counter() - t0, 6),
            },
            "_host_file": host_file,
        }
    finally:
        if host_file.exists():
            host_file.unlink()


def check_existing_file(
    client: HdfsClient,
    entry: dict[str, Any],
    final_path: str,
    host_tmp_dir: Path,
) -> dict[str, Any]:
    measured = measure_hdfs_file(client, final_path, host_tmp_dir, parquet=True)
    mismatches = []
    if measured["hdfs_size_bytes"] != entry["source_size_bytes"]:
        mismatches.append("taille")
    if measured["sha256_hdfs"] != entry["sha256_source"]:
        mismatches.append("SHA-256")
    if mismatches:
        raise OverwriteConflictError(
            f"Conflit dans raw/: {final_path} existe déjà et diffère de la source "
            f"({', '.join(mismatches)}). Aucun écrasement autorisé."
        )
    hdfs_meta = measured["hdfs_metadata"]
    if hdfs_meta is None:
        raise OverwriteConflictError(
            f"Conflit dans raw/: {final_path} existe déjà mais son footer Parquet est illisible "
            f"({measured.get('metadata_error')}). Aucun écrasement autorisé."
        )
    if hdfs_meta["rows"] != entry["rows"]:
        mismatches.append("lignes")
    if hdfs_meta["row_groups"] != entry["row_groups"]:
        mismatches.append("row_groups")
    if hdfs_meta["schema_fingerprint"] != entry["schema_fingerprint"]:
        mismatches.append("empreinte schéma")
    if mismatches:
        raise OverwriteConflictError(
            f"Conflit dans raw/: {final_path} existe déjà et diffère de la source "
            f"({', '.join(mismatches)}). Aucun écrasement autorisé."
        )
    return measured


def check_existing_lookup(
    client: HdfsClient,
    entry: dict[str, Any],
    final_path: str,
    host_tmp_dir: Path,
) -> dict[str, Any]:
    host_file = host_tmp_dir / f"lookup-check-{uuid.uuid4().hex}.csv"
    t0 = time.perf_counter()
    try:
        download = client.download_to_host(final_path, host_file)
        size = host_file.stat().st_size
        hash_start = time.perf_counter()
        digest = sha256_file(host_file)
        hash_seconds = time.perf_counter() - hash_start
        lookup_meta = validate_lookup_csv(host_file)
        if size != entry["source_size_bytes"] or digest != entry["sha256_source"]:
            raise OverwriteConflictError(
                f"Conflit dans reference/: {final_path} existe déjà et diffère de la source "
                "(taille ou SHA-256). Aucun écrasement autorisé."
            )
        if lookup_meta["rows"] != entry["rows"]:
            raise OverwriteConflictError(
                f"Conflit dans reference/: {final_path} existe avec {lookup_meta['rows']} lignes."
            )
        return {
            "hdfs_size_bytes": size,
            "sha256_hdfs": digest,
            "hdfs_metadata": lookup_meta,
            "timings": {
                **download,
                "local_sha256_seconds": round(hash_seconds, 6),
                "measure_seconds": round(time.perf_counter() - t0, 6),
            },
        }
    finally:
        if host_file.exists():
            host_file.unlink()


def build_manifest(
    *,
    run_id: str,
    data_dir: Path,
    lookup_path: Path,
    hdfs_root: str,
    container: str,
    preflight: dict[str, Any] | None,
    started_at: str,
) -> dict[str, Any]:
    script_path = Path(__file__).resolve()
    config = {
        "data_dir": str(data_dir.resolve()),
        "lookup_path": str(lookup_path.resolve()),
        "hdfs_root": hdfs_root,
        "container": container,
        "dataset": DATASET,
        "year": YEAR,
        "dataset_version": DATASET_VERSION,
        "schema_version": SCHEMA_VERSION,
        "expected_file_count": EXPECTED_FILE_COUNT,
        "expected_total_rows": EXPECTED_TOTAL_ROWS,
        "expected_total_bytes": EXPECTED_TOTAL_BYTES,
        "expected_row_groups": EXPECTED_ROW_GROUPS,
        "expected_columns": [list(c) for c in EXPECTED_COLUMNS],
        "transfer_method": "docker cp + hdfs dfs -put vers runs/{run_id}/tmp_ingestion puis hdfs dfs -mv vers raw/reference (sans -f)",
        "hash_method": "SHA-256 streaming par blocs de 1 MiB sur les octets d'origine",
        "manifest_path": f"{hdfs_root}/runs/{run_id}/ingestion_manifest.json",
    }
    config_hash = hashlib.sha256(
        json.dumps(config, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {
        "run_id": run_id,
        "dataset": DATASET,
        "year": YEAR,
        "dataset_version": DATASET_VERSION,
        "schema_version": SCHEMA_VERSION,
        "status": "IN_PROGRESS",
        "outcome": None,
        "started_at": started_at,
        "completed_at": None,
        "duration_seconds": None,
        "host": {
            "platform": sys.platform,
            "python": sys.version.split()[0],
            "cpu_count": __import__("os").cpu_count(),
        },
        "ingestion_script": {
            "path": "src/ingestion/ingest_hdfs.py",
            "version": INGESTION_SCRIPT_VERSION,
            "sha256": sha256_file(script_path),
        },
        "config": config,
        "config_hash": config_hash,
        "manifest_hdfs_path": config["manifest_path"],
        "files": [],
        "reference": None,
        "totals": {},
        "checks": {},
        "resources": {},
        "errors": [],
    }


def persist_manifest(
    client: HdfsClient,
    manifest: dict[str, Any],
    manifest_path: str,
    runs_dir: str,
    host_tmp_dir: Path,
) -> dict[str, Any]:
    local_path = host_tmp_dir / "ingestion_manifest.json"
    local_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    local_sha = sha256_file(local_path)
    local_size = local_path.stat().st_size
    client.hdfs_mkdir(runs_dir)
    if client.exists(manifest_path):
        raise OverwriteConflictError(f"Manifeste déjà présent, refus d'écrasement : {manifest_path}")
    timings = client.upload_from_host(local_path, manifest_path)
    remote_status = client.status(manifest_path)
    if int(remote_status["length"]) != local_size:
        raise IngestionError(
            f"Manifeste HDFS de taille inattendue : {remote_status['length']} != {local_size}"
        )
    return {
        "local_sha256": local_sha,
        "size_bytes": local_size,
        "upload": timings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default="data/raw/yellow_taxi")
    parser.add_argument("--lookup", default="data/reference/taxi_zone_lookup.csv")
    parser.add_argument("--hdfs-root", default=DEFAULT_HDFS_ROOT)
    parser.add_argument("--container", default=None, help="Défaut : NYC_HDFS_CONTAINER ou nyc-mobility-hadoop")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--preflight-only", action="store_true", help="Contrôles locaux sans aucune écriture HDFS")
    args = parser.parse_args(argv)
    container = args.container or os.environ.get("NYC_HDFS_CONTAINER", "nyc-mobility-hadoop")

    data_dir = Path(args.data_dir)
    lookup_path = Path(args.lookup)
    hdfs_root = validate_hdfs_path(args.hdfs_root)
    run_id = validate_run_id(args.run_id) if args.run_id else default_run_id()
    started_at = utc_now()
    t_global = time.perf_counter()
    client = HdfsClient(container=container)

    manifest = build_manifest(
        run_id=run_id,
        data_dir=data_dir,
        lookup_path=lookup_path,
        hdfs_root=hdfs_root,
        container=container,
        preflight=None,
        started_at=started_at,
    )
    published_any = False
    tmp_dir_hdfs: str | None = None
    tmp_dir_created = False
    exit_code = 0

    with tempfile.TemporaryDirectory(prefix="mission004-ingest-") as tmp_host_str:
        host_tmp = Path(tmp_host_str)
        try:
            host_disk_before = disk_snapshot(ROOT)
            hdfs_disk_before = safe_hdfs_df(client)
            manifest["resources"] = {
                "host_disk_before": host_disk_before,
                "hdfs_disk_before": hdfs_disk_before,
                "memory_before": peak_rss_kib(),
                "memory_note": (
                    "ru_maxrss en KiB côté processus Python hôte ; les JVM HDFS/YARN "
                    "s'exécutent dans le conteneur Hadoop et ne sont pas comptées ici."
                ),
            }

            print(f"RUN_ID {run_id}")
            print(f"STARTED_AT {started_at}")
            print("PREFLIGHT local des 12 fichiers 2025 et du lookup...")
            preflight = preflight_source(data_dir, lookup_path)
            manifest["files"] = preflight["files"]
            manifest["reference"] = preflight["lookup"]
            print(
                "PREFLIGHT_OK files=12 rows={rows} bytes={source_bytes} row_groups={row_groups} "
                "schema_fingerprint={schema_fingerprint} lookup_rows={lookup_rows}".format(
                    **preflight["totals"]
                )
            )
            for entry in preflight["files"]:
                print(
                    f"PREFLIGHT_FILE {entry['source_name']} size={entry['source_size_bytes']} "
                    f"rows={entry['rows']} row_groups={entry['row_groups']} "
                    f"sha256={entry['sha256_source']}"
                )
            lookup_src = preflight["lookup"]
            print(
                f"PREFLIGHT_LOOKUP {lookup_src['source_name']} size={lookup_src['source_size_bytes']} "
                f"rows={lookup_src['rows']} sha256={lookup_src['sha256_source']}"
            )

            if args.preflight_only:
                print("PREFLIGHT_ONLY mode: aucune écriture HDFS effectuée.")
                manifest["status"] = "PREFLIGHT_ONLY"
                manifest["completed_at"] = utc_now()
                manifest["duration_seconds"] = round(time.perf_counter() - t_global, 6)
                return 0

            raw_base = f"{hdfs_root}/raw/yellow_taxi/year={YEAR}"
            reference_dir = f"{hdfs_root}/reference/taxi_zone_lookup"
            runs_dir = f"{hdfs_root}/runs/{run_id}"
            manifest_path = f"{runs_dir}/ingestion_manifest.json"
            tmp_dir_hdfs = f"{runs_dir}/tmp_ingestion"

            # 1) Contrôle de tous les fichiers finaux existants avant toute écriture.
            existing_files: dict[str, dict[str, Any]] = {}
            for entry in manifest["files"]:
                month = entry["month"]
                final_path = f"{raw_base}/month={month[5:7]}/{entry['source_name']}"
                entry["hdfs_path"] = final_path
                if client.exists(final_path):
                    print(f"EXISTING_CHECK {entry['source_name']} présent dans HDFS, vérification...")
                    existing_files[month] = check_existing_file(client, entry, final_path, host_tmp)
                    print(f"EXISTING_OK {entry['source_name']} identique à la source, aucun écrasement.")
                else:
                    existing_files[month] = {}

            lookup_target = f"{reference_dir}/{lookup_src['source_name']}"
            lookup_src["hdfs_path"] = lookup_target
            existing_lookup: dict[str, Any] = {}
            if client.exists(lookup_target):
                print(f"EXISTING_CHECK {lookup_src['source_name']} présent dans HDFS, vérification...")
                existing_lookup = check_existing_lookup(client, lookup_src, lookup_target, host_tmp)
                print(f"EXISTING_OK {lookup_src['source_name']} identique à la source, aucun écrasement.")

            # 2) Dépôt temporaire puis vérification puis renommage.
            missing_files = [e for e in manifest["files"] if not existing_files[e["month"]]]
            lookup_missing = not existing_lookup
            if missing_files:
                client.hdfs_mkdir(raw_base)
                for entry in missing_files:
                    client.hdfs_mkdir(entry["hdfs_path"].rsplit("/", 1)[0])
            if lookup_missing:
                client.hdfs_mkdir(reference_dir)
            if missing_files or lookup_missing:
                client.hdfs_mkdir(tmp_dir_hdfs)
                tmp_dir_created = True

            files_transferred = 0
            files_already_present = 0
            for entry in manifest["files"]:
                month = entry["month"]
                final_path = entry["hdfs_path"]
                if existing_files[month]:
                    measured = existing_files[month]
                    hdfs_meta = measured["hdfs_metadata"]
                    entry["hdfs_size_bytes"] = measured["hdfs_size_bytes"]
                    entry["sha256_hdfs"] = measured["sha256_hdfs"]
                    entry["hdfs_rows"] = hdfs_meta["rows"]
                    entry["hdfs_row_groups"] = hdfs_meta["row_groups"]
                    entry["hdfs_schema_fingerprint"] = hdfs_meta["schema_fingerprint"]
                    entry["transfer"] = {
                        "action": "already_present",
                        "docker_cp_seconds": 0.0,
                        "hdfs_put_seconds": 0.0,
                        "transfer_seconds": 0.0,
                        "throughput_bytes_per_second": 0.0,
                    }
                    entry["verify"] = {
                        "hdfs_matches_source": True,
                        "size_matches_source": True,
                        "sha256_matches_source": True,
                        "metadata_matches_source": True,
                        **measured["timings"],
                    }
                    entry["publish"] = {"hdfs_mv_seconds": 0.0, "published": True}
                    entry["total_seconds"] = round(measured["timings"]["measure_seconds"], 6)
                    entry["verification"] = "OK"
                    files_already_present += 1
                    print(
                        f"RESULT {entry['source_name']} action=already_present status=OK "
                        f"sha256={entry['sha256_hdfs']} rows={entry['rows']}"
                    )
                    continue

                print(f"TRANSFER {entry['source_name']} ...")
                t_file = time.perf_counter()
                hdfs_tmp_path = f"{tmp_dir_hdfs}/{entry['source_name']}"
                upload = client.upload_from_host(Path(entry["source_path"]), hdfs_tmp_path)
                transfer_seconds = upload["docker_cp_seconds"] + upload["hdfs_put_seconds"]
                measured = measure_hdfs_file(client, hdfs_tmp_path, host_tmp, parquet=True)
                hdfs_meta = measured["hdfs_metadata"]
                if hdfs_meta is None:
                    raise IngestionError(
                        f"Footer Parquet HDFS illisible pour {entry['source_name']} : "
                        f"{measured.get('metadata_error')}"
                    )
                size_ok = measured["hdfs_size_bytes"] == entry["source_size_bytes"]
                sha_ok = measured["sha256_hdfs"] == entry["sha256_source"]
                meta_ok = (
                    hdfs_meta["rows"] == entry["rows"]
                    and hdfs_meta["row_groups"] == entry["row_groups"]
                    and hdfs_meta["schema_fingerprint"] == entry["schema_fingerprint"]
                )
                if not (size_ok and sha_ok and meta_ok):
                    raise IngestionError(
                        f"Vérification HDFS temporaire échouée pour {entry['source_name']} : "
                        f"size_ok={size_ok}, sha_ok={sha_ok}, meta_ok={meta_ok}"
                    )
                if client.exists(final_path):
                    raise OverwriteConflictError(f"Course détectée : {final_path} existe déjà")
                mv_seconds = client.hdfs_mv(hdfs_tmp_path, final_path)
                published_any = True
                files_transferred += 1
                entry["hdfs_size_bytes"] = measured["hdfs_size_bytes"]
                entry["sha256_hdfs"] = measured["sha256_hdfs"]
                entry["hdfs_rows"] = hdfs_meta["rows"]
                entry["hdfs_row_groups"] = hdfs_meta["row_groups"]
                entry["hdfs_schema_fingerprint"] = hdfs_meta["schema_fingerprint"]
                entry["transfer"] = {
                    "action": "transferred",
                    "docker_cp_seconds": round(upload["docker_cp_seconds"], 6),
                    "hdfs_put_seconds": round(upload["hdfs_put_seconds"], 6),
                    "transfer_seconds": round(transfer_seconds, 6),
                    "throughput_bytes_per_second": round(
                        entry["source_size_bytes"] / transfer_seconds, 2
                    )
                    if transfer_seconds > 0
                    else None,
                }
                entry["verify"] = {
                    "hdfs_matches_source": True,
                    "size_matches_source": True,
                    "sha256_matches_source": True,
                    "metadata_matches_source": True,
                    **measured["timings"],
                }
                entry["publish"] = {
                    "hdfs_mv_seconds": round(mv_seconds, 6),
                    "published": True,
                }
                entry["total_seconds"] = round(time.perf_counter() - t_file, 6)
                entry["verification"] = "OK"
                print(
                    f"VERIFY_TEMP {entry['source_name']} size_ok={size_ok} sha_ok={sha_ok} "
                    f"meta_ok={meta_ok} rows={entry['rows']} row_groups={entry['row_groups']}"
                )
                print(
                    f"RESULT {entry['source_name']} action=transferred status=OK "
                    f"sha256={entry['sha256_hdfs']} transfer_s={entry['transfer']['transfer_seconds']} "
                    f"throughput_Bps={entry['transfer']['throughput_bytes_per_second']} "
                    f"total_s={entry['total_seconds']}"
                )

            # 3) Lookup (séparé des trajets, provenance et contrôles propres).
            if existing_lookup:
                lookup_src["hdfs_size_bytes"] = existing_lookup["hdfs_size_bytes"]
                lookup_src["sha256_hdfs"] = existing_lookup["sha256_hdfs"]
                lookup_src["hdfs_rows"] = existing_lookup["hdfs_metadata"]["rows"]
                lookup_src["transfer"] = {
                    "action": "already_present",
                    "docker_cp_seconds": 0.0,
                    "hdfs_put_seconds": 0.0,
                    "transfer_seconds": 0.0,
                    "throughput_bytes_per_second": 0.0,
                }
                lookup_src["verify"] = {
                    "hdfs_matches_source": True,
                    **existing_lookup["timings"],
                }
                lookup_src["publish"] = {"hdfs_mv_seconds": 0.0, "published": True}
                lookup_src["total_seconds"] = round(existing_lookup["timings"]["measure_seconds"], 6)
                lookup_src["verification"] = "OK"
                print(
                    f"RESULT_LOOKUP {lookup_src['source_name']} action=already_present status=OK "
                    f"sha256={lookup_src['sha256_hdfs']} rows={lookup_src['rows']}"
                )
            else:
                print(f"TRANSFER_LOOKUP {lookup_src['source_name']} ...")
                t_lookup = time.perf_counter()
                hdfs_tmp_lookup = f"{tmp_dir_hdfs}/{lookup_src['source_name']}"
                upload = client.upload_from_host(Path(lookup_src["source_path"]), hdfs_tmp_lookup)
                transfer_seconds = upload["docker_cp_seconds"] + upload["hdfs_put_seconds"]
                host_check = host_tmp / "lookup-hdfs-check.csv"
                try:
                    download = client.download_to_host(hdfs_tmp_lookup, host_check)
                    size = host_check.stat().st_size
                    digest = sha256_file(host_check)
                    lookup_meta = validate_lookup_csv(host_check)
                finally:
                    if host_check.exists():
                        host_check.unlink()
                size_ok = size == lookup_src["source_size_bytes"]
                sha_ok = digest == lookup_src["sha256_source"]
                meta_ok = lookup_meta["rows"] == lookup_src["rows"]
                if not (size_ok and sha_ok and meta_ok):
                    raise IngestionError(
                        f"Vérification HDFS temporaire du lookup échouée : "
                        f"size_ok={size_ok}, sha_ok={sha_ok}, meta_ok={meta_ok}"
                    )
                if client.exists(lookup_target):
                    raise OverwriteConflictError(f"Course détectée : {lookup_target} existe déjà")
                mv_seconds = client.hdfs_mv(hdfs_tmp_lookup, lookup_target)
                published_any = True
                lookup_src["hdfs_size_bytes"] = size
                lookup_src["sha256_hdfs"] = digest
                lookup_src["hdfs_rows"] = lookup_meta["rows"]
                lookup_src["transfer"] = {
                    "action": "transferred",
                    "docker_cp_seconds": round(upload["docker_cp_seconds"], 6),
                    "hdfs_put_seconds": round(upload["hdfs_put_seconds"], 6),
                    "transfer_seconds": round(transfer_seconds, 6),
                    "throughput_bytes_per_second": round(
                        lookup_src["source_size_bytes"] / transfer_seconds, 2
                    )
                    if transfer_seconds > 0
                    else None,
                }
                lookup_src["verify"] = {
                    "hdfs_matches_source": True,
                    **download,
                    "measure_seconds": round(time.perf_counter() - t_lookup, 6),
                }
                lookup_src["publish"] = {
                    "hdfs_mv_seconds": round(mv_seconds, 6),
                    "published": True,
                }
                lookup_src["total_seconds"] = round(time.perf_counter() - t_lookup, 6)
                lookup_src["verification"] = "OK"
                print(
                    f"RESULT_LOOKUP {lookup_src['source_name']} action=transferred status=OK "
                    f"sha256={lookup_src['sha256_hdfs']} rows={lookup_src['rows']}"
                )

            # 4) Nettoyage du répertoire temporaire HDFS du run (uniquement celui créé ici).
            if tmp_dir_created and client.exists(tmp_dir_hdfs):
                remaining = client.list_status(tmp_dir_hdfs)
                if remaining:
                    raise IngestionError(
                        f"Répertoire temporaire non vide après publication : {tmp_dir_hdfs} "
                        f"({len(remaining)} entrées)"
                    )
                client.hdfs_rm_r(tmp_dir_hdfs)
                if client.exists(tmp_dir_hdfs):
                    raise IngestionError(f"Répertoire temporaire résiduel : {tmp_dir_hdfs}")
                tmp_dir_created = False

            # 5) Contrôles finaux et manifeste.
            source_immutability = []
            for entry in manifest["files"]:
                current = Path(entry["source_path"]).stat()
                unchanged = (
                    current.st_size == entry["source_size_bytes"]
                    and current.st_mtime_ns == entry["source_mtime_ns"]
                )
                entry["source_unchanged_after_transfer"] = unchanged
                source_immutability.append(unchanged)
            lookup_current = Path(lookup_src["source_path"]).stat()
            lookup_unchanged = (
                lookup_current.st_size == lookup_src["source_size_bytes"]
                and lookup_current.st_mtime_ns == lookup_src["source_mtime_ns"]
            )
            lookup_src["source_unchanged_after_transfer"] = lookup_unchanged

            total_bytes_hdfs = sum(e["hdfs_size_bytes"] for e in manifest["files"])
            total_rows_hdfs = sum(e["hdfs_rows"] for e in manifest["files"])
            all_verified = all(e["verification"] == "OK" for e in manifest["files"]) and lookup_src[
                "verification"
            ] == "OK"
            all_sha_match = all(
                e["sha256_hdfs"] == e["sha256_source"] for e in manifest["files"]
            )
            checks = {
                "files_count_12": len(manifest["files"]) == EXPECTED_FILE_COUNT,
                "total_rows_48722602": total_rows_hdfs == EXPECTED_TOTAL_ROWS,
                "total_bytes_829973299": total_bytes_hdfs == EXPECTED_TOTAL_BYTES,
                "all_schemas_identical": len({e["schema_fingerprint"] for e in manifest["files"]}) == 1,
                "all_sha256_match": all_sha_match,
                "all_hdfs_metadata_match": all(
                    e["hdfs_rows"] == e["rows"]
                    and e["hdfs_row_groups"] == e["row_groups"]
                    and e["hdfs_schema_fingerprint"] == e["schema_fingerprint"]
                    for e in manifest["files"]
                ),
                "lookup_265_rows": lookup_src["hdfs_rows"] == 265,
                "lookup_sha256_match": lookup_src["sha256_hdfs"] == lookup_src["sha256_source"],
                "all_published": all(e["publish"]["published"] for e in manifest["files"])
                and lookup_src["publish"]["published"],
                "all_sources_unchanged": all(source_immutability) and lookup_unchanged,
                "tmp_hdfs_clean": not client.exists(tmp_dir_hdfs),
                "all_verified": all_verified,
            }
            if not all(checks.values()):
                failed = [k for k, v in checks.items() if not v]
                raise IngestionError(f"Contrôles finaux échoués : {failed}")

            if files_transferred == 0 and not lookup_src["transfer"]["action"] == "transferred":
                status = "ALREADY_INGESTED"
                outcome = "ALREADY_INGESTED"
            elif files_transferred == 0 and lookup_src["transfer"]["action"] == "transferred":
                status = "SUCCEEDED"
                outcome = "RESUMED"
            elif files_already_present > 0 or existing_lookup:
                status = "SUCCEEDED"
                outcome = "RESUMED"
            else:
                status = "SUCCEEDED"
                outcome = "LOADED"

            completed_at = utc_now()
            manifest.update(
                {
                    "status": status,
                    "outcome": outcome,
                    "completed_at": completed_at,
                    "duration_seconds": round(time.perf_counter() - t_global, 6),
                    "files": manifest["files"],
                    "reference": lookup_src,
                    "totals": {
                        "files_expected": EXPECTED_FILE_COUNT,
                        "files_verified": len(manifest["files"]),
                        "files_transferred": files_transferred,
                        "files_already_present": files_already_present,
                        "rows": total_rows_hdfs,
                        "bytes_source": sum(e["source_size_bytes"] for e in manifest["files"]),
                        "bytes_hdfs": total_bytes_hdfs,
                        "row_groups": sum(e["hdfs_row_groups"] for e in manifest["files"]),
                        "schema_fingerprint": manifest["files"][0]["schema_fingerprint"],
                        "lookup_rows": lookup_src["hdfs_rows"],
                    },
                    "checks": checks,
                }
            )
            manifest["resources"].update(
                {
                    "host_disk_after": disk_snapshot(ROOT),
                    "hdfs_disk_after": safe_hdfs_df(client),
                    "memory_after": peak_rss_kib(),
                    "peak_memory_self_mib": round(
                        peak_rss_kib()["self_ru_maxrss_kib"] / 1024.0, 3
                    ),
                    "peak_memory_children_mib": round(
                        peak_rss_kib()["children_ru_maxrss_kib"] / 1024.0, 3
                    ),
                }
            )

            manifest_info = persist_manifest(client, manifest, manifest_path, runs_dir, host_tmp)
            print(
                f"MANIFEST_HDFS {manifest_path} size={manifest_info['size_bytes']} "
                f"sha256={manifest_info['local_sha256']} upload_put_s={manifest_info['upload']['hdfs_put_seconds']}"
            )
            print(
                f"SUMMARY status={status} outcome={outcome} files_transferred={files_transferred} "
                f"files_already_present={files_already_present} rows={total_rows_hdfs} "
                f"bytes={total_bytes_hdfs} duration_s={manifest['duration_seconds']} "
                f"peak_rss_self_mib={manifest['resources']['peak_memory_self_mib']} "
                f"peak_rss_children_mib={manifest['resources']['peak_memory_children_mib']}"
            )
            for month in EXPECTED_MONTHS:
                entry = next(e for e in manifest["files"] if e["month"] == month)
                print(
                    f"FINAL_FILE {entry['month']} path={entry['hdfs_path']} "
                    f"size={entry['hdfs_size_bytes']} rows={entry['hdfs_rows']} "
                    f"sha256={entry['sha256_hdfs']} status={entry['verification']}"
                )

        except Exception as exc:  # noqa: BLE001 - manifeste d'échec explicite
            exit_code = 1
            traceback.print_exc()
            manifest["status"] = "PARTIAL" if published_any else "FAILED"
            manifest["outcome"] = manifest["status"]
            manifest["completed_at"] = utc_now()
            manifest["duration_seconds"] = round(time.perf_counter() - t_global, 6)
            manifest["errors"].append({"type": type(exc).__name__, "message": str(exc)})
            manifest["resources"].update(
                {
                    "host_disk_after": disk_snapshot(ROOT),
                    "hdfs_disk_after": safe_hdfs_df(client),
                    "memory_after": peak_rss_kib(),
                }
            )
            print(f"ERROR {type(exc).__name__}: {exc}", file=sys.stderr)
            # Nettoyage best-effort de notre propre répertoire temporaire HDFS.
            if tmp_dir_created and tmp_dir_hdfs:
                try:
                    if client.exists(tmp_dir_hdfs):
                        client.hdfs_rm_r(tmp_dir_hdfs)
                except Exception as cleanup_exc:  # noqa: BLE001
                    print(f"WARN cleanup temporaire HDFS: {cleanup_exc}", file=sys.stderr)
            if not args.preflight_only:
                try:
                    runs_dir = f"{hdfs_root}/runs/{run_id}"
                    manifest_path = f"{runs_dir}/ingestion_manifest.json"
                    info = persist_manifest(client, manifest, manifest_path, runs_dir, host_tmp)
                    print(
                        f"FAILED_MANIFEST_HDFS {manifest_path} status={manifest['status']} "
                        f"sha256={info['local_sha256']}",
                        file=sys.stderr,
                    )
                except Exception as persist_exc:  # noqa: BLE001
                    print(f"WARN impossible d'écrire le manifeste d'échec : {persist_exc}", file=sys.stderr)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
