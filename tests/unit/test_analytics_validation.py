"""Tests ciblés validation/réconciliation analytique (Mission 009)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.analytics.run_analytics import parse_counters, parse_job_ids
from src.analytics.validate_outputs import (
    LocalFileSource,
    ValidationError,
    recompute_sample_from_clean,
    validate_aggregates,
)


def _write_jsonl(path: Path, docs: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(d) for d in docs) + "\n", encoding="utf-8")


def _base_docs() -> tuple[list[dict], list[dict], list[dict]]:
    hour = "2025-01-01T08:00:00"
    demand = [
        {"dataset_version": "v001", "run_id": "r1", "hour_start": hour,
         "timezone": "America/New_York", "pickup_location_id": 132, "pickup_count": 1},
        {"dataset_version": "v001", "run_id": "r1", "hour_start": hour,
         "timezone": "America/New_York", "pickup_location_id": 161, "pickup_count": 2},
    ]
    performance = [
        {"dataset_version": "v001", "run_id": "r1", "hour_start": hour,
         "timezone": "America/New_York", "pickup_location_id": 132, "trip_count": 1,
         "sum_duration_min": 0.0, "mean_duration_min": 0.0, "median_duration_min": None,
         "sum_distance_mi": 0.5, "mean_distance_mi": 0.5, "speed_valid_count": 0,
         "sum_speed_mph": 0.0, "mean_speed_mph": None, "flagged_count": 0},
        {"dataset_version": "v001", "run_id": "r1", "hour_start": hour,
         "timezone": "America/New_York", "pickup_location_id": 161, "trip_count": 2,
         "sum_duration_min": 30.0, "mean_duration_min": 15.0, "median_duration_min": None,
         "sum_distance_mi": 5.0, "mean_distance_mi": 2.5, "speed_valid_count": 2,
         "sum_speed_mph": 20.0, "mean_speed_mph": 10.0, "flagged_count": 1},
    ]
    od = [
        {"dataset_version": "v001", "run_id": "r1", "period_start": "2025-01-01T00:00:00",
         "period_grain": "day", "timezone": "America/New_York",
         "pickup_location_id": 132, "dropoff_location_id": 161, "trip_count": 1},
        {"dataset_version": "v001", "run_id": "r1", "period_start": "2025-01-01T00:00:00",
         "period_grain": "day", "timezone": "America/New_York",
         "pickup_location_id": 161, "dropoff_location_id": 236, "trip_count": 2},
    ]
    return demand, performance, od


def _make_tree(tmp_path: Path, demand, performance, od) -> tuple[Path, Path]:
    job_a = tmp_path / "job_a"
    job_b = tmp_path / "job_b"
    _write_jsonl(job_a / "demand_hourly_zone" / "part-r-00000", demand)
    _write_jsonl(job_a / "performance_hourly_zone" / "part-r-00000", performance)
    (job_a / "_SUCCESS").write_text("")
    _write_jsonl(job_b / "od_flows" / "part-r-00000", od)
    (job_b / "_SUCCESS").write_text("")
    return job_a, job_b


def test_validate_aggregates_success_and_reconciliation(tmp_path: Path) -> None:
    demand, performance, od = _base_docs()
    job_a, job_b = _make_tree(tmp_path, demand, performance, od)
    report, collected = validate_aggregates(
        LocalFileSource(), str(job_a), str(job_b),
        run_id="r1", dataset_version="v001",
        expected_valid_rows=3, expected_flagged_rows=1,
        sample_months=["2025-01"],
        sample_od_days=["2025-01-01"],
    )
    assert report.status == "SUCCEEDED"
    assert report.reconciliation["sum_demand_pickup_count_eq_valid_rows"] is True
    assert report.reconciliation["sum_flagged_count_eq_flagged_valid_rows"] is True
    assert len(collected["demand"]) == 2
    assert len(collected["od"]) == 2


def _write_two_partition_tree(tmp_path: Path) -> tuple[Path, Path]:
    demand, performance, od = _base_docs()
    job_a = tmp_path / "job_a"
    job_b = tmp_path / "job_b"
    # Chaque partition est triée localement mais les plages se recouvrent
    # (comportement HashPartitioner) ; les clés restent disjointes.
    _write_jsonl(job_a / "demand_hourly_zone" / "part-r-00000", [demand[1]])
    _write_jsonl(job_a / "demand_hourly_zone" / "part-r-00001", [demand[0]])
    _write_jsonl(job_a / "performance_hourly_zone" / "part-r-00000", [performance[1]])
    _write_jsonl(job_a / "performance_hourly_zone" / "part-r-00001", [performance[0]])
    (job_a / "_SUCCESS").write_text("")
    _write_jsonl(job_b / "od_flows" / "part-r-00000", [od[1]])
    _write_jsonl(job_b / "od_flows" / "part-r-00001", [od[0]])
    (job_b / "_SUCCESS").write_text("")
    return job_a, job_b


def test_validate_aggregates_accepts_disjoint_keys_across_partitions(tmp_path: Path) -> None:
    job_a, job_b = _write_two_partition_tree(tmp_path)
    report, collected = validate_aggregates(
        LocalFileSource(), str(job_a), str(job_b),
        run_id="r1", dataset_version="v001", expected_valid_rows=3,
        expected_flagged_rows=1, sample_months=["2025-01"], sample_od_days=["2025-01-01"],
    )
    assert report.status == "SUCCEEDED"
    assert report.collections["job_a"]["demand_keys"] == 2
    assert report.collections["job_b"]["od_keys"] == 2
    assert len(collected["demand"]) == 2
    assert len(collected["od"]) == 2


def test_validate_aggregates_rejects_duplicate_job_a_key_across_partitions(tmp_path: Path) -> None:
    demand, performance, od = _base_docs()
    job_a = tmp_path / "job_a"
    job_b = tmp_path / "job_b"
    _write_jsonl(job_a / "demand_hourly_zone" / "part-r-00000", demand)
    _write_jsonl(job_a / "demand_hourly_zone" / "part-r-00001", [demand[0]])
    _write_jsonl(job_a / "performance_hourly_zone" / "part-r-00000", performance)
    _write_jsonl(job_a / "performance_hourly_zone" / "part-r-00001", [performance[0]])
    (job_a / "_SUCCESS").write_text("")
    _write_jsonl(job_b / "od_flows" / "part-r-00000", od)
    (job_b / "_SUCCESS").write_text("")
    with pytest.raises(ValidationError, match="dupliquée"):
        validate_aggregates(
            LocalFileSource(), str(job_a), str(job_b),
            run_id="r1", dataset_version="v001", expected_valid_rows=4,
        )


def test_validate_aggregates_rejects_duplicate_od_key_across_partitions(tmp_path: Path) -> None:
    demand, performance, od = _base_docs()
    job_a, job_b = _make_tree(tmp_path, demand, performance, od)
    _write_jsonl(job_b / "od_flows" / "part-r-00001", [od[0]])
    with pytest.raises(ValidationError, match="dupliquée"):
        validate_aggregates(
            LocalFileSource(), str(job_a), str(job_b),
            run_id="r1", dataset_version="v001", expected_valid_rows=3,
        )


def test_validate_aggregates_rejects_count_mismatch(tmp_path: Path) -> None:
    demand, performance, od = _base_docs()
    od[1]["trip_count"] = 1
    job_a, job_b = _make_tree(tmp_path, demand, performance, od)
    with pytest.raises(ValidationError):
        validate_aggregates(
            LocalFileSource(), str(job_a), str(job_b),
            run_id="r1", dataset_version="v001", expected_valid_rows=3,
        )


def test_validate_aggregates_rejects_invalid_mean_speed(tmp_path: Path) -> None:
    demand, performance, od = _base_docs()
    performance[0]["mean_speed_mph"] = 5.0  # doit être null si speed_valid_count=0
    job_a, job_b = _make_tree(tmp_path, demand, performance, od)
    with pytest.raises(ValidationError):
        validate_aggregates(
            LocalFileSource(), str(job_a), str(job_b),
            run_id="r1", dataset_version="v001", expected_valid_rows=3,
        )


def test_recompute_sample_from_clean(tmp_path: Path) -> None:
    clean_dir = tmp_path / "month=01"
    clean_dir.mkdir(parents=True)
    table = pa.table({
        "pickup_datetime": pa.array(
            [datetime(2025, 1, 1, 8, 0), datetime(2025, 1, 1, 8, 30)], type=pa.timestamp("us")
        ),
        "pickup_location_id": pa.array([161, 161], type=pa.int32()),
        "dropoff_location_id": pa.array([236, 132], type=pa.int32()),
        "duration_minutes": pa.array([10.0, 20.0], type=pa.float64()),
        "trip_distance_mi": pa.array([2.0, 4.0], type=pa.float64()),
        "estimated_speed_mph": pa.array([12.0, 12.0], type=pa.float64()),
        "quality_flags": pa.array([[], ["ZERO_DISTANCE"]], type=pa.list_(pa.string())),
        "is_valid": pa.array([True, True], type=pa.bool_()),
    })
    pq.write_table(table, clean_dir / "clean.parquet")
    collected = {
        "months": {"2025-01"},
        "od_days": {"2025-01-01"},
        "demand": {("2025-01-01T08:00:00", 161): 2},
        "performance": {
            ("2025-01-01T08:00:00", 161): {
                "trip_count": 2, "sum_duration_min": 30.0, "mean_duration_min": 15.0,
                "median_duration_min": None, "sum_distance_mi": 6.0,
                "mean_distance_mi": 3.0, "speed_valid_count": 2,
                "sum_speed_mph": 24.0, "mean_speed_mph": 12.0, "flagged_count": 1,
            }
        },
        "od": {("2025-01-01T00:00:00", 161, 236): 1,
               ("2025-01-01T00:00:00", 161, 132): 1},
    }
    result = recompute_sample_from_clean(tmp_path, collected)
    assert result["status"] == "SUCCEEDED"
    assert result["checks"]["job_a_sample"]["rows_recomputed"] == 2
    assert result["checks"]["job_b_sample"]["keys_compared"] == 2


def test_parse_counters_and_job_ids() -> None:
    text = (
        "INFO Running job: job_1798566101940_0003\n"
        "INFO Submitted application application_1798566101940_0003\n"
        "\tMap-Reduce Framework\n"
        "\t\tMap input records=10\n"
        "\t\tShuffled Maps =1\n"
        "\tNYC_MOBILITY\n"
        "\t\tROWS_READ=10\n"
        "\t\tKEYS_REDUCED=9\n"
    )
    counters = parse_counters(text)
    assert counters["Map-Reduce Framework"]["Map input records"] == 10
    assert counters["Map-Reduce Framework"]["Shuffled Maps"] == 1
    assert counters["NYC_MOBILITY"]["KEYS_REDUCED"] == 9
    ids = parse_job_ids(text)
    assert ids["application_id"] == "application_1798566101940_0003"
    assert ids["job_id"] == "job_1798566101940_0003"


def test_recompute_sample_rejects_non_finite_distance(tmp_path: Path) -> None:
    clean_dir = tmp_path / "month=01"
    clean_dir.mkdir(parents=True)
    table = pa.table({
        "pickup_datetime": pa.array(
            [datetime(2025, 1, 1, 8, 0), datetime(2025, 1, 1, 8, 30)], type=pa.timestamp("us")
        ),
        "pickup_location_id": pa.array([161, 161], type=pa.int32()),
        "dropoff_location_id": pa.array([236, 132], type=pa.int32()),
        "duration_minutes": pa.array([10.0, 20.0], type=pa.float64()),
        "trip_distance_mi": pa.array([None, 4.0], type=pa.float64()),
        "estimated_speed_mph": pa.array([None, 12.0], type=pa.float64()),
        "quality_flags": pa.array([[], []] , type=pa.list_(pa.string())),
        "is_valid": pa.array([True, True], type=pa.bool_()),
    })
    pq.write_table(table, clean_dir / "clean.parquet")
    collected = {
        "months": {"2025-01"},
        "od_days": set(),
        "demand": {("2025-01-01T08:00:00", 161): 2},
        "performance": {
            ("2025-01-01T08:00:00", 161): {
                "trip_count": 2, "sum_duration_min": 30.0, "mean_duration_min": 15.0,
                "median_duration_min": None, "sum_distance_mi": 4.0,
                "mean_distance_mi": 2.0, "speed_valid_count": 1,
                "sum_speed_mph": 12.0, "mean_speed_mph": 12.0, "flagged_count": 0,
            }
        },
        "od": {},
    }
    with pytest.raises(ValidationError, match="non finie"):
        recompute_sample_from_clean(tmp_path, collected)


def test_recompute_sample_unpartitioned_od_not_double_counted(tmp_path: Path) -> None:
    table = pa.table({
        "pickup_datetime": pa.array(
            [datetime(2025, 1, 1, 8, 0), datetime(2025, 2, 1, 8, 0)], type=pa.timestamp("us")
        ),
        "pickup_location_id": pa.array([161, 161], type=pa.int32()),
        "dropoff_location_id": pa.array([236, 236], type=pa.int32()),
        "is_valid": pa.array([True, True], type=pa.bool_()),
    })
    pq.write_table(table, tmp_path / "unpartitioned.parquet")
    collected = {
        "months": set(),
        "od_days": {"2025-01-01", "2025-02-01"},
        "demand": {},
        "performance": {},
        "od": {
            ("2025-01-01T00:00:00", 161, 236): 1,
            ("2025-02-01T00:00:00", 161, 236): 1,
        },
    }
    result = recompute_sample_from_clean(tmp_path, collected)
    assert result["checks"]["job_b_sample"]["rows_recomputed"] == 2
