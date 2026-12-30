#!/usr/bin/env python3
"""Mission 005 — CLI d'échantillon borné du socle B (lecture/harmonisation par lots).

Ce CLI :
- lit un ou plusieurs Parquet variante C par lots bornés (`--batch-size`) ;
- harmonise vers le schéma canonique `canonical_v1` sans appliquer de règle de validité ;
- profile les lots harmonisés (nulls, bornes, zones 264/265) ;
- écrit éventuellement les lots harmonisés en Parquet local (pas HDFS) pour mesure ;
- vérifie `raw_rows == staged_rows` et rapporte temps, RSS et tailles.

Il n'écrit jamais dans `staging/`, `clean/` ou `quarantine/` HDFS et n'applique aucune règle
qualité de production (les règles D-05/D-06/D-14 sont dans `policy.py` et exécutées par
`prepare_production.py`) : ce n'est pas un traitement B de production. En mode HDFS,
`--max-rows` est obligatoire pour plafonner la lecture.
"""
from __future__ import annotations

import argparse
import json
import resource
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ingestion.contracts import DATASET_VERSION
from src.ingestion.hdfs_utils import (
    HdfsClient,
    validate_dataset_version,
    validate_run_id,
)
from src.quality import QUALITY_SCRIPT_VERSION
from src.quality.batches import (
    BoundedParquetWriter,
    downloaded_hdfs_parquet,
    iter_local_parquet_batches,
)
from src.quality.canonical import CANONICAL_SCHEMA_VERSION, harmonize_batch, staging_schema
from src.quality.profile import BatchProfiler

DEFAULT_BATCH_SIZE = 65_536
DEFAULT_RUN_ID = "run_mission005_sample"
DEFAULT_WORKDIR = Path(tempfile.gettempdir()) / "nyc-mobility-mission005-quality"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Échantillon borné du socle B : lecture Parquet par lots, harmonisation "
            "canonique et profilage, sans règles qualité de production."
        )
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input-file", type=Path, help="Fichier Parquet local variante C")
    source.add_argument("--input-dir", type=Path, help="Répertoire de Parquet locaux variante C")
    source.add_argument("--hdfs-path", help="Chemin HDFS d'un Parquet (nécessite --max-rows)")
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="Plafond global de lignes lues (obligatoire avec --hdfs-path)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Répertoire local de sortie pour les lots harmonisés (Parquet)",
    )
    parser.add_argument("--run-id", default=DEFAULT_RUN_ID)
    parser.add_argument("--dataset-version", default=DATASET_VERSION)
    parser.add_argument("--schema-version", default=CANONICAL_SCHEMA_VERSION)
    parser.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR, help="Téléchargement HDFS temporaire")
    parser.add_argument("--json-out", type=Path, default=None)
    return parser


def _peak_rss_bytes() -> int:
    # Linux : ru_maxrss en KiB.
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024


def _process_local_file(
    *,
    source_file: str,
    local_path: Path,
    args: argparse.Namespace,
    profiler: BatchProfiler,
    totals: dict[str, Any],
    output_index: int,
) -> None:
    writer: BoundedParquetWriter | None = None
    out_path: Path | None = None
    file_rows = 0
    try:
        if args.output_dir is not None:
            out_path = args.output_dir / f"{output_index:02d}_{local_path.stem}.staging.parquet"
            writer = BoundedParquetWriter(out_path, staging_schema())
        for _, start_row, batch in iter_local_parquet_batches(local_path, batch_size=args.batch_size):
            remaining = None if args.max_rows is None else args.max_rows - totals["raw_rows_read"]
            if remaining is not None and remaining <= 0:
                break
            if remaining is not None and batch.num_rows > remaining:
                batch = batch.slice(0, remaining)
            harmonized = harmonize_batch(
                batch,
                source_file=source_file,
                run_id=args.run_id,
                dataset_version=args.dataset_version,
                start_row_number=start_row,
                schema_version=args.schema_version,
            )
            profiler.update(harmonized)
            if writer is not None:
                writer.write_batch(harmonized)
            totals["raw_rows_read"] += batch.num_rows
            totals["staged_rows_written"] += harmonized.num_rows
            totals["batches"] += 1
            file_rows += batch.num_rows
            if args.max_rows is not None and totals["raw_rows_read"] >= args.max_rows:
                break
    finally:
        if writer is not None:
            writer.close()
            if out_path is not None:
                totals["output_files"].append(
                    {"path": str(out_path), "bytes": out_path.stat().st_size}
                )
        totals["files"].append({"source_file": source_file, "rows_read": file_rows})


def run(args: argparse.Namespace) -> dict[str, Any]:
    if args.batch_size <= 0:
        raise ValueError("--batch-size doit être > 0")
    if args.max_rows is not None and args.max_rows <= 0:
        raise ValueError("--max-rows doit être > 0")
    args.run_id = validate_run_id(args.run_id)
    args.dataset_version = validate_dataset_version(args.dataset_version)
    if args.hdfs_path and args.max_rows is None:
        raise ValueError(
            "--hdfs-path nécessite --max-rows : prepare_batches est un outil d'échantillon borné "
            "(traitement B de production : prepare_production.py)"
        )

    started = time.perf_counter()
    profiler = BatchProfiler(staging_schema())
    totals: dict[str, Any] = {
        "raw_rows_read": 0,
        "staged_rows_written": 0,
        "batches": 0,
        "files": [],
        "output_files": [],
    }
    download_seconds = 0.0
    source_size_bytes: int | None = None

    if args.output_dir is not None:
        args.output_dir.mkdir(parents=True, exist_ok=True)

    if args.hdfs_path:
        client = HdfsClient()
        with downloaded_hdfs_parquet(args.hdfs_path, workdir=args.workdir, client=client) as info:
            download_seconds += info.download_seconds
            source_size_bytes = info.size_bytes
            _process_local_file(
                source_file=args.hdfs_path,
                local_path=info.local_path,
                args=args,
                profiler=profiler,
                totals=totals,
                output_index=0,
            )
    else:
        if args.input_file is not None:
            paths = [args.input_file]
            source_names = [str(args.input_file)]
        else:
            paths = sorted(Path(args.input_dir).glob("*.parquet"))
            if not paths:
                raise FileNotFoundError(f"Aucun Parquet dans {args.input_dir}")
            source_names = [str(path) for path in paths]
        for index, (local_path, source_name) in enumerate(zip(paths, source_names)):
            if args.max_rows is not None and totals["raw_rows_read"] >= args.max_rows:
                break
            _process_local_file(
                source_file=source_name,
                local_path=local_path,
                args=args,
                profiler=profiler,
                totals=totals,
                output_index=index,
            )

    wall_seconds = time.perf_counter() - started
    output_bytes = sum(item["bytes"] for item in totals["output_files"])
    reconciled = totals["raw_rows_read"] == totals["staged_rows_written"]
    metrics: dict[str, Any] = {
        "mission": "Mission 005 — socle B par lots (échantillon borné, sans règles qualité)",
        "quality_script_version": QUALITY_SCRIPT_VERSION,
        "status": "SUCCEEDED" if reconciled else "FAILED",
        "scope": "bounded_batch_sample",
        "production_B_run": False,
        "classification": "NOT_RUN_BOUNDED_SAMPLE_ONLY (règles D-05/D-06/D-14 dans prepare_production.py)",
        "parameters": {
            "batch_size": args.batch_size,
            "max_rows": args.max_rows,
            "run_id": args.run_id,
            "dataset_version": args.dataset_version,
            "schema_version": args.schema_version,
            "output_dir": str(args.output_dir) if args.output_dir is not None else None,
            "hdfs_path": args.hdfs_path,
        },
        "counts": {
            "raw_rows_read": totals["raw_rows_read"],
            "staged_rows_written": totals["staged_rows_written"],
            "valid_rows": None,
            "rejected_rows": None,
            "flagged_rows": None,
            "batches": totals["batches"],
            "files": totals["files"],
            "reconciliation_raw_eq_staged": reconciled,
        },
        "metrics": {
            "wall_seconds": round(wall_seconds, 3),
            "download_seconds": round(download_seconds, 3),
            "source_download_size_bytes": source_size_bytes,
            "output_bytes": output_bytes,
            "output_files": totals["output_files"],
            "peak_rss_bytes": _peak_rss_bytes(),
            "peak_rss_mib": round(_peak_rss_bytes() / (1024 * 1024), 2),
        },
        "profile": profiler.result(),
    }
    if not reconciled:
        raise AssertionError(
            f"Réconciliation raw/staged échouée : {totals['raw_rows_read']} != {totals['staged_rows_written']}"
        )
    return metrics


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        metrics = run(args)
    except Exception as exc:  # noqa: BLE001 - CLI doit rapporter l'échec explicitement
        print(json.dumps({"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1
    payload = json.dumps(metrics, ensure_ascii=False, indent=2, sort_keys=True)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
