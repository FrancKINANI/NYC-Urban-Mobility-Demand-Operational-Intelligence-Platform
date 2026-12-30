"""Tests des règles de production D-05/D-06/D-14 et du flag doublon."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from src.quality.batches import iter_local_parquet_batches
from src.quality.canonical import harmonize_batch
from src.quality.partition import partition_batch
from src.quality.policy import (
    FLAG_CODES,
    REJECTION_CODES,
    QualityPolicy,
    build_blocking_masks,
    build_flag_masks,
    compute_features,
    compute_row_hash,
    duplicate_mask_for_batch,
    production_clean_schema,
)
from tests.fixtures.build_fixtures import build_variant_c_fixture


def _batches(path: Path, batch_size: int = 5):
    for _, start_row, batch in iter_local_parquet_batches(path, batch_size=batch_size):
        yield harmonize_batch(
            batch,
            source_file=str(path),
            run_id="run_test",
            dataset_version="yellow_taxi_2025_v001",
            start_row_number=start_row,
        )


def test_blocking_rules_expected_month_and_reconciliation(fixture_parquet: Path) -> None:
    policy = QualityPolicy()
    raw = valid = rejected = flagged = 0
    reasons: dict[str, int] = {code: 0 for code in REJECTION_CODES}
    valid_row_numbers: list[int] = []
    quarantine: dict[int, list[str]] = {}
    for batch in _batches(fixture_parquet):
        blocking = build_blocking_masks(batch, policy, expected_month="2025-01")
        flags = build_flag_masks(batch, policy)
        result = partition_batch(batch, blocking_masks=blocking, flag_masks=flags)
        raw += result.raw_rows
        valid += result.valid_rows
        rejected += result.rejected_rows
        flagged += result.flagged_rows
        for code, count in result.reason_counts.items():
            reasons[code] += count
        valid_row_numbers.extend(result.clean.column("source_row_number").to_pylist())
        for row_number, row_reasons in zip(
            result.quarantine.column("source_row_number").to_pylist(),
            result.quarantine.column("quarantine_reasons").to_pylist(),
        ):
            quarantine[row_number] = row_reasons

    assert raw == 12
    assert raw == valid + rejected
    assert valid_row_numbers == [0, 3, 5, 10]
    assert rejected == 8 and flagged <= valid
    assert "MISSING_PICKUP_TIMESTAMP" in quarantine[1]
    assert set(quarantine[2]) == {"DROPOFF_BEFORE_PICKUP", "NEGATIVE_DURATION"}
    assert "PICKUP_OUTSIDE_TARGET_PERIOD" in quarantine[4]  # février dans fichier janvier
    assert "PICKUP_OUTSIDE_TARGET_PERIOD" in quarantine[6]  # pickup 2025-12-31
    for row_number in (7, 8, 9, 11):
        assert quarantine[row_number] == ["PICKUP_OUTSIDE_TARGET_PERIOD"]
    assert reasons["MISSING_PICKUP_TIMESTAMP"] == 1
    assert reasons["DROPOFF_BEFORE_PICKUP"] == 1
    assert reasons["PICKUP_OUTSIDE_TARGET_PERIOD"] == 6


def test_flags_are_non_blocking_and_cover_expected_cases(fixture_parquet: Path) -> None:
    policy = QualityPolicy()
    raw = valid = 0
    flag_counts = {code: 0 for code in FLAG_CODES}
    flags_by_row: dict[int, list[str]] = {}
    for batch in _batches(fixture_parquet):
        blocking = build_blocking_masks(batch, policy, expected_month=None)
        flags = build_flag_masks(batch, policy)
        result = partition_batch(batch, blocking_masks=blocking, flag_masks=flags)
        raw += result.raw_rows
        valid += result.valid_rows
        for code, count in result.flag_counts.items():
            flag_counts[code] += count
        clean = result.clean
        for row_number, row_flags in zip(
            clean.column("source_row_number").to_pylist(),
            clean.column("quality_flags").to_pylist(),
        ):
            flags_by_row[row_number] = row_flags

    assert raw == 12
    assert valid == 10  # seuls pickup NULL (1) et dropoff < pickup (2) sont rejetés sans filtre mensuel
    assert signed(flags_by_row[3]) == ["OUTSIDE_NYC_265", "UNKNOWN_ZONE_264", "ZERO_DURATION"]
    assert signed(flags_by_row[5]) == ["NEGATIVE_AMOUNT", "NULL_VALUE", "OUTSIDE_NYC_265"]
    assert signed(flags_by_row[10]) == ["NEGATIVE_AMOUNT", "UNKNOWN_ZONE_264"]
    assert flags_by_row[0] == []
    assert flag_counts["ZERO_DURATION"] == 1
    assert flag_counts["ZERO_DISTANCE"] == 0  # seul cas fixture (ligne 1) est rejeté
    assert flag_counts["NEGATIVE_AMOUNT"] == 2
    assert flag_counts["NULL_VALUE"] == 2
    assert flag_counts["UNKNOWN_ZONE_264"] == 2
    assert flag_counts["OUTSIDE_NYC_265"] == 2
    assert flag_counts["EXTREME_DURATION"] == 0
    assert flag_counts["EXTREME_DISTANCE"] == 0
    assert flag_counts["DUPLICATE_CANDIDATE"] == 0


def signed(codes: list[str]) -> list[str]:
    return sorted(codes)


def test_features_are_computed_outside_staging(fixture_parquet: Path) -> None:
    batch = next(_batches(fixture_parquet))
    features = compute_features(batch)
    row0 = {name: col[0].as_py() for name, col in features.items()}
    assert row0["duration_minutes"] == 15.0
    assert row0["estimated_speed_mph"] == 10.0
    assert row0["pickup_hour"] == dt.datetime(2025, 1, 1, 8, 0, 0)
    assert row0["pickup_date"] == dt.date(2025, 1, 1)
    assert row0["pickup_dow"] == 2  # mercredi, convention 0=lundi
    assert row0["pickup_month"] == 1
    # Ligne 4 : pickup février.
    assert features["pickup_month"][4].as_py() == 2
    # Ligne 3 : durée nulle -> vitesse non définie.
    assert features["duration_minutes"][3].as_py() == 0.0
    assert features["estimated_speed_mph"][3].as_py() is None
    # Ligne 1 : pickup NULL -> features temporelles NULL.
    assert features["pickup_hour"][1].as_py() is None
    assert features["duration_minutes"][1].as_py() is None
    # La sortie clean de production a 25 + 6 + 2 = 33 colonnes.
    assert len(production_clean_schema()) == 33


def test_duplicate_hash_flags_all_members_without_suppression(fixture_parquet: Path) -> None:
    policy = QualityPolicy()
    batches = list(_batches(fixture_parquet, batch_size=12))
    batch = batches[0]
    # Duplique exactement la ligne 0 en fin de lot (le hash ne dépend pas de la provenance).
    dup = pa.Table.from_batches([batch, batch.slice(0, 1)]).combine_chunks().to_batches()[0]
    h1, h2 = compute_row_hash(dup)
    keys = {(int(h1[0]), int(h2[0]))}
    mask = duplicate_mask_for_batch(h1, h2, keys)
    assert mask.to_pylist() == [True] + [False] * 11 + [True]
    # Le hash ignore les champs de provenance (source_row_number, run_id, etc.).
    h1b, h2b = compute_row_hash(batch)
    assert int(h1b[0]) == int(h1[0])
    assert int(h2b[0]) == int(h2[0])
    # Les deux occurrences restent dans clean, avec le flag seulement (aucune suppression).
    blocking = build_blocking_masks(dup, policy, expected_month=None)
    flags = build_flag_masks(dup, policy, duplicate_mask=mask)
    result = partition_batch(dup, blocking_masks=blocking, flag_masks=flags)
    assert result.raw_rows == 13
    assert result.valid_rows + result.rejected_rows == 13
    assert result.flag_counts["DUPLICATE_CANDIDATE"] == 2
    assert result.clean.num_rows == 11  # 10 valides + 1 ligne dupliquée (la ligne 1 rejetée reste rejetée)


def test_local_production_preparation_end_to_end(tmp_path: Path) -> None:
    from src.quality.prepare_production import build_parser, run

    input_dir = tmp_path / "in"
    build_variant_c_fixture(input_dir / "yellow_tripdata_2025-01.parquet")
    output = tmp_path / "out"
    manifest_path = tmp_path / "manifest.json"
    args = build_parser().parse_args(
        [
            "--input-dir",
            str(input_dir),
            "--local-output",
            str(output),
            "--workdir",
            str(tmp_path / "work"),
            "--manifest-local-out",
            str(manifest_path),
            "--expected-total-rows",
            "12",
            "--batch-size",
            "5",
            "--run-id",
            "run_test_prod",
        ]
    )
    manifest = run(args)
    assert manifest["status"] == "SUCCEEDED"
    assert manifest["counts"]["raw_rows"] == 12
    assert manifest["counts"]["valid_rows"] == 4
    assert manifest["counts"]["rejected_rows"] == 8
    assert manifest["counts"]["raw_rows"] == (
        manifest["counts"]["valid_rows"] + manifest["counts"]["rejected_rows"]
    )
    assert manifest["reconciliation"]["raw_rows_eq_valid_plus_rejected"] is True
    assert manifest_path.exists()
    # Les trois fichiers publiés localement existent avec les bons comptages et schémas.
    # ParquetFile lit le fichier isolé (sans inférer year=/month= depuis le chemin).
    clean = pq.ParquetFile(
        output / "clean/yellow_taxi/year=2025/month=01/yellow_tripdata_2025-01.clean.parquet"
    ).read()
    quarantine = pq.ParquetFile(
        output / "quarantine/yellow_taxi/year=2025/month=01/yellow_tripdata_2025-01.quarantine.parquet"
    ).read()
    staging = pq.ParquetFile(
        output / "staging/yellow_taxi/year=2025/month=01/yellow_tripdata_2025-01.staging.parquet"
    ).read()
    assert staging.num_rows == 12
    assert clean.num_rows == 4
    assert quarantine.num_rows == 8
    assert clean.schema.equals(production_clean_schema())
    assert "quarantine_reasons" in quarantine.schema.names
    assert "quality_flags" in clean.schema.names
    assert clean.schema.names.index("pickup_hour") > clean.schema.names.index("dataset_version")


def _run_local_prep(tmp_path: Path, input_dir: Path, output: Path, *extra: str):
    from src.quality.prepare_production import build_parser, run

    args = build_parser().parse_args(
        [
            "--input-dir", str(input_dir),
            "--local-output", str(output),
            "--workdir", str(tmp_path / "work"),
            "--expected-total-rows", "12",
            "--batch-size", "5",
            "--run-id", "run_test_prod_guard",
            *extra,
        ]
    )
    return run(args)


def test_local_preparation_refuses_existing_output_without_overwrite(tmp_path: Path) -> None:
    import pytest

    from src.quality.prepare_production import PreparationError

    input_dir = tmp_path / "in"
    build_variant_c_fixture(input_dir / "yellow_tripdata_2025-01.parquet")
    output = tmp_path / "out"
    output.mkdir()
    sentinel = output / "sentinel.txt"
    sentinel.write_text("keep", encoding="utf-8")
    with pytest.raises(PreparationError, match="existant non vide"):
        _run_local_prep(tmp_path, input_dir, output)
    assert sentinel.exists()
    manifest = _run_local_prep(tmp_path, input_dir, output, "--overwrite-local-output")
    assert manifest["status"] == "SUCCEEDED"
    assert not sentinel.exists()


def test_local_preparation_rejects_unknown_or_duplicate_month(tmp_path: Path) -> None:
    import pytest

    from src.quality.prepare_production import PreparationError

    input_dir = tmp_path / "in"
    input_dir.mkdir()
    build_variant_c_fixture(input_dir / "other.parquet")
    with pytest.raises(PreparationError, match="sans mois"):
        _run_local_prep(tmp_path, input_dir, tmp_path / "out_unknown")

    dup_dir = tmp_path / "dup"
    build_variant_c_fixture(dup_dir / "a" / "yellow_tripdata_2025-01.parquet")
    build_variant_c_fixture(dup_dir / "b" / "yellow_tripdata_2025-01.parquet")
    with pytest.raises(PreparationError, match="même mois"):
        _run_local_prep(tmp_path, dup_dir, tmp_path / "out_dup")


def test_local_preparation_early_failure_does_not_mask_error(tmp_path: Path) -> None:
    import pytest

    from src.quality.prepare_production import PreparationError

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(PreparationError, match="Aucun Parquet"):
        _run_local_prep(tmp_path, empty, tmp_path / "out_empty")
