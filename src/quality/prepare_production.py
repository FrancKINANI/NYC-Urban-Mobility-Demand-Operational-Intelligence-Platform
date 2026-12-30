#!/usr/bin/env python3
"""Mission 009 — préparation B de production par lots (D-05/D-06/D-14).

Lit les 12 Parquet Yellow Taxi 2025 (depuis HDFS raw sur le Lab B), applique les
règles de production et écrit localement puis publie dans HDFS :
- `staging/yellow_taxi/year=2025/month=MM/*.staging.parquet` (25 colonnes) ;
- `clean/yellow_taxi/year=2025/month=MM/*.clean.parquet` (25 + 6 features + flags) ;
- `quarantine/yellow_taxi/year=2025/month=MM/*.quarantine.parquet` (25 + motifs).
Aucune ligne des 48,7 M n'est matérialisée en RAM : un lot PyArrow borné à la fois,
téléchargement HDFS fichier par fichier, hash doublon en deux passes bornées
(partition en 32 buckets temporaires sur disque), manifeste et réconciliation.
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
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pyarrow as pa

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ingestion.contracts import (
    DATASET,
    DATASET_VERSION,
    DEFAULT_HDFS_ROOT,
    EXPECTED_MONTHS,
    EXPECTED_TOTAL_ROWS,
    TIMEZONE,
    YEAR,
    inspect_parquet,
    month_filename,
    sha256_file,
)
from src.ingestion.hdfs_utils import (
    HdfsClient,
    run_cmd,
    validate_dataset_version,
    validate_hdfs_path,
    validate_run_id,
)
from src.quality import QUALITY_SCRIPT_VERSION
from src.quality.batches import BoundedParquetWriter, iter_local_parquet_batches
from src.quality.canonical import CANONICAL_SCHEMA_VERSION, harmonize_batch, staging_schema
from src.quality.hdfs_layout import ensure_layout
from src.quality.partition import (
    ReconciliationError,
    partition_batch,
    quarantine_schema,
)
from src.quality.policy import (
    CANONICAL_DATA_COLUMNS,
    DUPLICATE_HASH_VERSION,
    FLAG_CODES,
    QUALITY_POLICY_VERSION,
    REJECTION_CODES,
    QualityPolicy,
    build_blocking_masks,
    build_flag_masks,
    compute_row_hash,
    duplicate_mask_for_batch,
    production_clean_schema,
    with_features_clean_batch,
)

PREPARATION_STAGE = "B_preparation"
DEFAULT_WORKDIR = Path(tempfile.gettempdir()) / "nyc-mobility-m009"
DEFAULT_BATCH_SIZE = 65_536
HASH_BUCKETS = 32


class PreparationError(RuntimeError):
    pass


@dataclass(frozen=True)
class InputSpec:
    month: str | None
    source_file: str
    local_path: Path
    download_seconds: float = 0.0
    size_bytes: int | None = None


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def default_run_id() -> str:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"run_{stamp}_prep_{uuid.uuid4().hex[:6]}"


def peak_rss_bytes() -> int:
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024


def code_files_fingerprint() -> dict[str, str]:
    paths = [
        ROOT / "src/quality/policy.py",
        ROOT / "src/quality/prepare_production.py",
        ROOT / "src/quality/partition.py",
        ROOT / "src/quality/canonical.py",
        ROOT / "src/quality/batches.py",
        ROOT / "src/quality/hdfs_layout.py",
        ROOT / "src/ingestion/contracts.py",
        ROOT / "src/ingestion/hdfs_utils.py",
    ]
    missing = [str(p.relative_to(ROOT)) for p in paths if not p.is_file()]
    if missing:
        raise PreparationError(f"Fichiers de code manquants pour le fingerprint : {missing}")
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths
    }


def config_hash(config: dict[str, Any]) -> str:
    canonical = json.dumps(config, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def month_from_path(path: str | Path) -> str | None:
    name = Path(path).name
    if name.startswith("yellow_tripdata_2025-") and name.endswith(".parquet"):
        return name[len("yellow_tripdata_") : len("yellow_tripdata_") + 7]
    return None


# --- Détection exacte des doublons sur hash 128 bits, en mémoire bornée ----


class DuplicateIndex:
    def __init__(
        self,
        keys: set[tuple[int, int]],
        groups: int,
        candidate_rows: int,
        extra_rows: int,
        pass_seconds: float,
        reduce_seconds: float,
    ) -> None:
        self.keys = keys
        self.groups = groups
        self.candidate_rows = candidate_rows
        self.extra_rows = extra_rows
        self.pass_seconds = pass_seconds
        self.reduce_seconds = reduce_seconds

    def to_dict(self) -> dict[str, Any]:
        return {
            "hash_version": DUPLICATE_HASH_VERSION,
            "columns": list(CANONICAL_DATA_COLUMNS),
            "groups": self.groups,
            "candidate_rows_all_sources": self.candidate_rows,
            "extra_rows": self.extra_rows,
            "action": "flag_only_no_suppression",
            "pass_seconds": round(self.pass_seconds, 3),
            "reduce_seconds": round(self.reduce_seconds, 3),
        }


def _hash_bucket_schema() -> pa.Schema:
    return pa.schema([pa.field("h1", pa.uint64()), pa.field("h2", pa.uint64())])


def run_duplicate_hash_pass(
    inputs: list[InputSpec],
    *,
    batch_size: int,
    hash_dir: Path,
    policy: QualityPolicy,
) -> DuplicateIndex:
    """Passe 1 : calcule les hash par lot et les partitionne en 32 buckets disque."""
    if hash_dir.exists():
        shutil.rmtree(hash_dir)
    hash_dir.mkdir(parents=True, exist_ok=True)
    schema = _hash_bucket_schema()
    bucket_paths = [hash_dir / f"bucket_{i:02d}.ipc" for i in range(HASH_BUCKETS)]
    writers: list[Any] = []
    handles: list[Any] = []
    total_rows = 0
    t0 = time.perf_counter()
    try:
        for path in bucket_paths:
            handle = path.open("wb")
            handles.append(handle)
            writers.append(pa.ipc.new_stream(handle, schema))
        for spec in inputs:
            for _, _, raw_batch in iter_local_parquet_batches(
                spec.local_path, batch_size=batch_size
            ):
                harmonized = harmonize_batch(
                    raw_batch,
                    source_file=spec.source_file,
                    run_id="duplicate_hash_pass",
                    dataset_version=DATASET_VERSION,
                    schema_version=CANONICAL_SCHEMA_VERSION,
                )
                h1, h2 = compute_row_hash(harmonized)
                buckets = (h1 & np.uint64(HASH_BUCKETS - 1)).astype(np.int32)
                order = np.argsort(buckets, kind="stable")
                sorted_buckets = buckets[order]
                sorted_h1 = h1[order]
                sorted_h2 = h2[order]
                boundaries = np.flatnonzero(
                    np.concatenate(([True], sorted_buckets[1:] != sorted_buckets[:-1]))
                )
                ends = np.concatenate((boundaries[1:], [len(sorted_buckets)]))
                for start, end in zip(boundaries, ends):
                    bucket_id = int(sorted_buckets[start])
                    rb = pa.RecordBatch.from_arrays(
                        [
                            pa.array(sorted_h1[start:end], type=pa.uint64()),
                            pa.array(sorted_h2[start:end], type=pa.uint64()),
                        ],
                        schema=schema,
                    )
                    writers[bucket_id].write_batch(rb)
                total_rows += harmonized.num_rows
    finally:
        for writer in writers:
            writer.close()
        for handle in handles:
            handle.close()
    pass_seconds = time.perf_counter() - t0
    print(
        f"HASH_PASS rows={total_rows} buckets={HASH_BUCKETS} seconds={pass_seconds:.3f}",
        flush=True,
    )

    # Passe de réduction : un bucket à la fois, tri lexicographique et comptage exact.
    keys: set[tuple[int, int]] = set()
    groups = 0
    candidate_rows = 0
    extra_rows = 0
    t1 = time.perf_counter()
    for path in bucket_paths:
        with pa.ipc.open_stream(path) as reader:
            table = reader.read_all()
        if table.num_rows == 0:
            continue
        h1 = table.column("h1").to_numpy(zero_copy_only=False).astype(np.uint64)
        h2 = table.column("h2").to_numpy(zero_copy_only=False).astype(np.uint64)
        order = np.lexsort((h2, h1))
        s1 = h1[order]
        s2 = h2[order]
        same = np.zeros(len(s1), dtype=bool)
        same[1:] = (s1[1:] == s1[:-1]) & (s2[1:] == s2[:-1])
        dup_positions = np.flatnonzero(same)
        if len(dup_positions) == 0:
            continue
        pair_keys = set(
            (int(s1[i]), int(s2[i])) for i in dup_positions.tolist()
        )
        for k1, k2 in pair_keys:
            count = int(np.count_nonzero((s1 == np.uint64(k1)) & (s2 == np.uint64(k2))))
            if count > 1:
                keys.add((k1, k2))
                groups += 1
                candidate_rows += count
                extra_rows += count - 1
    reduce_seconds = time.perf_counter() - t1
    print(
        f"HASH_DUPLICATES groups={groups} candidate_rows={candidate_rows} "
        f"extra_rows={extra_rows} reduce_seconds={reduce_seconds:.3f}",
        flush=True,
    )
    return DuplicateIndex(
        keys=keys,
        groups=groups,
        candidate_rows=candidate_rows,
        extra_rows=extra_rows,
        pass_seconds=pass_seconds,
        reduce_seconds=reduce_seconds,
    )


# --- Passe 2 : classification, features, écriture locale par mois ----------


class MonthWriters:
    def __init__(self, root: Path, month: str, dataset: str = "yellow_taxi") -> None:
        month_num = month[5:7]
        self.month = month
        self.paths = {
            "staging": root / "staging" / dataset / f"year={YEAR}" / f"month={month_num}" /
            f"yellow_tripdata_{month}.staging.parquet",
            "clean": root / "clean" / dataset / f"year={YEAR}" / f"month={month_num}" /
            f"yellow_tripdata_{month}.clean.parquet",
            "quarantine": root / "quarantine" / dataset / f"year={YEAR}" / f"month={month_num}" /
            f"yellow_tripdata_{month}.quarantine.parquet",
        }
        self.rows = {"staging": 0, "clean": 0, "quarantine": 0}

    def __enter__(self) -> "MonthWriters":
        self._stack = ExitStack()
        self._writers = {
            "staging": self._stack.enter_context(
                BoundedParquetWriter(self.paths["staging"], staging_schema())
            ),
            "clean": self._stack.enter_context(
                BoundedParquetWriter(self.paths["clean"], production_clean_schema())
            ),
            "quarantine": self._stack.enter_context(
                BoundedParquetWriter(self.paths["quarantine"], quarantine_schema())
            ),
        }
        return self

    def write(self, kind: str, batch: pa.RecordBatch) -> None:
        self._writers[kind].write_batch(batch)
        self.rows[kind] += batch.num_rows

    def __exit__(self, exc_type, exc, tb) -> None:
        self._stack.__exit__(exc_type, exc, tb)

    def file_sizes(self) -> dict[str, int]:
        return {kind: path.stat().st_size for kind, path in self.paths.items()}


def _empty_code_counts(codes: Iterable[str]) -> dict[str, int]:
    return {code: 0 for code in codes}


def classify_inputs(
    inputs: list[InputSpec],
    *,
    output_root: Path,
    batch_size: int,
    policy: QualityPolicy,
    duplicates: DuplicateIndex,
    run_id: str,
    dataset_version: str,
    overwrite: bool = False,
) -> dict[str, Any]:
    # Garde de sécurité : ne jamais supprimer silencieusement un répertoire
    # existant (surtout via --local-output). L'écrasement exige un accord explicite.
    if output_root.exists() and any(output_root.iterdir()):
        if not overwrite:
            raise PreparationError(
                f"Répertoire de sortie existant non vide, refus d'écrasement : {output_root}"
            )
        shutil.rmtree(output_root)
    output_root.mkdir(parents=True, exist_ok=True)

    raw_rows = 0
    staged_rows = 0
    valid_rows = 0
    rejected_rows = 0
    flagged_rows = 0
    reason_counts = _empty_code_counts(REJECTION_CODES)
    flag_counts = _empty_code_counts(FLAG_CODES)
    files: list[dict[str, Any]] = []
    t0 = time.perf_counter()

    for spec in inputs:
        expected_month = spec.month or month_from_path(spec.source_file)
        file_stats = {
            "month": spec.month,
            "source_file": spec.source_file,
            "size_bytes": spec.size_bytes or spec.local_path.stat().st_size,
            "raw_rows": 0,
            "valid_rows": 0,
            "rejected_rows": 0,
            "flagged_rows": 0,
            "batches": 0,
            "outputs": {},
        }
        t_file = time.perf_counter()
        with MonthWriters(output_root, expected_month or "unknown") as writers:
            for _, start_row, raw_batch in iter_local_parquet_batches(
                spec.local_path, batch_size=batch_size
            ):
                harmonized = harmonize_batch(
                    raw_batch,
                    source_file=spec.source_file,
                    run_id=run_id,
                    dataset_version=dataset_version,
                    start_row_number=start_row,
                    schema_version=CANONICAL_SCHEMA_VERSION,
                )
                h1, h2 = compute_row_hash(harmonized)
                duplicate_mask = duplicate_mask_for_batch(h1, h2, duplicates.keys)
                blocking_masks = build_blocking_masks(harmonized, policy, expected_month)
                flag_masks = build_flag_masks(
                    harmonized, policy, duplicate_mask=duplicate_mask
                )
                result = partition_batch(
                    harmonized, blocking_masks=blocking_masks, flag_masks=flag_masks
                )
                clean_with_features = with_features_clean_batch(result.clean)

                writers.write("staging", harmonized)
                writers.write("clean", clean_with_features)
                writers.write("quarantine", result.quarantine)

                n = result.raw_rows
                raw_rows += n
                staged_rows += harmonized.num_rows
                valid_rows += result.valid_rows
                rejected_rows += result.rejected_rows
                flagged_rows += result.flagged_rows
                for code, count in result.reason_counts.items():
                    reason_counts[code] += count
                for code, count in result.flag_counts.items():
                    flag_counts[code] += count
                file_stats["raw_rows"] += n
                file_stats["valid_rows"] += result.valid_rows
                file_stats["rejected_rows"] += result.rejected_rows
                file_stats["flagged_rows"] += result.flagged_rows
                file_stats["batches"] += 1
            file_stats["outputs"] = {
                kind: {
                    "rows": writers.rows[kind],
                    "size_bytes": writers.file_sizes()[kind],
                    "path": str(writers.paths[kind].relative_to(output_root)),
                }
                for kind in ("staging", "clean", "quarantine")
            }
        file_stats["seconds"] = round(time.perf_counter() - t_file, 3)
        files.append(file_stats)
        print(
            f"CLASSIFIED file={spec.source_file} rows={file_stats['raw_rows']} "
            f"valid={file_stats['valid_rows']} rejected={file_stats['rejected_rows']} "
            f"flagged={file_stats['flagged_rows']} seconds={file_stats['seconds']:.3f}",
            flush=True,
        )

    # Contrôles de réconciliation par fichier et globaux.
    for file_stats in files:
        if file_stats["raw_rows"] != file_stats["valid_rows"] + file_stats["rejected_rows"]:
            raise ReconciliationError(
                f"Fichier {file_stats['source_file']} : raw != valid + rejected"
            )
        outputs = file_stats["outputs"]
        if outputs["staging"]["rows"] != file_stats["raw_rows"]:
            raise ReconciliationError("Staging rows != raw rows")
        if outputs["clean"]["rows"] != file_stats["valid_rows"]:
            raise ReconciliationError("Clean rows != valid rows")
        if outputs["quarantine"]["rows"] != file_stats["rejected_rows"]:
            raise ReconciliationError("Quarantine rows != rejected rows")
    if raw_rows != staged_rows:
        raise ReconciliationError(f"raw_rows={raw_rows} != staged_rows={staged_rows}")
    if raw_rows != valid_rows + rejected_rows:
        raise ReconciliationError(
            f"raw_rows={raw_rows} != valid_rows={valid_rows} + rejected_rows={rejected_rows}"
        )
    if flagged_rows > valid_rows:
        raise ReconciliationError("flagged_rows > valid_rows")

    return {
        "rows": {
            "raw_rows": raw_rows,
            "staged_rows": staged_rows,
            "valid_rows": valid_rows,
            "rejected_rows": rejected_rows,
            "flagged_rows": flagged_rows,
        },
        "reason_counts": reason_counts,
        "flag_counts": flag_counts,
        "files": files,
        "seconds": round(time.perf_counter() - t0, 3),
    }


# --- HDFS : téléchargement, publication atomique, manifeste ---------------


def load_ingestion_manifest(client: HdfsClient, hdfs_root: str) -> dict[str, Any] | None:
    runs_path = f"{hdfs_root}/runs"
    try:
        entries = client.list_status(runs_path)
    except FileNotFoundError:
        return None
    candidates: list[tuple[str, dict[str, Any]]] = []
    for entry in entries:
        if entry.get("type") != "DIRECTORY":
            continue
        path = f"{runs_path}/{entry['pathSuffix']}/ingestion_manifest.json"
        if not client.exists(path):
            continue
        try:
            manifest = json.loads(client.read_text(path))
        except Exception:  # noqa: BLE001
            continue
        if manifest.get("status") in {"SUCCEEDED", "ALREADY_INGESTED"}:
            candidates.append((manifest.get("completed_at") or "", manifest))
    if not candidates:
        return None
    return sorted(candidates, key=lambda item: item[0])[-1][1]


def download_raw_inputs(
    client: HdfsClient,
    hdfs_root: str,
    workdir: Path,
    ingestion_manifest: dict[str, Any] | None,
) -> tuple[list[InputSpec], dict[str, Any]]:
    raw_local_dir = workdir / "raw"
    raw_local_dir.mkdir(parents=True, exist_ok=True)
    expected_by_name = {}
    if ingestion_manifest:
        for entry in ingestion_manifest.get("files", []):
            expected_by_name[entry["source_name"]] = entry
    specs: list[InputSpec] = []
    total_download = 0.0
    total_bytes = 0
    for month in EXPECTED_MONTHS:
        name = month_filename(month)
        hdfs_path = (
            f"{hdfs_root}/raw/yellow_taxi/year={YEAR}/month={month[5:7]}/{name}"
        )
        if not client.exists(hdfs_path):
            raise PreparationError(f"Fichier raw HDFS absent : {hdfs_path}")
        local_path = raw_local_dir / name
        timings = client.download_to_host(hdfs_path, local_path)
        dl_seconds = float(timings.get("hdfs_get_seconds", 0.0)) + float(
            timings.get("docker_cp_seconds", 0.0)
        )
        total_download += dl_seconds
        size = local_path.stat().st_size
        total_bytes += size
        meta = inspect_parquet(local_path)
        entry = expected_by_name.get(name)
        if entry is not None:
            if size != entry.get("size_bytes", entry.get("source_size_bytes")):
                raise PreparationError(f"Taille téléchargée inattendue pour {name}: {size}")
            if meta["rows"] != entry.get("rows"):
                raise PreparationError(f"Lignes Parquet inattendues pour {name}: {meta['rows']}")
            sha = sha256_file(local_path)
            if sha != entry.get("sha256_source"):
                raise PreparationError(f"SHA-256 téléchargé != manifeste d'ingestion pour {name}")
        specs.append(
            InputSpec(
                month=month,
                source_file=hdfs_path,
                local_path=local_path,
                download_seconds=round(dl_seconds, 3),
                size_bytes=size,
            )
        )
        print(
            f"DOWNLOADED {month} bytes={size} rows={meta['rows']} seconds={dl_seconds:.3f}",
            flush=True,
        )
    return specs, {
        "download_seconds": round(total_download, 3),
        "bytes": total_bytes,
        "files": len(specs),
        "ingestion_manifest_run_id": (
            ingestion_manifest.get("run_id") if ingestion_manifest else None
        ),
        "sha256_checked_against_ingestion_manifest": bool(ingestion_manifest),
    }


def _container_temp_dir(client: HdfsClient) -> str:
    return f"/tmp/nyc-mobility-preparation/upload-{uuid.uuid4().hex}"


def publish_output_tree(
    client: HdfsClient,
    local_output_root: Path,
    hdfs_root: str,
    run_id: str,
) -> dict[str, Any]:
    runs_dir = f"{hdfs_root}/runs/{run_id}"
    tmp_prep = f"{runs_dir}/tmp_prep"
    for layer in ("staging", "clean", "quarantine"):
        final_year = f"{hdfs_root}/{layer}/yellow_taxi/year={YEAR}"
        if client.exists(final_year):
            raise PreparationError(
                f"Sortie HDFS déjà présente, refus d'écrasement : {final_year}"
            )
    if client.exists(tmp_prep):
        raise PreparationError(f"Répertoire temporaire HDFS déjà présent : {tmp_prep}")
    client.hdfs_mkdir(runs_dir)

    container_tmp = _container_temp_dir(client)
    t_cp = t_put = t_mv = 0.0
    moved: list[dict[str, str]] = []
    try:
        client.docker_exec(["mkdir", "-p", container_tmp])
        t0 = time.perf_counter()
        proc = run_cmd(
            [
                client.docker_bin,
                "cp",
                f"{local_output_root}/.",
                f"{client.container}:{container_tmp}/out",
            ],
            timeout=client.timeout,
        )
        if proc.returncode != 0:
            raise PreparationError(f"docker cp des sorties échoué : {proc.stderr.strip()}")
        t_cp = time.perf_counter() - t0

        t0 = time.perf_counter()
        client.hdfs(["-put", f"{container_tmp}/out", tmp_prep], timeout=client.timeout)
        t_put = time.perf_counter() - t0

        # Vérification des tailles HDFS de chaque fichier avant publication.
        local_files = sorted(p for p in local_output_root.rglob("*") if p.is_file())
        verified = 0
        for local_file in local_files:
            relative = local_file.relative_to(local_output_root).as_posix()
            hdfs_file = f"{tmp_prep}/{relative}"
            if not client.exists(hdfs_file):
                raise PreparationError(f"Fichier HDFS absent après upload : {hdfs_file}")
            remote_size = int(client.status(hdfs_file)["length"])
            if remote_size != local_file.stat().st_size:
                raise PreparationError(
                    f"Taille HDFS != locale pour {relative}: {remote_size} != {local_file.stat().st_size}"
                )
            verified += 1
        if verified != len(local_files):
            raise PreparationError("Tous les fichiers locaux n'ont pas été vérifiés")

        t0 = time.perf_counter()
        for layer in ("staging", "clean", "quarantine"):
            src = f"{tmp_prep}/{layer}/yellow_taxi/year={YEAR}"
            dst = f"{hdfs_root}/{layer}/yellow_taxi/year={YEAR}"
            client.hdfs_mv(src, dst)
            moved.append({"source": src, "target": dst})
        t_mv = time.perf_counter() - t0

        client.hdfs_rm_r(tmp_prep)
        if client.exists(tmp_prep):
            raise PreparationError(f"Nettoyage temporaire HDFS incomplet : {tmp_prep}")
        return {
            "status": "PUBLISHED",
            "files_verified": verified,
            "docker_cp_seconds": round(t_cp, 3),
            "hdfs_put_seconds": round(t_put, 3),
            "hdfs_mv_seconds": round(t_mv, 3),
            "moved": moved,
            "tmp_hdfs_removed": True,
        }
    finally:
        run_cmd(
            [client.docker_bin, "exec", "-u", client.user, client.container, "rm", "-rf", container_tmp],
            timeout=120,
        )


def persist_manifest(
    client: HdfsClient | None,
    manifest: dict[str, Any],
    *,
    hdfs_root: str,
    run_id: str,
    local_manifest_path: Path | None,
) -> dict[str, Any]:
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if local_manifest_path is not None:
        local_manifest_path.parent.mkdir(parents=True, exist_ok=True)
        local_manifest_path.write_text(text, encoding="utf-8")
    if client is None:
        return {"local_path": str(local_manifest_path) if local_manifest_path else None}
    hdfs_path = f"{hdfs_root}/runs/{run_id}/preparation_manifest.json"
    if client.exists(hdfs_path):
        raise PreparationError(f"Manifeste déjà présent, refus d'écrasement : {hdfs_path}")
    client.hdfs_mkdir(f"{hdfs_root}/runs/{run_id}")
    tmp_local = local_manifest_path
    temp_created = False
    if tmp_local is None:
        import tempfile

        fd, name = tempfile.mkstemp(prefix="preparation_manifest_", suffix=".json")
        os.close(fd)
        Path(name).write_text(text, encoding="utf-8")
        tmp_local = Path(name)
        temp_created = True
    try:
        timings = client.upload_from_host(tmp_local, hdfs_path)
        remote_size = int(client.status(hdfs_path)["length"])
        local_size = tmp_local.stat().st_size
        if remote_size != local_size:
            raise PreparationError("Taille du manifeste HDFS inattendue")
        return {
            "hdfs_path": hdfs_path,
            "size_bytes": local_size,
            "local_sha256": sha256_file(tmp_local),
            "upload": timings,
        }
    finally:
        if temp_created:
            tmp_local.unlink(missing_ok=True)


# --- Orchestration ----------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hdfs-root", default=DEFAULT_HDFS_ROOT)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--dataset-version", default=DATASET_VERSION)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR)
    parser.add_argument("--manifest-local-out", type=Path, default=None)
    parser.add_argument("--max-duration-min", type=float, default=360.0)
    parser.add_argument("--max-distance-mi", type=float, default=100.0)
    parser.add_argument("--max-speed-mph", type=float, default=100.0)
    parser.add_argument(
        "--expected-total-rows",
        type=int,
        default=EXPECTED_TOTAL_ROWS,
        help="Contrôle du total brut (défaut 48 722 602 pour 2025)",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=None,
        help="Mode local de test : répertoire de Parquet variante C (pas de HDFS)",
    )
    parser.add_argument(
        "--local-output",
        type=Path,
        default=None,
        help="Mode local de test : racine des sorties staging/clean/quarantine",
    )
    parser.add_argument(
        "--overwrite-local-output",
        action="store_true",
        help="Autorise explicitement l'écrasement d'un --local-output existant",
    )
    parser.add_argument("--keep-workdir", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    return parser


def run(args: argparse.Namespace) -> dict[str, Any]:
    if args.batch_size <= 0:
        raise ValueError("--batch-size doit être > 0")
    run_id = validate_run_id(args.run_id) if args.run_id else default_run_id()
    args.dataset_version = validate_dataset_version(args.dataset_version)
    args.hdfs_root = validate_hdfs_path(args.hdfs_root)
    started_at = utc_now()
    t_global = time.perf_counter()

    policy = QualityPolicy(
        max_duration_min=args.max_duration_min,
        max_distance_mi=args.max_distance_mi,
        max_speed_mph=args.max_speed_mph,
    )
    config = {
        "stage": PREPARATION_STAGE,
        "run_id": run_id,
        "dataset": DATASET,
        "dataset_version": args.dataset_version,
        "schema_version": CANONICAL_SCHEMA_VERSION,
        "quality_script_version": QUALITY_SCRIPT_VERSION,
        "policy": policy.config_dict(),
        "batch_size": args.batch_size,
        "hash_buckets": HASH_BUCKETS,
        "hdfs_root": args.hdfs_root,
        "local_test_mode": args.input_dir is not None,
        "expected_total_rows": args.expected_total_rows,
        "code_files_sha256": code_files_fingerprint(),
        "timezone": TIMEZONE,
    }
    manifest: dict[str, Any] = {
        "manifest_type": "preparation_manifest",
        "stage": PREPARATION_STAGE,
        "run_id": run_id,
        "dataset": DATASET,
        "year": YEAR,
        "dataset_version": args.dataset_version,
        "schema_version": CANONICAL_SCHEMA_VERSION,
        "quality_policy_version": QUALITY_POLICY_VERSION,
        "status": "RUNNING",
        "started_at": started_at,
        "completed_at": None,
        "duration_seconds": None,
        "config": config,
        "config_hash": config_hash(config),
        "inputs": {},
        "outputs": {},
        "counts": {},
        "reconciliation": {},
        "duplicates": {},
        "resources": {},
        "publication": {},
        "manifest_persisted": {},
        "errors": [],
    }

    workdir = args.workdir
    workdir.mkdir(parents=True, exist_ok=True)
    hash_dir = workdir / "tmp_hashes"
    output_root: Path | None = None
    overwrite_output = False
    client: HdfsClient | None = None
    local_test_mode = args.input_dir is not None
    raw_download_stats: dict[str, Any] = {}
    publish_stats: dict[str, Any] = {}

    try:
        if local_test_mode:
            input_files = sorted(
                path for path in args.input_dir.rglob("*.parquet") if path.is_file()
            )
            if not input_files:
                raise PreparationError(f"Aucun Parquet dans {args.input_dir}")
            inputs = [
                InputSpec(
                    month=month_from_path(path),
                    source_file=str(path),
                    local_path=path,
                    size_bytes=path.stat().st_size,
                )
                for path in input_files
            ]
            output_root = args.local_output or (workdir / "out_local")
            if args.local_output is not None:
                input_resolved = args.input_dir.resolve()
                output_resolved = output_root.resolve()
                if input_resolved == output_resolved or input_resolved.is_relative_to(output_resolved):
                    raise PreparationError(
                        "--local-output ne peut pas contenir ni égaler --input-dir"
                    )
                overwrite_output = bool(args.overwrite_local_output)
            else:
                overwrite_output = True
            manifest["inputs"] = {
                "mode": "local_test",
                "files": [
                    {"source_file": s.source_file, "month": s.month, "size_bytes": s.size_bytes}
                    for s in inputs
                ],
            }
        else:
            client = HdfsClient()
            ensure_layout(client=client, hdfs_root=args.hdfs_root)
            ingestion_manifest = load_ingestion_manifest(client, args.hdfs_root)
            inputs, raw_download_stats = download_raw_inputs(
                client, args.hdfs_root, workdir, ingestion_manifest
            )
            output_root = workdir / "out"
            overwrite_output = True
            manifest["inputs"] = {
                "mode": "hdfs_lab_b",
                "hdfs_raw_root": f"{args.hdfs_root}/raw/yellow_taxi/year={YEAR}",
                "files": [
                    {
                        "month": s.month,
                        "source_file": s.source_file,
                        "size_bytes": s.size_bytes,
                        "download_seconds": s.download_seconds,
                    }
                    for s in inputs
                ],
                **raw_download_stats,
            }

        manifest["resources"]["memory_before_bytes"] = {
            "peak_rss_bytes": peak_rss_bytes(),
        }
        months = [spec.month for spec in inputs]
        missing_months = [spec.source_file for spec, m in zip(inputs, months) if not m]
        if missing_months:
            raise PreparationError(
                f"Fichier(s) sans mois Yellow Taxi 2025 exploitable : {missing_months}"
            )
        seen_months: set[str] = set()
        duplicate_months: set[str] = set()
        for m in months:
            assert m is not None
            if m in seen_months:
                duplicate_months.add(m)
            seen_months.add(m)
        if duplicate_months:
            raise PreparationError(
                "Plusieurs fichiers pour un même mois (écrasement de sortie interdit) : "
                f"{sorted(duplicate_months)}"
            )
        duplicates = run_duplicate_hash_pass(
            inputs,
            batch_size=args.batch_size,
            hash_dir=hash_dir,
            policy=policy,
        )
        manifest["duplicates"] = duplicates.to_dict()

        classification = classify_inputs(
            inputs,
            output_root=output_root,
            batch_size=args.batch_size,
            policy=policy,
            duplicates=duplicates,
            run_id=run_id,
            dataset_version=args.dataset_version,
            overwrite=overwrite_output,
        )
        counts = classification["rows"]
        manifest["counts"] = {
            **counts,
            "input_files": len(inputs),
            "reason_counts": classification["reason_counts"],
            "flag_counts": classification["flag_counts"],
        }
        manifest["outputs"] = {
            "local_root": str(output_root) if local_test_mode else None,
            "layers": {
                layer: {
                    "hdfs_path": (
                        f"{args.hdfs_root}/{layer}/yellow_taxi/year={YEAR}"
                        if not local_test_mode
                        else str(output_root / layer)
                    ),
                    "files": len(classification["files"]),
                    "rows": sum(f["outputs"][layer]["rows"] for f in classification["files"]),
                    "size_bytes": sum(
                        f["outputs"][layer]["size_bytes"] for f in classification["files"]
                    ),
                }
                for layer in ("staging", "clean", "quarantine")
            },
            "files": classification["files"],
        }

        expected_total = args.expected_total_rows
        reconciliation = {
            "raw_rows_eq_valid_plus_rejected": counts["raw_rows"]
            == counts["valid_rows"] + counts["rejected_rows"],
            "raw_rows_eq_staged_rows": counts["raw_rows"] == counts["staged_rows"],
            "clean_rows_eq_valid_rows": manifest["outputs"]["layers"]["clean"]["rows"]
            == counts["valid_rows"],
            "quarantine_rows_eq_rejected_rows": manifest["outputs"]["layers"]["quarantine"]["rows"]
            == counts["rejected_rows"],
            "flagged_rows_le_valid_rows": counts["flagged_rows"] <= counts["valid_rows"],
            "expected_total_rows_match": (
                expected_total is None or counts["raw_rows"] == expected_total
            ),
            "duplicate_hash_groups": duplicates.groups,
            "duplicate_candidate_rows_all_sources": duplicates.candidate_rows,
            "duplicate_flag_count_valid_rows": classification["flag_counts"].get(
                "DUPLICATE_CANDIDATE", 0
            ),
        }
        manifest["reconciliation"] = reconciliation
        if not all(
            value
            for key, value in reconciliation.items()
            if isinstance(value, bool)
        ):
            raise ReconciliationError(f"Réconciliation échouée : {reconciliation}")

        if not local_test_mode:
            assert client is not None
            publish_stats = publish_output_tree(client, output_root, args.hdfs_root, run_id)
            manifest["publication"] = publish_stats
        else:
            manifest["publication"] = {"status": "LOCAL_TEST_ONLY", "published_to_hdfs": False}

        manifest["status"] = "SUCCEEDED"
        manifest["completed_at"] = utc_now()
        manifest["duration_seconds"] = round(time.perf_counter() - t_global, 3)
        manifest["resources"] = {
            "peak_rss_bytes": peak_rss_bytes(),
            "peak_rss_mib": round(peak_rss_bytes() / (1024 * 1024), 2),
            "duplicate_hash_pass_seconds": duplicates.pass_seconds,
            "duplicate_hash_reduce_seconds": duplicates.reduce_seconds,
            "classification_seconds": classification["seconds"],
            "download_seconds": raw_download_stats.get("download_seconds"),
            "publication": publish_stats,
            "memory_note": (
                "ru_maxrss processus Python hôte ; le hash par lots utilise des buckets "
                "disque bornés (32) ; aucun lot > batch_size lignes ; les JVM HDFS de "
                "transfert ne sont pas comptées dans ce RSS."
            ),
        }
    except Exception as exc:  # noqa: BLE001
        manifest["status"] = "FAILED"
        manifest["completed_at"] = utc_now()
        manifest["duration_seconds"] = round(time.perf_counter() - t_global, 3)
        manifest["errors"].append(f"{type(exc).__name__}: {exc}")
        if args.manifest_local_out is not None:
            args.manifest_local_out.parent.mkdir(parents=True, exist_ok=True)
            args.manifest_local_out.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        raise
    finally:
        shutil.rmtree(hash_dir, ignore_errors=True)
        if not local_test_mode and not args.keep_workdir:
            raw_dir = workdir / "raw"
            if raw_dir.exists():
                shutil.rmtree(raw_dir, ignore_errors=True)
            if output_root is not None and output_root.exists():
                shutil.rmtree(output_root, ignore_errors=True)
        elif local_test_mode and not args.keep_workdir and args.local_output is None:
            if output_root is not None and output_root.exists():
                shutil.rmtree(output_root, ignore_errors=True)

    try:
        manifest_info = persist_manifest(
            client,
            manifest,
            hdfs_root=args.hdfs_root,
            run_id=run_id,
            local_manifest_path=args.manifest_local_out,
        )
    except Exception as exc:  # noqa: BLE001
        manifest["status"] = "FAILED"
        manifest["errors"].append(f"{type(exc).__name__}: {exc}")
        if args.manifest_local_out is not None:
            args.manifest_local_out.parent.mkdir(parents=True, exist_ok=True)
            args.manifest_local_out.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        raise
    manifest["manifest_persisted"] = manifest_info
    if args.manifest_local_out is not None:
        args.manifest_local_out.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        manifest = run(args)
    except Exception as exc:  # noqa: BLE001
        print(
            json.dumps(
                {
                    "status": "FAILED",
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": traceback.format_exc(),
                },
                ensure_ascii=False,
            )
        )
        return 1
    payload = json.dumps(manifest, ensure_ascii=False, indent=2)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
