"""Tests de la mécanique de partition/réconciliation avec des règles SYNTHÉTIQUES de test.

Ces codes `TEST_ONLY_*` ne sont pas des règles D-05 : ils vérifient uniquement le contrat
d'exécution (classification unique, motifs, flags, comptages).
"""
from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pytest

from src.quality.batches import iter_local_parquet_batches
from src.quality.canonical import harmonize_batch
from src.quality.partition import (
    ReconciliationError,
    assert_reconciliation,
    clean_schema,
    partition_batch,
    quarantine_schema,
)


def _fixture_harmonized_batches(path: Path, batch_size: int = 5):
    for _, start_row, batch in iter_local_parquet_batches(path, batch_size=batch_size):
        yield harmonize_batch(
            batch,
            source_file="fixture://a",
            run_id="run_test",
            dataset_version="yellow_2025_v001",
            start_row_number=start_row,
        )


def test_partition_reconciles_and_preserves_every_row(fixture_parquet: Path) -> None:
    raw_rows = 0
    valid_rows = 0
    rejected_rows = 0
    flagged_rows = 0
    reason_counts = {"TEST_ONLY_VENDOR_2": 0, "TEST_ONLY_DISTANCE_3": 0}
    flag_counts = {"TEST_ONLY_NULL_PASSENGER": 0}
    clean_row_numbers: list[int] = []
    quarantine_row_numbers: list[int] = []

    for batch in _fixture_harmonized_batches(fixture_parquet, batch_size=5):
        blocking_masks = {
            "TEST_ONLY_VENDOR_2": pc.fill_null(
                pc.equal(batch.column("vendor_id"), pa.scalar(2, pa.int32())), False
            ),
            "TEST_ONLY_DISTANCE_3": pc.fill_null(
                pc.equal(batch.column("trip_distance_mi"), pa.scalar(3.0, pa.float64())), False
            ),
        }
        flag_masks = {
            "TEST_ONLY_NULL_PASSENGER": pc.fill_null(
                pc.is_null(batch.column("passenger_count")), False
            ),
        }
        result = partition_batch(batch, blocking_masks=blocking_masks, flag_masks=flag_masks)
        assert result.clean.schema == clean_schema()
        assert result.quarantine.schema == quarantine_schema()
        raw_rows += result.raw_rows
        valid_rows += result.valid_rows
        rejected_rows += result.rejected_rows
        flagged_rows += result.flagged_rows
        for code, count in result.reason_counts.items():
            reason_counts[code] += count
        for code, count in result.flag_counts.items():
            flag_counts[code] += count
        clean_row_numbers.extend(result.clean.column("source_row_number").to_pylist())
        quarantine_row_numbers.extend(result.quarantine.column("source_row_number").to_pylist())

        # Validité et motifs par ligne.
        assert set(result.clean.column("is_valid").to_pylist()) <= {True}
        assert set(result.quarantine.column("is_valid").to_pylist()) <= {False}
        assert all(len(v) > 0 for v in result.quarantine.column("quarantine_reasons").to_pylist())
        for row_number, reasons in zip(
            result.quarantine.column("source_row_number").to_pylist(),
            result.quarantine.column("quarantine_reasons").to_pylist(),
        ):
            if row_number == 2:
                assert set(reasons) == {"TEST_ONLY_VENDOR_2", "TEST_ONLY_DISTANCE_3"}
            elif row_number == 1:
                assert reasons == ["TEST_ONLY_VENDOR_2"]

    assert raw_rows == 12
    assert reason_counts == {"TEST_ONLY_VENDOR_2": 2, "TEST_ONLY_DISTANCE_3": 1}
    assert rejected_rows == 2
    assert valid_rows == 10
    assert flagged_rows == 2  # lignes 5 et 6 valides ; ligne 1 rejetée non comptée
    assert flag_counts == {"TEST_ONLY_NULL_PASSENGER": 2}
    assert sorted(clean_row_numbers + quarantine_row_numbers) == list(range(12))
    assert set(clean_row_numbers).isdisjoint(quarantine_row_numbers)
    assert_reconciliation(raw_rows, valid_rows, rejected_rows)


def test_reconciliation_raises_on_mismatch() -> None:
    with pytest.raises(ReconciliationError, match="raw_rows=12"):
        assert_reconciliation(12, 10, 1)


def test_partition_rejects_invalid_masks(fixture_parquet: Path) -> None:
    batch = next(_fixture_harmonized_batches(fixture_parquet, batch_size=5))
    with pytest.raises(ValueError, match="longueur"):
        partition_batch(
            batch,
            blocking_masks={"BAD_LEN": pa.array([True], type=pa.bool_())},
        )
    with pytest.raises(ValueError, match="nulles"):
        partition_batch(
            batch,
            blocking_masks={
                "NULL_MASK": pa.array([None] * batch.num_rows, type=pa.bool_()),
            },
        )
    with pytest.raises(ValueError, match="non booléen"):
        partition_batch(
            batch,
            blocking_masks={
                "INT_MASK": pa.array([1] * batch.num_rows, type=pa.int64()),
            },
        )
