"""Validation et réconciliation en flux des sorties analytiques (Mission 009).

Lit les JSONL produits par Job A (demand_hourly_zone, performance_hourly_zone)
et Job B (od_flows), vérifie le schéma, les types, l'ordre/tri par clé et les
invariants de réconciliation contre le manifeste de préparation B. Recalcule
aussi, sur un échantillon borné de `clean/` (mois et jours choisis), les
agrégats attendus avec Python/PyArrow indépendamment des jobs Java.

Aucune collection complète n'est chargée en mémoire : lecture ligne par ligne
des sorties (HDFS via CLI conteneur ou fichiers locaux), agrégats par lots
PyArrow pour l'échantillon.
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from src.ingestion.contracts import DATASET_VERSION, TIMEZONE
from src.ingestion.hdfs_utils import (
    HdfsClient,
    HdfsError,
    validate_dataset_version,
    validate_run_id,
)

VALIDATOR_VERSION = "analytics_validation_v1"
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")

DEMAND_FIELDS = {
    "dataset_version", "run_id", "hour_start", "timezone",
    "pickup_location_id", "pickup_count",
}
PERFORMANCE_FIELDS = {
    "dataset_version", "run_id", "hour_start", "timezone", "pickup_location_id",
    "trip_count", "sum_duration_min", "mean_duration_min", "median_duration_min",
    "sum_distance_mi", "mean_distance_mi", "speed_valid_count", "sum_speed_mph",
    "mean_speed_mph", "flagged_count",
}
OD_FIELDS = {
    "dataset_version", "run_id", "period_start", "period_grain", "timezone",
    "pickup_location_id", "dropoff_location_id", "trip_count",
}

# Tolérances de réconciliation flottante (documentées) : les sorties Java sont
# sérialisées à 6 décimales fixes, l'ordre d'addition diffère entre Java et
# Python. Tolérance somme : 1e-6 absolu + 1e-9 relatif ; moyenne : 2e-6 + 1e-9 relatif.
SUM_ABS_TOL = 1e-6
SUM_REL_TOL = 1e-9
MEAN_ABS_TOL = 2e-6
MEAN_REL_TOL = 1e-9


class ValidationError(RuntimeError):
    pass


class FileSource:
    def exists(self, path: str) -> bool:  # pragma: no cover - interface
        raise NotImplementedError

    def list_part_files(self, directory: str) -> list[str]:  # pragma: no cover
        raise NotImplementedError

    def size(self, path: str) -> int:  # pragma: no cover
        raise NotImplementedError

    def lines(self, path: str) -> Iterator[str]:  # pragma: no cover
        raise NotImplementedError


class LocalFileSource(FileSource):
    def exists(self, path: str) -> bool:
        return Path(path).exists()

    def list_part_files(self, directory: str) -> list[str]:
        p = Path(directory)
        if not p.is_dir():
            raise ValidationError(f"Répertoire de sortie absent : {directory}")
        return sorted(
            str(child)
            for child in p.iterdir()
            if child.is_file() and child.name.startswith("part-")
        )

    def size(self, path: str) -> int:
        return Path(path).stat().st_size

    def lines(self, path: str) -> Iterator[str]:
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                yield line


class HdfsFileSource(FileSource):
    def __init__(self, client: HdfsClient) -> None:
        self.client = client

    def exists(self, path: str) -> bool:
        return self.client.exists(path)

    def _status(self, path: str) -> dict[str, Any]:
        try:
            return self.client.status(path)
        except FileNotFoundError as exc:
            raise ValidationError(f"Chemin HDFS absent : {path}") from exc

    def list_part_files(self, directory: str) -> list[str]:
        status = self._status(directory)
        if status.get("type") != "DIRECTORY":
            raise ValidationError(f"Pas un répertoire HDFS : {directory}")
        entries = self.client.list_status(directory)
        files = sorted(
            f"{directory.rstrip('/')}/{entry['pathSuffix']}"
            for entry in entries
            if entry.get("type") == "FILE" and entry["pathSuffix"].startswith("part-")
        )
        if not files:
            raise ValidationError(f"Aucun fichier part-* dans {directory}")
        return files

    def size(self, path: str) -> int:
        return int(self._status(path)["length"])

    def lines(self, path: str) -> Iterator[str]:
        cmd = [
            "docker", "exec", "-u", self.client.user, self.client.container,
            "hdfs", "dfs", "-cat", path,
        ]
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1
        )
        assert proc.stdout is not None
        try:
            for line in proc.stdout:
                yield line
        finally:
            active_exception = sys.exc_info()[0] is not None
            rest = proc.communicate()[0]
            if not active_exception and proc.returncode != 0:
                raise HdfsError(
                    f"hdfs dfs -cat {path} échoué (rc={proc.returncode}) : {(rest or '').strip()}"
                )


def _is_int(value: Any) -> bool:
    return type(value) is int


def _is_number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(float(value))


def _parse_iso(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str) or not ISO_RE.match(value):
        raise ValidationError(f"{field_name} ISO invalide : {value!r}")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S")
    except ValueError as exc:
        raise ValidationError(f"{field_name} date invalide : {value!r}") from exc


def _check_common(doc: dict[str, Any], run_id: str, dataset_version: str) -> None:
    if doc.get("dataset_version") != dataset_version:
        raise ValidationError(
            f"dataset_version inattendu : {doc.get('dataset_version')!r} != {dataset_version!r}"
        )
    if doc.get("run_id") != run_id:
        raise ValidationError(f"run_id inattendu : {doc.get('run_id')!r} != {run_id!r}")
    if doc.get("timezone") != TIMEZONE:
        raise ValidationError(f"timezone inattendu : {doc.get('timezone')!r}")


def _check_fields(doc: dict[str, Any], expected: set[str], label: str) -> None:
    actual = set(doc.keys())
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ValidationError(f"{label} champs non conformes (manquants={missing}, extras={extra})")


def _load_json_line(line: str, label: str, line_no: int) -> dict[str, Any]:
    try:
        doc = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"{label} ligne {line_no} JSON invalide : {exc}") from exc
    if not isinstance(doc, dict):
        raise ValidationError(f"{label} ligne {line_no} n'est pas un objet JSON")
    return doc


def _validate_demand_doc(doc: dict[str, Any], run_id: str, dataset_version: str) -> tuple[str, int]:
    _check_fields(doc, DEMAND_FIELDS, "demand_hourly_zone")
    _check_common(doc, run_id, dataset_version)
    dt = _parse_iso(doc["hour_start"], "hour_start")
    if dt.minute != 0 or dt.second != 0:
        raise ValidationError(f"hour_start non aligné sur l'heure : {doc['hour_start']}")
    loc = doc["pickup_location_id"]
    if not _is_int(loc) or not (1 <= loc <= 265):
        raise ValidationError(f"pickup_location_id invalide : {loc!r}")
    count = doc["pickup_count"]
    if not _is_int(count) or count <= 0:
        raise ValidationError(f"pickup_count invalide : {count!r}")
    return doc["hour_start"], loc


def _validate_performance_doc(
    doc: dict[str, Any], run_id: str, dataset_version: str
) -> tuple[str, int, dict[str, float | int]]:
    _check_fields(doc, PERFORMANCE_FIELDS, "performance_hourly_zone")
    _check_common(doc, run_id, dataset_version)
    dt = _parse_iso(doc["hour_start"], "hour_start")
    if dt.minute != 0 or dt.second != 0:
        raise ValidationError(f"hour_start non aligné sur l'heure : {doc['hour_start']}")
    loc = doc["pickup_location_id"]
    if not _is_int(loc) or not (1 <= loc <= 265):
        raise ValidationError(f"pickup_location_id invalide : {loc!r}")
    trip_count = doc["trip_count"]
    if not _is_int(trip_count) or trip_count <= 0:
        raise ValidationError(f"trip_count invalide : {trip_count!r}")
    if doc["median_duration_min"] is not None:
        raise ValidationError("median_duration_min doit être null (D-07)")
    numeric_fields = (
        "sum_duration_min", "mean_duration_min", "sum_distance_mi", "mean_distance_mi",
        "sum_speed_mph", "flagged_count", "speed_valid_count",
    )
    for name in numeric_fields:
        if not _is_number(doc[name]):
            raise ValidationError(f"{name} non numérique : {doc[name]!r}")
    for name in ("sum_duration_min", "mean_duration_min", "sum_distance_mi",
                 "mean_distance_mi", "sum_speed_mph"):
        if float(doc[name]) < 0.0:
            raise ValidationError(f"{name} négatif : {doc[name]!r}")
    flagged = doc["flagged_count"]
    speed_valid = doc["speed_valid_count"]
    if not _is_int(flagged) or flagged < 0:
        raise ValidationError(f"flagged_count invalide : {flagged!r}")
    if not _is_int(speed_valid) or speed_valid < 0:
        raise ValidationError(f"speed_valid_count invalide : {speed_valid!r}")
    if flagged > trip_count:
        raise ValidationError("flagged_count > trip_count")
    if speed_valid > trip_count:
        raise ValidationError("speed_valid_count > trip_count")
    mean_speed = doc["mean_speed_mph"]
    if speed_valid == 0:
        if mean_speed is not None:
            raise ValidationError("mean_speed_mph doit être null si speed_valid_count=0")
    else:
        if not _is_number(mean_speed):
            raise ValidationError(f"mean_speed_mph invalide : {mean_speed!r}")
        expected_speed = float(doc["sum_speed_mph"]) / speed_valid
        if abs(float(mean_speed) - expected_speed) > MEAN_ABS_TOL + MEAN_REL_TOL * abs(expected_speed):
            raise ValidationError(
                f"mean_speed_mph incohérent : {mean_speed} vs {expected_speed}"
            )
    expected_duration = float(doc["sum_duration_min"]) / trip_count
    if abs(float(doc["mean_duration_min"]) - expected_duration) > MEAN_ABS_TOL + MEAN_REL_TOL * abs(expected_duration):
        raise ValidationError("mean_duration_min incohérent avec sum/trip_count")
    expected_distance = float(doc["sum_distance_mi"]) / trip_count
    if abs(float(doc["mean_distance_mi"]) - expected_distance) > MEAN_ABS_TOL + MEAN_REL_TOL * abs(expected_distance):
        raise ValidationError("mean_distance_mi incohérent avec sum/trip_count")
    metrics = {
        "trip_count": trip_count,
        "sum_duration_min": float(doc["sum_duration_min"]),
        "sum_distance_mi": float(doc["sum_distance_mi"]),
        "speed_valid_count": speed_valid,
        "sum_speed_mph": float(doc["sum_speed_mph"]),
        "flagged_count": flagged,
    }
    return doc["hour_start"], loc, metrics


def _validate_od_doc(
    doc: dict[str, Any], run_id: str, dataset_version: str
) -> tuple[tuple[str, int, int], int]:
    _check_fields(doc, OD_FIELDS, "od_flows")
    _check_common(doc, run_id, dataset_version)
    if doc["period_grain"] != "day":
        raise ValidationError(f"period_grain inattendu : {doc['period_grain']!r}")
    dt = _parse_iso(doc["period_start"], "period_start")
    if dt.hour != 0 or dt.minute != 0 or dt.second != 0:
        raise ValidationError(f"period_start non aligné sur le jour : {doc['period_start']}")
    origin = doc["pickup_location_id"]
    dest = doc["dropoff_location_id"]
    if not _is_int(origin) or not (1 <= origin <= 265):
        raise ValidationError(f"pickup_location_id invalide : {origin!r}")
    if not _is_int(dest) or not (1 <= dest <= 265):
        raise ValidationError(f"dropoff_location_id invalide : {dest!r}")
    count = doc["trip_count"]
    if not _is_int(count) or count <= 0:
        raise ValidationError(f"trip_count invalide : {count!r}")
    return (doc["period_start"], origin, dest), count


@dataclass
class ValidationReport:
    run_id: str
    dataset_version: str
    validator_version: str = VALIDATOR_VERSION
    status: str = "RUNNING"
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str | None = None
    duration_seconds: float | None = None
    errors: list[str] = field(default_factory=list)
    collections: dict[str, Any] = field(default_factory=dict)
    reconciliation: dict[str, Any] = field(default_factory=dict)
    independent_sample: dict[str, Any] = field(default_factory=dict)
    tolerances: dict[str, Any] = field(default_factory=lambda: {
        "sum_abs": SUM_ABS_TOL,
        "sum_rel": SUM_REL_TOL,
        "mean_abs": MEAN_ABS_TOL,
        "mean_rel": MEAN_REL_TOL,
        "format": "flottants Java sérialisés à 6 décimales fixes (%.6f)",
    })

    def to_dict(self) -> dict[str, Any]:
        return {
            "manifest_type": "analytics_validation_report",
            "validator_version": self.validator_version,
            "run_id": self.run_id,
            "dataset_version": self.dataset_version,
            "status": self.status,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "duration_seconds": self.duration_seconds,
            "errors": self.errors,
            "collections": self.collections,
            "reconciliation": self.reconciliation,
            "independent_sample": self.independent_sample,
            "tolerances": self.tolerances,
        }


def _iter_validated_lines(
    source: FileSource,
    files: list[str],
    label: str,
) -> Iterator[tuple[int, dict[str, Any]]]:
    line_no = 0
    for path in files:
        for raw in source.lines(path):
            line_no += 1
            if not raw.strip():
                raise ValidationError(f"{label}: ligne vide inattendue dans {path}")
            yield line_no, _load_json_line(raw, label, line_no)


def validate_aggregates(
    source: FileSource,
    job_a_dir: str,
    job_b_dir: str,
    run_id: str,
    dataset_version: str,
    expected_valid_rows: int,
    expected_flagged_rows: int | None = None,
    sample_months: list[str] | None = None,
    sample_od_days: list[str] | None = None,
) -> tuple[ValidationReport, dict[str, Any]]:
    """Valide les sorties et retourne (rapport, échantillon collecté pour contrôle indépendant)."""
    report = ValidationReport(run_id=run_id, dataset_version=dataset_version)
    t0 = time.perf_counter()
    collected_sample: dict[str, Any] = {
        "months": set(sample_months or []),
        "od_days": set(sample_od_days or []),
        "demand": {},
        "performance": {},
        "od": {},
    }
    try:
        for label, directory in (("job_a", job_a_dir), ("job_b", job_b_dir)):
            success_marker = f"{directory.rstrip('/')}/_SUCCESS"
            if not source.exists(success_marker):
                raise ValidationError(f"Marqueur _SUCCESS absent : {success_marker}")

        demand_dir = f"{job_a_dir.rstrip('/')}/demand_hourly_zone"
        performance_dir = f"{job_a_dir.rstrip('/')}/performance_hourly_zone"
        od_dir = f"{job_b_dir.rstrip('/')}/od_flows"
        demand_files = source.list_part_files(demand_dir)
        performance_files = source.list_part_files(performance_dir)
        od_files = source.list_part_files(od_dir)
        demand_names = [Path(p).name for p in demand_files]
        performance_names = [Path(p).name for p in performance_files]
        if demand_names != performance_names:
            raise ValidationError(
                f"Fichiers demand/performance non appariés : {demand_names} vs {performance_names}"
            )

        report.collections["job_a"] = {
            "hdfs_output_dir": job_a_dir,
            "success_marker": True,
            "demand_files": [
                {"path": p, "size_bytes": source.size(p)} for p in demand_files
            ],
            "performance_files": [
                {"path": p, "size_bytes": source.size(p)} for p in performance_files
            ],
        }
        report.collections["job_b"] = {
            "hdfs_output_dir": job_b_dir,
            "success_marker": True,
            "od_files": [{"path": p, "size_bytes": source.size(p)} for p in od_files],
        }

        # --- Job A : demande + performance appariées par clé dans chaque partition ---
        def _job_a_partition(file_idx: int, d_path: str, p_path: str):
            prev_key: tuple[str, int] | None = None
            # Itérateurs synchronisés ligne par ligne
            d_iter = _iter_validated_lines(source, [d_path], f"demand[{file_idx}]")
            p_iter = _iter_validated_lines(source, [p_path], f"performance[{file_idx}]")
            while True:
                try:
                    d_line_no, d_doc = next(d_iter)
                    d_end = False
                except StopIteration:
                    d_end = True
                try:
                    p_line_no, p_doc = next(p_iter)
                    p_end = False
                except StopIteration:
                    p_end = True
                if d_end and p_end:
                    break
                if d_end != p_end:
                    raise ValidationError(
                        f"Nombre de lignes demand/performance différent dans {d_path} / {p_path}"
                    )
                assert not d_end and not p_end
                try:
                    d_key = _validate_demand_doc(d_doc, run_id, dataset_version)
                except ValidationError as exc:
                    raise ValidationError(f"{d_path} ligne {d_line_no}: {exc}") from exc
                try:
                    p_key = _validate_performance_doc(p_doc, run_id, dataset_version)
                except ValidationError as exc:
                    raise ValidationError(f"{p_path} ligne {p_line_no}: {exc}") from exc
                key = d_key
                if key != p_key[:2]:
                    raise ValidationError(
                        f"Clé demand/performance différente : {d_key} vs {p_key[:2]}"
                    )
                if prev_key is not None and key <= prev_key:
                    raise ValidationError(
                        f"Clés non strictement croissantes dans partition {file_idx} : {prev_key} -> {key}"
                    )
                prev_key = key
                performance = p_key[2]
                if d_doc["pickup_count"] != performance["trip_count"]:
                    raise ValidationError(
                        f"pickup_count != trip_count pour {key}: {d_doc['pickup_count']} vs {performance['trip_count']}"
                    )
                yield key, d_doc, p_doc, performance

        demand_keys = 0
        performance_keys = 0
        sum_pickup = 0
        sum_trip = 0
        sum_flagged = 0
        sum_speed_valid = 0
        job_a_streams = [
            _job_a_partition(i, d_path, p_path)
            for i, (d_path, p_path) in enumerate(zip(demand_files, performance_files))
        ]
        # Fusion k-way des partitions triées : détecte aussi les clés dupliquées
        # entre partitions sans charger l'ensemble des clés en mémoire.
        prev_global: tuple[str, int] | None = None
        for key, d_doc, p_doc, performance in heapq.merge(
            *job_a_streams, key=lambda item: item[0]
        ):
            if prev_global is not None and key <= prev_global:
                raise ValidationError(
                    f"Clé Job A dupliquée ou désordonnée entre partitions : {prev_global} -> {key}"
                )
            prev_global = key
            demand_keys += 1
            performance_keys += 1
            sum_pickup += d_doc["pickup_count"]
            sum_trip += int(performance["trip_count"])
            sum_flagged += int(performance["flagged_count"])
            sum_speed_valid += int(performance["speed_valid_count"])
            month = key[0][:7]
            if month in collected_sample["months"]:
                collected_sample["demand"][key] = d_doc["pickup_count"]
                collected_sample["performance"][key] = dict(p_doc)
        report.collections["job_a"].update({
            "demand_keys": demand_keys,
            "performance_keys": performance_keys,
            "sum_pickup_count": sum_pickup,
            "sum_trip_count": sum_trip,
            "sum_flagged_count": sum_flagged,
            "sum_speed_valid_count": sum_speed_valid,
        })

        # --- Job B : od_flows ---
        def _od_partition(file_idx: int, od_path: str):
            prev_od: tuple[str, int, int] | None = None
            for line_no, doc in _iter_validated_lines(source, [od_path], f"od[{file_idx}]"):
                try:
                    key, count = _validate_od_doc(doc, run_id, dataset_version)
                except ValidationError as exc:
                    raise ValidationError(f"{od_path} ligne {line_no}: {exc}") from exc
                if prev_od is not None and key <= prev_od:
                    raise ValidationError(
                        f"Clés OD non strictement croissantes dans {od_path} : {prev_od} -> {key}"
                    )
                prev_od = key
                yield key, count, od_path, line_no

        od_keys = 0
        sum_od_trips = 0
        od_streams = [_od_partition(i, path) for i, path in enumerate(od_files)]
        prev_od_global: tuple[str, int, int] | None = None
        for key, count, od_path, line_no in heapq.merge(
            *od_streams, key=lambda item: item[0]
        ):
            if prev_od_global is not None and key <= prev_od_global:
                raise ValidationError(
                    f"Clé OD dupliquée ou désordonnée entre partitions ({od_path}:{line_no}) : "
                    f"{prev_od_global} -> {key}"
                )
            prev_od_global = key
            od_keys += 1
            sum_od_trips += count
            if key[0][:10] in collected_sample["od_days"]:
                collected_sample["od"][key] = count
        report.collections["job_b"].update({
            "od_keys": od_keys,
            "sum_trip_count": sum_od_trips,
        })

        recon = {
            "valid_rows_expected": expected_valid_rows,
            "sum_demand_pickup_count_eq_valid_rows": sum_pickup == expected_valid_rows,
            "sum_performance_trip_count_eq_valid_rows": sum_trip == expected_valid_rows,
            "sum_od_trip_count_eq_valid_rows": sum_od_trips == expected_valid_rows,
            "demand_keys_eq_performance_keys": demand_keys == performance_keys,
            "demand_pickup_eq_performance_trip_all_keys": True,
            "projection": {
                "sum_demand_pickup_count": sum_pickup,
                "sum_performance_trip_count": sum_trip,
                "sum_od_trip_count": sum_od_trips,
                "demand_keys": demand_keys,
                "od_keys": od_keys,
            },
        }
        if expected_flagged_rows is not None:
            recon["flagged_rows_expected"] = expected_flagged_rows
            recon["sum_flagged_count_eq_flagged_valid_rows"] = sum_flagged == expected_flagged_rows
        report.reconciliation = recon
        failed = [k for k, v in recon.items() if isinstance(v, bool) and not v]
        if failed:
            raise ValidationError(f"Réconciliation échouée : {failed} -> {recon}")

        report.status = "SUCCEEDED"
    except Exception as exc:  # noqa: BLE001
        report.status = "FAILED"
        report.errors.append(f"{type(exc).__name__}: {exc}")
        raise
    finally:
        report.completed_at = datetime.now(timezone.utc).isoformat()
        report.duration_seconds = round(time.perf_counter() - t0, 3)
    return report, collected_sample


# ---------------------------------------------------------------------------
# Contrôle indépendant Python/PyArrow sur échantillon borné de clean/
# ---------------------------------------------------------------------------

def _iso_from_micros(micros: int) -> str:
    seconds, micro = divmod(micros, 1_000_000)
    dt = datetime.fromtimestamp(seconds, tz=timezone.utc).replace(tzinfo=None)
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def recompute_sample_from_clean(
    clean_root: Path,
    collected: dict[str, Any],
) -> dict[str, Any]:
    """Recalcule indépendamment les agrégats des mois/jours échantillonnés.

    Lit uniquement les fichiers `clean/` locaux par lots PyArrow bornés et
    compare aux sorties Java déjà validées (déjà une réconciliation complète
    des totaux ; ceci est un contrôle de valeurs clé par clé).
    """
    import numpy as np
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    t0 = time.perf_counter()
    months: set[str] = collected.get("months", set())
    od_days: set[str] = collected.get("od_days", set())
    result: dict[str, Any] = {
        "sample_months": sorted(months),
        "sample_od_days": sorted(od_days),
        "status": "RUNNING",
        "checks": {},
        "seconds": None,
        "errors": [],
    }
    clean_files = sorted(clean_root.rglob("*.parquet"))
    if not clean_files:
        raise ValidationError(f"Aucun Parquet clean sous {clean_root}")
    month_prefix_re = re.compile(r"month=(\d{2})$")
    files_by_month: dict[str, list[Path]] = {}
    unpartitioned_files: list[Path] = []
    for path in clean_files:
        match = month_prefix_re.search(str(path.parent))
        if match:
            files_by_month.setdefault(f"2025-{match.group(1)}", []).append(path)
        else:
            unpartitioned_files.append(path)
    # cache des clés timestamp -> iso pour éviter les conversions répétées
    iso_cache: dict[int, str] = {}

    def iso_of(value: int) -> str:
        cached = iso_cache.get(value)
        if cached is None:
            cached = _iso_from_micros(value)
            iso_cache[value] = cached
        return cached

    try:
        if months:
            demand_expected: dict[tuple[str, int], int] = {}
            perf_expected: dict[tuple[str, int], list[float]] = {}
            for month in sorted(months):
                month_files = files_by_month.get(month, []) + unpartitioned_files
                for path in month_files:
                    pf = pq.ParquetFile(path)
                    for batch in pf.iter_batches(
                        columns=[
                            "pickup_datetime", "pickup_location_id", "duration_minutes",
                            "trip_distance_mi", "estimated_speed_mph", "quality_flags",
                            "is_valid",
                        ],
                        batch_size=65536,
                    ):
                        valid = batch.column(batch.schema.get_field_index("is_valid"))
                        if not pc.all(valid).as_py():
                            raise ValidationError(f"Ligne invalide dans clean/ : {path}")
                        pickup = batch.column(batch.schema.get_field_index("pickup_datetime"))
                        pickup_us = pc.cast(pickup, pa.int64()).to_numpy(zero_copy_only=False)
                        loc = batch.column(batch.schema.get_field_index("pickup_location_id")).to_numpy(zero_copy_only=False)
                        dur = batch.column(batch.schema.get_field_index("duration_minutes")).to_numpy(zero_copy_only=False)
                        dist = batch.column(batch.schema.get_field_index("trip_distance_mi")).to_numpy(zero_copy_only=False)
                        speed = batch.column(batch.schema.get_field_index("estimated_speed_mph")).to_numpy(zero_copy_only=False)
                        flags = batch.column(batch.schema.get_field_index("quality_flags"))
                        flag_len = pc.list_value_length(flags).fill_null(0).to_numpy(zero_copy_only=False)
                        if not np.all(np.isfinite(dur)) or not np.all(np.isfinite(dist)):
                            raise ValidationError(
                                f"Valeur non finie dans clean/ (durée/distance) : {path}"
                            )
                        speed_defined = ~np.isnan(speed)
                        if not np.all(np.isfinite(speed[speed_defined])):
                            raise ValidationError(f"Vitesse non finie dans clean/ : {path}")
                        hours = (pickup_us // 3_600_000_000) * 3_600_000_000
                        speed_valid = speed_defined & (dur > 0.0) & (dist > 0.0)
                        speed_zero = np.where(speed_valid, speed, 0.0)
                        for i in range(len(hours)):
                            hour_iso = iso_of(int(hours[i]))
                            if not hour_iso.startswith(month):
                                continue
                            key = (hour_iso, int(loc[i]))
                            demand_expected[key] = demand_expected.get(key, 0) + 1
                            acc = perf_expected.get(key)
                            if acc is None:
                                perf_expected[key] = [
                                    1.0, float(dur[i]), float(dist[i]),
                                    1.0 if speed_valid[i] else 0.0, float(speed_zero[i]),
                                    1.0 if flag_len[i] > 0 else 0.0,
                                ]
                            else:
                                acc[0] += 1.0
                                acc[1] += float(dur[i])
                                acc[2] += float(dist[i])
                                if speed_valid[i]:
                                    acc[3] += 1.0
                                    acc[4] += float(speed_zero[i])
                                if flag_len[i] > 0:
                                    acc[5] += 1.0
            java_demand = collected.get("demand", {})
            java_perf = collected.get("performance", {})
            if set(java_demand.keys()) != set(demand_expected.keys()):
                missing = len(set(demand_expected) - set(java_demand))
                extra = len(set(java_demand) - set(demand_expected))
                raise ValidationError(
                    f"Clés demande échantillon différentes (attendues absentes={missing}, extras={extra})"
                )
            if set(java_perf.keys()) != set(perf_expected.keys()):
                raise ValidationError("Clés performance échantillon différentes")
            max_sum_diff = {"duration": 0.0, "distance": 0.0, "speed": 0.0}
            max_mean_diff = {"duration": 0.0, "distance": 0.0, "speed": 0.0}
            for key, expected_count in demand_expected.items():
                if java_demand[key] != expected_count:
                    raise ValidationError(f"Pickup count différent pour {key}")
                jp = java_perf[key]
                ep = perf_expected[key]
                if int(jp["trip_count"]) != int(ep[0]):
                    raise ValidationError(f"Trip count différent pour {key}")
                if int(jp["speed_valid_count"]) != int(ep[3]):
                    raise ValidationError(f"speed_valid_count différent pour {key}")
                if int(jp["flagged_count"]) != int(ep[5]):
                    raise ValidationError(f"flagged_count différent pour {key}")
                for label, java_val, py_val, abs_tol, rel_tol in (
                    ("duration", jp["sum_duration_min"], ep[1], SUM_ABS_TOL, SUM_REL_TOL),
                    ("distance", jp["sum_distance_mi"], ep[2], SUM_ABS_TOL, SUM_REL_TOL),
                    ("speed", jp["sum_speed_mph"], ep[4], SUM_ABS_TOL, SUM_REL_TOL),
                ):
                    diff = abs(float(java_val) - float(py_val))
                    tol = abs_tol + rel_tol * abs(float(py_val))
                    max_sum_diff[label] = max(max_sum_diff[label], diff)
                    if diff > tol:
                        raise ValidationError(
                            f"Somme {label} différente pour {key}: java={java_val} py={py_val} tol={tol}"
                        )
                # Moyennes : java à 6 décimales, calculées depuis somme/count
                mean_pairs = [
                    ("duration", jp["mean_duration_min"], ep[1] / ep[0]),
                    ("distance", jp["mean_distance_mi"], ep[2] / ep[0]),
                ]
                if ep[3] > 0:
                    mean_pairs.append(("speed", jp["mean_speed_mph"], ep[4] / ep[3]))
                else:
                    if jp["mean_speed_mph"] is not None:
                        raise ValidationError("mean_speed_mph non null sans vitesse valide")
                for label, java_val, py_val in mean_pairs:
                    diff = abs(float(java_val) - float(py_val))
                    tol = MEAN_ABS_TOL + MEAN_REL_TOL * abs(float(py_val))
                    max_mean_diff[label] = max(max_mean_diff[label], diff)
                    if diff > tol:
                        raise ValidationError(
                            f"Moyenne {label} différente pour {key}: java={java_val} py={py_val} tol={tol}"
                        )
            result["checks"]["job_a_sample"] = {
                "status": "SUCCEEDED",
                "keys_compared": len(demand_expected),
                "rows_recomputed": int(sum(demand_expected.values())),
                "max_abs_sum_diff": max_sum_diff,
                "max_abs_mean_diff": max_mean_diff,
            }

        if od_days:
            od_expected: dict[tuple[str, int, int], int] = {}
            needed_months = sorted({day[:7] for day in od_days})
            # Les fichiers non partitionnés ne doivent être scannés qu'une seule fois
            # (sinon leurs lignes sont comptées une fois par mois sélectionné).
            od_scan_files = [
                path for month in needed_months for path in files_by_month.get(month, [])
            ] + unpartitioned_files
            for path in od_scan_files:
                    pf = pq.ParquetFile(path)
                    for batch in pf.iter_batches(
                        columns=["pickup_datetime", "pickup_location_id",
                                 "dropoff_location_id", "is_valid"],
                        batch_size=65536,
                    ):
                        valid = batch.column(batch.schema.get_field_index("is_valid"))
                        if not pc.all(valid).as_py():
                            raise ValidationError(f"Ligne invalide dans clean/ : {path}")
                        pickup = batch.column(batch.schema.get_field_index("pickup_datetime"))
                        pickup_us = pc.cast(pickup, pa.int64()).to_numpy(zero_copy_only=False)
                        origin = batch.column(batch.schema.get_field_index("pickup_location_id")).to_numpy(zero_copy_only=False)
                        dest = batch.column(batch.schema.get_field_index("dropoff_location_id")).to_numpy(zero_copy_only=False)
                        day_us = (pickup_us // 86_400_000_000) * 86_400_000_000
                        wanted = np.isin(day_us, [int(datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()) * 1_000_000 for d in od_days])
                        for i in np.nonzero(wanted)[0]:
                            key = (iso_of(int(day_us[i])), int(origin[i]), int(dest[i]))
                            od_expected[key] = od_expected.get(key, 0) + 1
            java_od = collected.get("od", {})
            if set(java_od.keys()) != set(od_expected.keys()):
                missing = len(set(od_expected) - set(java_od))
                extra = len(set(java_od) - set(od_expected))
                raise ValidationError(
                    f"Clés OD échantillon différentes (attendues absentes={missing}, extras={extra})"
                )
            for key, count in od_expected.items():
                if java_od[key] != count:
                    raise ValidationError(f"OD count différent pour {key}: {java_od[key]} vs {count}")
            result["checks"]["job_b_sample"] = {
                "status": "SUCCEEDED",
                "keys_compared": len(od_expected),
                "rows_recomputed": int(sum(od_expected.values())),
            }
        result["status"] = "SUCCEEDED"
    except Exception as exc:  # noqa: BLE001
        result["status"] = "FAILED"
        result["errors"].append(f"{type(exc).__name__}: {exc}")
        raise
    finally:
        result["seconds"] = round(time.perf_counter() - t0, 3)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--dataset-version", default=DATASET_VERSION)
    parser.add_argument("--job-a-dir", required=True)
    parser.add_argument("--job-b-dir", required=True)
    parser.add_argument("--prep-manifest", type=Path, required=True)
    parser.add_argument("--local", action="store_true", help="Chemins locaux au lieu de HDFS")
    parser.add_argument("--clean-root", type=Path, default=None)
    parser.add_argument("--sample-months", default="")
    parser.add_argument("--sample-od-days", default="")
    parser.add_argument("--manifest-local-out", type=Path, default=None)
    parser.add_argument("--report-json-out", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    args.run_id = validate_run_id(args.run_id)
    args.dataset_version = validate_dataset_version(args.dataset_version)
    prep_manifest = json.loads(args.prep_manifest.read_text(encoding="utf-8"))
    if prep_manifest.get("status") != "SUCCEEDED":
        raise SystemExit(f"Manifeste de préparation non SUCCEEDED : {prep_manifest.get('status')}")
    valid_rows = int(prep_manifest["counts"]["valid_rows"])
    flagged_rows = int(prep_manifest["counts"]["flagged_rows"])
    months = [m.strip() for m in args.sample_months.split(",") if m.strip()]
    od_days = [d.strip() for d in args.sample_od_days.split(",") if d.strip()]
    source: FileSource = LocalFileSource() if args.local else HdfsFileSource(HdfsClient(
        container=os.environ.get("NYC_HDFS_CONTAINER", "nyc-mobility-lab-master"),
        webhdfs_url=os.environ.get("NYC_WEBHDFS_URL", "http://127.0.0.1:19870/webhdfs/v1"),
    ))
    t0 = time.perf_counter()
    report, collected = validate_aggregates(
        source=source,
        job_a_dir=args.job_a_dir,
        job_b_dir=args.job_b_dir,
        run_id=args.run_id,
        dataset_version=args.dataset_version,
        expected_valid_rows=valid_rows,
        expected_flagged_rows=flagged_rows,
        sample_months=months,
        sample_od_days=od_days,
    )
    if args.clean_root is not None:
        sample = recompute_sample_from_clean(Path(args.clean_root), collected)
        report.independent_sample = sample
    payload = report.to_dict()
    payload["total_validation_seconds"] = round(time.perf_counter() - t0, 3)
    output = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.manifest_local_out is not None:
        args.manifest_local_out.parent.mkdir(parents=True, exist_ok=True)
        args.manifest_local_out.write_text(output + "\n", encoding="utf-8")
    if args.report_json_out is not None:
        args.report_json_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_json_out.write_text(output + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "collections": payload["collections"],
        "reconciliation": payload["reconciliation"],
        "independent_sample": payload["independent_sample"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
