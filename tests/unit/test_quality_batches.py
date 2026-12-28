from __future__ import annotations

from pathlib import Path

import pyarrow.parquet as pq
import pytest

from src.quality.batches import (
    BoundedParquetWriter,
    downloaded_hdfs_parquet,
    iter_local_parquet_batches,
)
from src.quality.canonical import harmonize_batch, staging_schema


def test_iter_local_batches_bounds_and_offsets(fixture_parquet: Path) -> None:
    seen: list[tuple[int, int, int]] = []
    for batch_index, start_row, batch in iter_local_parquet_batches(fixture_parquet, batch_size=5):
        seen.append((batch_index, start_row, batch.num_rows))
        assert batch.num_rows <= 5
    assert seen == [(0, 0, 5), (1, 5, 5), (2, 10, 2)]


def test_iter_local_batches_rejects_invalid_batch_size(fixture_parquet: Path) -> None:
    with pytest.raises(ValueError, match="batch_size"):
        list(iter_local_parquet_batches(fixture_parquet, batch_size=0))


def test_bounded_writer_roundtrip(fixture_parquet: Path, tmp_path: Path) -> None:
    out = tmp_path / "out.staging.parquet"
    rows_in = 0
    with BoundedParquetWriter(out, staging_schema()) as writer:
        for _, start_row, batch in iter_local_parquet_batches(fixture_parquet, batch_size=5):
            harmonized = harmonize_batch(
                batch,
                source_file="fixture://a",
                run_id="run_test",
                dataset_version="yellow_2025_v001",
                start_row_number=start_row,
            )
            writer.write_batch(harmonized)
            rows_in += harmonized.num_rows
    assert rows_in == 12
    pf = pq.ParquetFile(out)
    assert pf.metadata.num_rows == 12
    assert pf.schema_arrow == staging_schema()
    table = pq.read_table(out)
    assert table.column("source_row_number").to_pylist() == list(range(12))


def test_bounded_writer_rejects_wrong_schema(fixture_parquet: Path, tmp_path: Path) -> None:
    out = tmp_path / "bad.parquet"
    writer = BoundedParquetWriter(out, staging_schema())
    try:
        bad_batch = next(iter(pq.ParquetFile(fixture_parquet).iter_batches(batch_size=2)))
        with pytest.raises(ValueError, match="Schéma"):
            writer.write_batch(bad_batch)
    finally:
        writer.close()


class _FakeDownloadClient:
    def __init__(self, source: Path) -> None:
        self.source = source
        self.calls: list[tuple[str, Path]] = []

    def download_to_host(self, hdfs_path: str, host_path: Path) -> dict[str, float]:
        self.calls.append((hdfs_path, host_path))
        host_path.parent.mkdir(parents=True, exist_ok=True)
        host_path.write_bytes(self.source.read_bytes())
        return {"hdfs_get_seconds": 0.25, "docker_cp_seconds": 0.5}


def test_downloaded_hdfs_parquet_cleans_up(fixture_parquet: Path, tmp_path: Path) -> None:
    client = _FakeDownloadClient(fixture_parquet)
    workdir = tmp_path / "downloads"
    hdfs_path = "/data/nyc_mobility/raw/yellow_taxi/year=2025/month=01/yellow_tripdata_2025-01.parquet"
    with downloaded_hdfs_parquet(hdfs_path, workdir=workdir, client=client) as info:
        assert info.hdfs_path == hdfs_path
        assert info.local_path.exists()
        assert info.size_bytes == fixture_parquet.stat().st_size
        assert info.download_seconds == pytest.approx(0.75)
        assert client.calls == [(hdfs_path, info.local_path)]
    assert not info.local_path.exists()


def test_downloaded_hdfs_parquet_cleans_up_on_error(fixture_parquet: Path, tmp_path: Path) -> None:
    client = _FakeDownloadClient(fixture_parquet)
    workdir = tmp_path / "downloads2"
    with pytest.raises(RuntimeError, match="boom"):
        with downloaded_hdfs_parquet("/hdfs/x.parquet", workdir=workdir, client=client) as info:
            raise RuntimeError("boom")
    assert not info.local_path.exists()
