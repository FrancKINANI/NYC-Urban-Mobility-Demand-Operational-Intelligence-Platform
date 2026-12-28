"""Schéma canonique `canonical_v1` et harmonisation variante C (2025).

L'harmonisation est une conversion de schéma/type sans décision de validité :
- aucune ligne n'est filtrée, supprimée ou dupliquée ;
- les valeurs brutes (y compris anomalies) sont conservées ;
- la provenance est ajoutée (`schema_version`, `source_file`, `source_row_number`,
  `run_id`, `dataset_version`) ;
- `source_row_number` est l'index physique de ligne dans le fichier source, **base 0**
  (première ligne = 0), continu à travers les row groups et les lots ;
- les champs dépendant de décisions ouvertes (`trip_id` D-14, features temporelles D-06)
  ne sont pas ajoutés au staging.
"""
from __future__ import annotations

import pyarrow as pa
import pyarrow.compute as pc

from src.ingestion.contracts import SCHEMA_VERSION, schema_signature, validate_variant_c_signature

CANONICAL_SCHEMA_VERSION = SCHEMA_VERSION

# (colonne source variante C, nom canonique, type cible Arrow)
VARIANT_C_MAPPING: list[tuple[str, str, pa.DataType]] = [
    ("VendorID", "vendor_id", pa.int32()),
    ("tpep_pickup_datetime", "pickup_datetime", pa.timestamp("us")),
    ("tpep_dropoff_datetime", "dropoff_datetime", pa.timestamp("us")),
    ("passenger_count", "passenger_count", pa.int32()),
    ("trip_distance", "trip_distance_mi", pa.float64()),
    ("RatecodeID", "ratecode_id", pa.int32()),
    ("store_and_fwd_flag", "store_and_fwd_flag", pa.string()),
    ("PULocationID", "pickup_location_id", pa.int32()),
    ("DOLocationID", "dropoff_location_id", pa.int32()),
    ("payment_type", "payment_type", pa.int32()),
    ("fare_amount", "fare_amount", pa.float64()),
    ("extra", "extra", pa.float64()),
    ("mta_tax", "mta_tax", pa.float64()),
    ("tip_amount", "tip_amount", pa.float64()),
    ("tolls_amount", "tolls_amount", pa.float64()),
    ("improvement_surcharge", "improvement_surcharge", pa.float64()),
    ("total_amount", "total_amount", pa.float64()),
    ("congestion_surcharge", "congestion_surcharge", pa.float64()),
    ("Airport_fee", "airport_fee", pa.float64()),
    ("cbd_congestion_fee", "cbd_congestion_fee", pa.float64()),
]

PROVENANCE_FIELDS: list[tuple[str, pa.DataType]] = [
    ("schema_version", pa.string()),
    ("source_file", pa.string()),
    ("source_row_number", pa.int64()),
    ("run_id", pa.string()),
    ("dataset_version", pa.string()),
]


def canonical_data_fields() -> list[pa.Field]:
    """20 champs canoniques de données (tous nullables pour préserver les NULL bruts)."""
    return [pa.field(name, dtype, nullable=True) for _, name, dtype in VARIANT_C_MAPPING]


def provenance_fields() -> list[pa.Field]:
    return [pa.field(name, dtype, nullable=False) for name, dtype in PROVENANCE_FIELDS]


def staging_schema() -> pa.Schema:
    """Schéma staging : 20 champs canoniques + 5 champs de provenance (25 colonnes)."""
    return pa.schema([*canonical_data_fields(), *provenance_fields()])


def validate_variant_c_batch(batch: pa.RecordBatch) -> None:
    """Refuse tout lot dont le schéma source n'est pas exactement la variante C 2025."""
    validate_variant_c_signature(schema_signature(batch.schema))


def harmonize_batch(
    batch: pa.RecordBatch,
    *,
    source_file: str,
    run_id: str,
    dataset_version: str,
    start_row_number: int = 0,
    schema_version: str = CANONICAL_SCHEMA_VERSION,
) -> pa.RecordBatch:
    """Convertit un lot variante C vers le schéma staging, sans juger la validité."""
    validate_variant_c_batch(batch)
    if start_row_number < 0:
        raise ValueError("start_row_number doit être >= 0")

    n = batch.num_rows
    arrays: list[pa.Array] = []
    for source_name, _, target_type in VARIANT_C_MAPPING:
        column = batch.column(source_name)
        if column.type != target_type:
            column = pc.cast(column, target_type, safe=True)
        arrays.append(column)

    arrays.extend(
        [
            pa.repeat(pa.scalar(schema_version, type=pa.string()), n),
            pa.repeat(pa.scalar(source_file, type=pa.string()), n),
            pa.array(range(start_row_number, start_row_number + n), type=pa.int64()),
            pa.repeat(pa.scalar(run_id, type=pa.string()), n),
            pa.repeat(pa.scalar(dataset_version, type=pa.string()), n),
        ]
    )
    result = pa.RecordBatch.from_arrays(arrays, schema=staging_schema())
    if result.num_rows != n:
        raise AssertionError(f"Harmonisation: {result.num_rows} lignes produites pour {n} lignes source")
    return result
