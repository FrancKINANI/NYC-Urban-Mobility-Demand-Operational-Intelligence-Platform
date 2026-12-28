from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.ingestion.contracts import SCHEMA_VERSION
from src.quality.batches import iter_local_parquet_batches
from src.quality.canonical import (
    harmonize_batch,
    staging_schema,
    validate_variant_c_batch,
)


def _all_harmonized(path: Path, batch_size: int = 5) -> pa.Table:
    batches = []
    for _, start_row, batch in iter_local_parquet_batches(path, batch_size=batch_size):
        batches.append(
            harmonize_batch(
                batch,
                source_file="fixture://a",
                run_id="run_test",
                dataset_version="yellow_2025_v001",
                start_row_number=start_row,
            )
        )
    return pa.Table.from_batches(batches, schema=staging_schema())


def test_staging_schema_has_20_canonical_and_5_provenance_columns() -> None:
    schema = staging_schema()
    names = schema.names
    assert len(names) == 25
    assert names[:20] == [
        "vendor_id",
        "pickup_datetime",
        "dropoff_datetime",
        "passenger_count",
        "trip_distance_mi",
        "ratecode_id",
        "store_and_fwd_flag",
        "pickup_location_id",
        "dropoff_location_id",
        "payment_type",
        "fare_amount",
        "extra",
        "mta_tax",
        "tip_amount",
        "tolls_amount",
        "improvement_surcharge",
        "total_amount",
        "congestion_surcharge",
        "airport_fee",
        "cbd_congestion_fee",
    ]
    assert names[20:] == [
        "schema_version",
        "source_file",
        "source_row_number",
        "run_id",
        "dataset_version",
    ]
    assert schema.field("vendor_id").type == pa.int32()
    assert schema.field("passenger_count").type == pa.int32()
    assert schema.field("ratecode_id").type == pa.int32()
    assert schema.field("payment_type").type == pa.int32()
    assert schema.field("store_and_fwd_flag").type == pa.string()
    assert schema.field("pickup_datetime").type == pa.timestamp("us")
    assert schema.field("source_row_number").type == pa.int64()


def test_harmonize_preserves_all_rows_and_anomalies(fixture_parquet: Path) -> None:
    raw = pq.read_table(fixture_parquet)
    harmonized = _all_harmonized(fixture_parquet, batch_size=5)
    assert raw.num_rows == 12
    assert harmonized.num_rows == 12

    # Provenance continue, base 0, à travers les lots.
    assert harmonized.column("source_row_number").to_pylist() == list(range(12))
    assert set(harmonized.column("source_file").to_pylist()) == {"fixture://a"}
    assert set(harmonized.column("run_id").to_pylist()) == {"run_test"}
    assert set(harmonized.column("dataset_version").to_pylist()) == {"yellow_2025_v001"}
    assert set(harmonized.column("schema_version").to_pylist()) == {SCHEMA_VERSION}

    # Renommage et conservation des valeurs brutes, y compris anomalies.
    assert harmonized.column("airport_fee").to_pylist() == raw.column("Airport_fee").to_pylist()
    assert harmonized.column("pickup_datetime").to_pylist() == raw.column("tpep_pickup_datetime").to_pylist()
    assert harmonized.column("pickup_datetime").to_pylist()[1] is None
    assert harmonized.column("pickup_location_id").to_pylist()[1] == 264
    assert harmonized.column("dropoff_location_id").to_pylist()[1] == 265
    assert harmonized.column("fare_amount").to_pylist()[1] == -5.0
    # dropoff < pickup conservé tel quel (aucune décision de validité ici).
    pickups = harmonized.column("pickup_datetime").to_pylist()
    dropoffs = harmonized.column("dropoff_datetime").to_pylist()
    assert dropoffs[2] < pickups[2]
    # Heures DST conservées sans conversion (D-06 ouverte).
    assert pickups[8].hour == 2 and pickups[8].minute == 30
    assert pickups[9].hour == 1 and pickups[9].minute == 30


def test_harmonize_rejects_non_variant_c_schema(fixture_parquet: Path) -> None:
    batch = next(iter(pq.ParquetFile(fixture_parquet).iter_batches(batch_size=2)))
    bad = batch.select([name for name in batch.schema.names if name != "cbd_congestion_fee"])
    with pytest.raises(ValueError, match="variante C"):
        validate_variant_c_batch(bad)
    with pytest.raises(ValueError, match="variante C"):
        harmonize_batch(
            bad,
            source_file="fixture://bad",
            run_id="run_test",
            dataset_version="yellow_2025_v001",
        )
