from __future__ import annotations

from pathlib import Path

from src.quality.batches import iter_local_parquet_batches
from src.quality.canonical import harmonize_batch
from src.quality.profile import BatchProfiler, profile_batches


def _harmonized_batches(path: Path, batch_size: int = 5):
    for _, start_row, batch in iter_local_parquet_batches(path, batch_size=batch_size):
        yield harmonize_batch(
            batch,
            source_file="fixture://a",
            run_id="run_test",
            dataset_version="yellow_2025_v001",
            start_row_number=start_row,
        )


def test_profile_matches_fixture_expectations(fixture_parquet: Path) -> None:
    # Profilage lot par lot (2 lots de tailles différentes) identique à un seul lot.
    profiler = BatchProfiler()
    for batch in _harmonized_batches(fixture_parquet, batch_size=5):
        profiler.update(batch)
    multi = profiler.result()
    single = profile_batches(_harmonized_batches(fixture_parquet, batch_size=100))

    assert multi == single
    assert multi["rows"] == 12
    cols = multi["columns"]
    assert cols["pickup_datetime"]["null_count"] == 1
    assert cols["passenger_count"]["null_count"] == 3
    assert cols["vendor_id"]["null_count"] == 1
    assert cols["vendor_id"]["min"] == 1
    assert cols["vendor_id"]["max"] == 2
    assert cols["pickup_location_id"]["min"] == 1
    assert cols["pickup_location_id"]["max"] == 265
    assert cols["pickup_datetime"]["min"] == "2025-01-01T08:00:00"
    assert cols["pickup_datetime"]["max"] == "2025-12-31T23:55:00"
    assert multi["zones_264_265"] == {
        "pickup_location_id": {"264": 2, "265": 1},
        "dropoff_location_id": {"264": 1, "265": 2},
    }
