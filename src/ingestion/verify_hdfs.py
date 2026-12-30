#!/usr/bin/env python3
"""Mission 004 — vérification indépendante de l'ingestion HDFS 2025.

Relit HDFS, les sources locales et le manifeste sans se fier aux seuls champs du
manifeste : SHA-256 recalculé sur les octets d'origine, tailles, métadonnées
Parquet, comptages, schémas, lookup, absence de doublons/résidus temporaires.
N'écrit rien dans HDFS ni dans les sources.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ingestion.contracts import (
    DEFAULT_HDFS_ROOT,
    EXPECTED_FILE_COUNT,
    EXPECTED_LOOKUP_COLUMNS,
    EXPECTED_LOOKUP_ROWS,
    EXPECTED_MONTHS,
    EXPECTED_ROW_GROUPS,
    EXPECTED_TOTAL_BYTES,
    EXPECTED_TOTAL_ROWS,
    inspect_parquet,
    month_filename,
    sha256_file,
    validate_lookup_csv,
)
from src.ingestion.hdfs_utils import HdfsClient, validate_hdfs_path, validate_run_id

ACCEPTED_STATUSES = {"SUCCEEDED", "ALREADY_INGESTED"}


class VerificationFailure(RuntimeError):
    pass


class CheckLog:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.failures = 0

    def check(self, name: str, condition: bool, detail: str = "") -> bool:
        ok = bool(condition)
        self.checks.append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            self.failures += 1
        print(f"CHECK {name} {'PASS' if ok else 'FAIL'}{(' ' + detail) if detail else ''}")
        return ok

    @property
    def passed(self) -> int:
        return len(self.checks) - self.failures


def list_entries_recursive(client: HdfsClient, path: str) -> list[tuple[str, dict[str, Any]]]:
    entries: list[tuple[str, dict[str, Any]]] = []
    try:
        children = client.list_status(path)
    except FileNotFoundError:
        return entries
    for child in children:
        suffix = child["pathSuffix"]
        child_path = f"{path.rstrip('/')}/{suffix}"
        entries.append((child_path, child))
        if child.get("type") == "DIRECTORY":
            entries.extend(list_entries_recursive(client, child_path))
    return entries


def load_manifest(client: HdfsClient, root: str, run_id: str | None) -> tuple[str, dict[str, Any], str, str]:
    runs_path = f"{root}/runs"
    try:
        runs = client.list_status(runs_path)
    except FileNotFoundError as exc:
        raise VerificationFailure(f"Répertoire HDFS des runs absent : {runs_path}") from exc

    candidates: list[tuple[str, str, dict[str, Any], str]] = []
    for entry in runs:
        if entry.get("type") != "DIRECTORY":
            continue
        candidate_id = entry["pathSuffix"]
        if run_id is not None and candidate_id != run_id:
            continue
        manifest_path = f"{runs_path}/{candidate_id}/ingestion_manifest.json"
        if not client.exists(manifest_path):
            continue
        raw_text = client.read_text(manifest_path)
        try:
            manifest = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise VerificationFailure(f"Manifeste JSON invalide : {manifest_path} ({exc})") from exc
        if run_id is None and manifest.get("status") not in ACCEPTED_STATUSES:
            continue
        candidates.append(
            (manifest.get("completed_at") or manifest.get("started_at") or "", candidate_id, manifest, raw_text)
        )
    if not candidates:
        raise VerificationFailure(f"Aucun manifeste d'ingestion trouvé pour run_id={run_id!r}")
    if run_id is not None:
        completed, cid, manifest, raw_text = candidates[0]
    else:
        completed, cid, manifest, raw_text = sorted(candidates, key=lambda x: x[0])[-1]
    manifest_path = f"{runs_path}/{cid}/ingestion_manifest.json"
    return cid, manifest, raw_text, manifest_path


def recompute_config_hash(config: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(config, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def verify_file(
    client: HdfsClient,
    root: str,
    manifest_entry: dict[str, Any],
    host_tmp: Path,
    log: CheckLog,
) -> dict[str, Any]:
    month = manifest_entry["month"]
    expected_name = month_filename(month)
    expected_path = f"{root}/raw/yellow_taxi/year=2025/month={month[5:7]}/{expected_name}"
    source_path = ROOT / "data/raw/yellow_taxi" / expected_name
    result = {
        "month": month,
        "source_name": expected_name,
        "expected_hdfs_path": expected_path,
        "checks": {},
    }
    issues: list[str] = []

    # 1) Présence et taille côté HDFS via WebHDFS.
    hdfs_exists = client.exists(expected_path)
    result["checks"]["hdfs_exists"] = hdfs_exists
    if not hdfs_exists:
        issues.append("absent HDFS")
        result["status"] = "FAIL"
        result["issues"] = issues
        print(f"FILE {month} hdfs_exists=FAIL source_name={expected_name}")
        return result
    status = client.status(expected_path)
    hdfs_size_meta = int(status.get("length", -1))
    result["hdfs_size_bytes"] = hdfs_size_meta
    result["hdfs_modification_time_ms"] = status.get("modificationTime")
    result["checks"]["hdfs_is_file"] = status.get("type") == "FILE"

    # 2) Source locale : présence, taille, mtime, SHA-256 recalculé, métadonnées Parquet.
    source_exists = source_path.is_file()
    result["checks"]["source_exists"] = source_exists
    source_meta: dict[str, Any] | None = None
    source_sha = None
    source_stat = source_path.stat() if source_exists else None
    if source_exists:
        source_sha = sha256_file(source_path)
        source_meta = inspect_parquet(source_path)
        result["source_sha256"] = source_sha
        result["source_size_bytes"] = source_stat.st_size
        result["source_mtime_ns"] = source_stat.st_mtime_ns
        result["source_rows"] = source_meta["rows"]
        result["source_row_groups"] = source_meta["row_groups"]
        result["source_schema_fingerprint"] = source_meta["schema_fingerprint"]
        result["source_sha_matches_manifest"] = source_sha == manifest_entry.get("sha256_source")
        result["source_size_matches_manifest"] = source_stat.st_size == manifest_entry.get("source_size_bytes")
        result["source_mtime_matches_manifest"] = source_stat.st_mtime_ns == manifest_entry.get("source_mtime_ns")
        if not result["source_sha_matches_manifest"]:
            issues.append("SHA source != manifeste")
        if not result["source_size_matches_manifest"]:
            issues.append("taille source != manifeste")
        if not result["source_mtime_matches_manifest"]:
            issues.append("mtime source != manifeste (source modifiée ?)")

    # 3) Relecture HDFS vers l'hôte (une fois) : SHA-256 et métadonnées Parquet.
    host_file = host_tmp / f"verify-{month}-{uuid.uuid4().hex}.parquet"
    try:
        download = client.download_to_host(expected_path, host_file)
        hdfs_size_actual = host_file.stat().st_size
        hdfs_sha = sha256_file(host_file)
        hdfs_meta = inspect_parquet(host_file)
    finally:
        if host_file.exists():
            host_file.unlink()
    result["hdfs_sha256"] = hdfs_sha
    result["hdfs_size_actual_bytes"] = hdfs_size_actual
    result["hdfs_rows"] = hdfs_meta["rows"]
    result["hdfs_row_groups"] = hdfs_meta["row_groups"]
    result["hdfs_schema_fingerprint"] = hdfs_meta["schema_fingerprint"]
    result["download_timings"] = download

    result["checks"]["hdfs_size_matches_webhdfs"] = hdfs_size_actual == hdfs_size_meta
    result["checks"]["hdfs_size_matches_source"] = source_exists and hdfs_size_actual == source_stat.st_size
    result["checks"]["hdfs_size_matches_manifest"] = hdfs_size_actual == manifest_entry.get("size_bytes", manifest_entry.get("source_size_bytes"))
    result["checks"]["hdfs_sha256_matches_source"] = source_exists and hdfs_sha == source_sha
    result["checks"]["hdfs_sha256_matches_manifest"] = hdfs_sha == manifest_entry.get("sha256_hdfs")
    result["checks"]["hdfs_metadata_matches_manifest"] = (
        hdfs_meta["rows"] == manifest_entry.get("rows")
        and hdfs_meta["row_groups"] == manifest_entry.get("row_groups")
        and hdfs_meta["schema_fingerprint"] == manifest_entry.get("schema_fingerprint")
    )
    result["checks"]["hdfs_metadata_matches_source"] = source_meta is not None and (
        hdfs_meta["rows"] == source_meta["rows"]
        and hdfs_meta["row_groups"] == source_meta["row_groups"]
        and hdfs_meta["schema_columns"] == source_meta["schema_columns"]
        and hdfs_meta["schema_fingerprint"] == source_meta["schema_fingerprint"]
    )
    failed_local = [k for k in ("hdfs_is_file", "hdfs_size_matches_webhdfs", "hdfs_size_matches_source", "hdfs_size_matches_manifest", "hdfs_sha256_matches_source", "hdfs_sha256_matches_manifest", "hdfs_metadata_matches_manifest", "hdfs_metadata_matches_source") if not result["checks"].get(k)]
    issues.extend(failed_local)
    result["status"] = "OK" if not issues else "FAIL"
    result["issues"] = issues
    log.check(f"file_{month}_all_checks", not issues, f"issues={issues}" if issues else f"sha256={hdfs_sha}")
    print(
        f"FILE {month} source_name={expected_name} exists=PASS size={hdfs_size_actual} "
        f"rows={hdfs_meta['rows']} row_groups={hdfs_meta['row_groups']} "
        f"sha256_match={'PASS' if result['checks']['hdfs_sha256_matches_source'] else 'FAIL'} "
        f"parquet_metadata_match={'PASS' if result['checks']['hdfs_metadata_matches_source'] else 'FAIL'} "
        f"source_unchanged={'PASS' if source_exists and result['checks']['hdfs_sha256_matches_manifest'] and result['source_sha_matches_manifest'] and result['source_size_matches_manifest'] and result['source_mtime_matches_manifest'] else 'FAIL'} "
        f"sha256={hdfs_sha} status={result['status']}"
    )
    return result


def verify_lookup(
    client: HdfsClient,
    root: str,
    manifest_entry: dict[str, Any],
    host_tmp: Path,
    log: CheckLog,
) -> dict[str, Any]:
    source_name = manifest_entry.get("source_name", "taxi_zone_lookup.csv")
    expected_path = f"{root}/reference/taxi_zone_lookup/{source_name}"
    source_path = ROOT / "data/reference" / source_name
    result: dict[str, Any] = {"source_name": source_name, "expected_hdfs_path": expected_path, "checks": {}}
    issues: list[str] = []
    exists = client.exists(expected_path)
    result["checks"]["hdfs_exists"] = exists
    if not exists:
        issues.append("lookup absent HDFS")
        result["status"] = "FAIL"
        result["issues"] = issues
        log.check("lookup_all_checks", False, str(issues))
        return result

    status = client.status(expected_path)
    hdfs_meta_size = int(status.get("length", -1))
    source_stat = source_path.stat() if source_path.is_file() else None
    source_sha = sha256_file(source_path) if source_path.is_file() else None
    source_lookup = validate_lookup_csv(source_path) if source_path.is_file() else None

    host_file = host_tmp / f"verify-lookup-{uuid.uuid4().hex}.csv"
    try:
        download = client.download_to_host(expected_path, host_file)
        hdfs_size = host_file.stat().st_size
        hdfs_sha = sha256_file(host_file)
        lookup_meta = validate_lookup_csv(host_file)
    finally:
        if host_file.exists():
            host_file.unlink()

    result.update(
        {
            "hdfs_size_bytes": hdfs_size,
            "hdfs_sha256": hdfs_sha,
            "hdfs_rows": lookup_meta["rows"],
            "source_size_bytes": source_stat.st_size if source_stat else None,
            "source_sha256": source_sha,
            "source_mtime_ns": source_stat.st_mtime_ns if source_stat else None,
            "source_rows": source_lookup["rows"] if source_lookup else None,
            "download_timings": download,
        }
    )
    result["checks"]["hdfs_size_matches_webhdfs"] = hdfs_size == hdfs_meta_size
    result["checks"]["hdfs_size_matches_source"] = source_stat is not None and hdfs_size == source_stat.st_size
    result["checks"]["hdfs_size_matches_manifest"] = hdfs_size == manifest_entry.get("size_bytes", manifest_entry.get("source_size_bytes"))
    result["checks"]["hdfs_sha256_matches_source"] = source_sha is not None and hdfs_sha == source_sha
    result["checks"]["hdfs_sha256_matches_manifest"] = hdfs_sha == manifest_entry.get("sha256_hdfs")
    result["checks"]["hdfs_rows_265"] = lookup_meta["rows"] == EXPECTED_LOOKUP_ROWS
    result["checks"]["lookup_columns"] = lookup_meta["columns"] == EXPECTED_LOOKUP_COLUMNS
    result["checks"]["source_matches_manifest"] = (
        source_stat is not None
        and source_sha == manifest_entry.get("sha256_source")
        and source_stat.st_size == manifest_entry.get("source_size_bytes")
        and source_stat.st_mtime_ns == manifest_entry.get("source_mtime_ns")
        and source_lookup is not None
        and source_lookup["rows"] == EXPECTED_LOOKUP_ROWS
    )
    failed = [k for k, v in result["checks"].items() if not v]
    issues.extend(failed)
    result["status"] = "OK" if not issues else "FAIL"
    result["issues"] = issues
    log.check("lookup_all_checks", not issues, f"issues={issues}" if issues else f"sha256={hdfs_sha}")
    print(
        f"LOOKUP source_name={source_name} size={hdfs_size} rows={lookup_meta['rows']} "
        f"sha256_match={'PASS' if result['checks']['hdfs_sha256_matches_source'] else 'FAIL'} "
        f"source_unchanged={'PASS' if result['checks']['source_matches_manifest'] else 'FAIL'} "
        f"sha256={hdfs_sha} status={result['status']}"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hdfs-root", default=DEFAULT_HDFS_ROOT)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--container", default=None, help="Défaut : NYC_HDFS_CONTAINER ou nyc-mobility-hadoop")
    parser.add_argument("--json-out", default=None, help="Écrit le résumé JSON de vérification sur ce chemin hôte")
    args = parser.parse_args(argv)
    container = args.container or os.environ.get("NYC_HDFS_CONTAINER", "nyc-mobility-hadoop")

    client = HdfsClient(container=container)
    log = CheckLog()
    root = validate_hdfs_path(args.hdfs_root)
    if args.run_id is not None:
        args.run_id = validate_run_id(args.run_id)
    started = time.perf_counter()
    summary: dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="mission004-verify-") as tmp_str:
        host_tmp = Path(tmp_str)
        try:
            run_id, manifest, raw_manifest, manifest_path = load_manifest(client, root, args.run_id)
            print(f"VERIFY run_id={run_id} manifest={manifest_path}")
            print(f"VERIFY manifest_status={manifest.get('status')} outcome={manifest.get('outcome')}")

            # A. Manifeste : champs, cohérence interne, statut.
            required = [
                "run_id", "dataset", "year", "dataset_version", "schema_version", "status",
                "started_at", "completed_at", "files", "reference", "totals", "checks",
                "config", "config_hash", "ingestion_script", "errors",
            ]
            missing_fields = [f for f in required if f not in manifest]
            log.check("manifest_required_fields", not missing_fields, f"missing={missing_fields}" if missing_fields else "")
            log.check("manifest_status_accepted", manifest.get("status") in ACCEPTED_STATUSES, str(manifest.get("status")))
            computed_config_hash = recompute_config_hash(manifest.get("config", {}))
            log.check("manifest_config_hash", computed_config_hash == manifest.get("config_hash"))
            manifest_sha = hashlib.sha256(raw_manifest.encode("utf-8")).hexdigest()
            summary["manifest_sha256"] = manifest_sha
            summary["manifest_path"] = manifest_path

            manifest_files = manifest.get("files", [])
            manifest_names = [e.get("source_name") for e in manifest_files]
            expected_names = [month_filename(m) for m in EXPECTED_MONTHS]
            log.check("manifest_files_12", len(manifest_files) == EXPECTED_FILE_COUNT, str(len(manifest_files)))
            log.check("manifest_source_names_exact", manifest_names == expected_names)
            manifest_paths = [e.get("hdfs_path") for e in manifest_files]
            log.check("manifest_no_duplicate_paths", len(set(manifest_paths)) == len(manifest_paths))
            log.check("manifest_no_errors", not manifest.get("errors"), str(manifest.get("errors"))[:200])
            log.check("manifest_reference_present", isinstance(manifest.get("reference"), dict))

            # B. Structure HDFS : raw exactement 12 fichiers attendus, aucun résidu temporaire.
            raw_root = f"{root}/raw/yellow_taxi/year=2025"
            raw_entries = list_entries_recursive(client, raw_root)
            raw_files = sorted(p for p, e in raw_entries if e.get("type") == "FILE")
            expected_paths = sorted(
                f"{raw_root}/month={m[5:7]}/{month_filename(m)}" for m in EXPECTED_MONTHS
            )
            log.check("hdfs_raw_exactly_12_expected_files", raw_files == expected_paths, f"count={len(raw_files)}")
            extra_raw = sorted(set(raw_files) - set(expected_paths))
            missing_raw = sorted(set(expected_paths) - set(raw_files))
            if extra_raw or missing_raw:
                print(f"DETAIL extra_raw={extra_raw} missing_raw={missing_raw}")

            reference_root = f"{root}/reference/taxi_zone_lookup"
            reference_entries = list_entries_recursive(client, reference_root)
            reference_files = sorted(p for p, e in reference_entries if e.get("type") == "FILE")
            expected_lookup = f"{reference_root}/taxi_zone_lookup.csv"
            log.check("hdfs_reference_lookup_exact", reference_files == [expected_lookup], str(reference_files))

            runs_root = f"{root}/runs"
            run_entries = list_entries_recursive(client, runs_root)
            residual = [
                p for p, _ in run_entries
                if "tmp_ingestion" in p or p.endswith(".part") or Path(p).name.startswith("_COPYING_")
            ]
            log.check("hdfs_no_tmp_or_partial_residuals", not residual, str(residual) if residual else "none")
            log.check("hdfs_manifest_exists", client.exists(manifest_path), manifest_path)

            # C. Vérification indépendante des 12 fichiers et du lookup.
            verified_files: list[dict[str, Any]] = []
            manifest_by_month = {e["month"]: e for e in manifest_files}
            for month in EXPECTED_MONTHS:
                if month not in manifest_by_month:
                    log.check(f"file_{month}_manifest_entry", False)
                    continue
                verified_files.append(
                    verify_file(client, root, manifest_by_month[month], host_tmp, log)
                )

            lookup_result = verify_lookup(client, root, manifest.get("reference", {}), host_tmp, log)

            # D. Totaux et cohérence globale.
            total_rows = sum(r.get("hdfs_rows", 0) for r in verified_files)
            total_bytes = sum(r.get("hdfs_size_actual_bytes", 0) for r in verified_files)
            total_row_groups = sum(r.get("hdfs_row_groups", 0) for r in verified_files)
            fingerprints = {r.get("hdfs_schema_fingerprint") for r in verified_files if r.get("status") == "OK"}
            all_ok = all(r.get("status") == "OK" for r in verified_files) and len(verified_files) == EXPECTED_FILE_COUNT
            log.check("files_verified_12", len(verified_files) == EXPECTED_FILE_COUNT and all_ok)
            log.check("total_rows_48722602", total_rows == EXPECTED_TOTAL_ROWS, str(total_rows))
            log.check("total_bytes_829973299", total_bytes == EXPECTED_TOTAL_BYTES, str(total_bytes))
            log.check("total_row_groups_53", total_row_groups == EXPECTED_ROW_GROUPS, str(total_row_groups))
            log.check("all_schemas_identical", len(fingerprints) == 1, str(sorted(fingerprints)))
            totals = manifest.get("totals", {})
            log.check(
                "manifest_totals_match_hdfs",
                totals.get("rows") == total_rows
                and totals.get("bytes_hdfs") == total_bytes
                and totals.get("files_verified") == EXPECTED_FILE_COUNT
                and totals.get("lookup_rows") == EXPECTED_LOOKUP_ROWS,
                f"manifest_files={totals.get('files_verified')} manifest_rows={totals.get('rows')} manifest_bytes={totals.get('bytes_hdfs')}",
            )

            duration = round(time.perf_counter() - started, 6)
            passed = log.failures == 0 and all_ok and lookup_result.get("status") == "OK"
            print(
                f"TOTAL files={len(verified_files)} rows={total_rows} bytes={total_bytes} "
                f"row_groups={total_row_groups} lookup_rows={lookup_result.get('hdfs_rows')} "
                f"duration_s={duration}"
            )
            print(f"RESULT {'PASS' if passed else 'FAIL'} checks_passed={log.passed} checks_failed={log.failures}")

            summary.update(
                {
                    "verified_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                    "run_id": run_id,
                    "manifest_status": manifest.get("status"),
                    "result": "PASS" if passed else "FAIL",
                    "checks_passed": log.passed,
                    "checks_failed": log.failures,
                    "total_files": len(verified_files),
                    "total_rows": total_rows,
                    "total_bytes": total_bytes,
                    "total_row_groups": total_row_groups,
                    "lookup_rows": lookup_result.get("hdfs_rows"),
                    "files": verified_files,
                    "lookup": lookup_result,
                    "checks": log.checks,
                    "duration_seconds": duration,
                }
            )
            if args.json_out:
                out = Path(args.json_out)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return 0 if passed else 1
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
