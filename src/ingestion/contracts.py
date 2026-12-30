"""Contrats, constantes partagées et contrôles locaux de l'ingestion HDFS 2025.

Ce module ne lit que les footers Parquet et le petit fichier de référence :
aucune ligne de trajet n'est chargée en mémoire. Il centralise les constantes
réellement partagées entre ingestion, qualité et analytique (version de dataset,
racine HDFS par défaut, fuseau métier D-06) pour éviter les copies divergentes.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

DATASET = "yellow_taxi"
YEAR = 2025
DATASET_VERSION = "yellow_2025_v001"
SCHEMA_VERSION = "canonical_v1"
DEFAULT_HDFS_ROOT = "/data/nyc_mobility"
TIMEZONE = "America/New_York"

EXPECTED_FILE_COUNT = 12
EXPECTED_TOTAL_ROWS = 48_722_602
EXPECTED_TOTAL_BYTES = 829_973_299
EXPECTED_ROW_GROUPS = 53
EXPECTED_MONTHS = [f"2025-{m:02d}" for m in range(1, 13)]

# Variante C 2025 : 20 colonnes, toutes optionnelles dans Parquet/Arrow.
EXPECTED_COLUMNS: list[tuple[str, str]] = [
    ("VendorID", "int32"),
    ("tpep_pickup_datetime", "timestamp[us]"),
    ("tpep_dropoff_datetime", "timestamp[us]"),
    ("passenger_count", "int64"),
    ("trip_distance", "double"),
    ("RatecodeID", "int64"),
    ("store_and_fwd_flag", "large_string"),
    ("PULocationID", "int32"),
    ("DOLocationID", "int32"),
    ("payment_type", "int64"),
    ("fare_amount", "double"),
    ("extra", "double"),
    ("mta_tax", "double"),
    ("tip_amount", "double"),
    ("tolls_amount", "double"),
    ("improvement_surcharge", "double"),
    ("total_amount", "double"),
    ("congestion_surcharge", "double"),
    ("Airport_fee", "double"),
    ("cbd_congestion_fee", "double"),
]

EXPECTED_LOOKUP_COLUMNS = ["LocationID", "Borough", "Zone", "service_zone"]
EXPECTED_LOOKUP_ROWS = 265
EXPECTED_LOOKUP_IDS = list(range(1, 266))


def month_filename(month: str) -> str:
    return f"yellow_tripdata_{month}.parquet"


def schema_signature(schema: Any) -> list[dict[str, Any]]:
    """Signature stable d'un schéma Arrow (nom, type texte, nullabilité)."""
    return [
        {"name": field.name, "type": str(field.type), "nullable": bool(field.nullable)}
        for field in schema
    ]


def schema_fingerprint(signature: list[dict[str, Any]]) -> str:
    canonical = json.dumps(signature, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_variant_c_signature(signature: list[dict[str, Any]]) -> None:
    actual = [(c["name"], c["type"]) for c in signature]
    if actual != EXPECTED_COLUMNS:
        missing = [c for c in EXPECTED_COLUMNS if c not in actual]
        extra = [c for c in actual if c not in EXPECTED_COLUMNS]
        raise ValueError(
            "Schéma Parquet non conforme à la variante C 2025 "
            f"(attendu {len(EXPECTED_COLUMNS)} colonnes, obtenu {len(actual)} ; "
            f"manquantes={missing}, inattendues={extra})"
        )
    non_nullable = [c["name"] for c in signature if not c["nullable"]]
    if non_nullable:
        raise ValueError(f"Colonnes inattendues non-nullables dans la variante C : {non_nullable}")


def inspect_parquet(path: Path) -> dict[str, Any]:
    """Lit uniquement le footer Parquet et retourne les métadonnées de contrôle."""
    pf = pq.ParquetFile(path)
    schema = schema_signature(pf.schema_arrow)
    meta = pf.metadata
    return {
        "size_bytes": path.stat().st_size,
        "rows": meta.num_rows,
        "row_groups": meta.num_row_groups,
        "columns_count": meta.num_columns,
        "created_by": meta.created_by,
        "schema_columns": schema,
        "schema_fingerprint": schema_fingerprint(schema),
    }


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """SHA-256 streaming d'un fichier (empreinte des octets d'origine)."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def validate_lookup_csv(path: Path) -> dict[str, Any]:
    """Contrôle le Taxi Zone Lookup sans le modifier (265 lignes, IDs 1..265)."""
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = list(reader.fieldnames or [])
        if columns != EXPECTED_LOOKUP_COLUMNS:
            raise ValueError(
                f"Colonnes lookup inattendues : {columns!r} (attendu {EXPECTED_LOOKUP_COLUMNS!r})"
            )
        ids: list[int] = []
        rows = 0
        for row in reader:
            rows += 1
            try:
                ids.append(int(row["LocationID"]))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"LocationID invalide ligne {rows}: {row.get('LocationID')!r}") from exc
    if rows != EXPECTED_LOOKUP_ROWS:
        raise ValueError(f"Lookup : {rows} lignes attendues {EXPECTED_LOOKUP_ROWS}")
    if sorted(ids) != EXPECTED_LOOKUP_IDS:
        raise ValueError("Lookup : les LocationID ne couvrent pas exactement 1..265 sans doublon")
    return {
        "rows": rows,
        "columns": columns,
        "location_id_min": min(ids),
        "location_id_max": max(ids),
    }
