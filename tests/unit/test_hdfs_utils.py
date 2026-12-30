"""Tests des validations d'identifiants et de chemins HDFS (Mission 010, S-09)."""
from __future__ import annotations

import pytest

from src.ingestion.hdfs_utils import (
    validate_dataset_version,
    validate_hdfs_path,
    validate_run_id,
)


@pytest.mark.parametrize(
    "value",
    ["run_20261229T181713Z_m009_b", "run_cli_test", "a.b-c_1", "run_reprise_01"],
)
def test_validate_run_id_accepts_safe_components(value: str) -> None:
    assert validate_run_id(value) == value


@pytest.mark.parametrize(
    "value",
    ["", "../escape", "a/b", "run id", "run;rm", "-leading", "a" * 129, "a..b", None, 123],
)
def test_validate_run_id_rejects_unsafe_components(value: object) -> None:
    with pytest.raises(ValueError):
        validate_run_id(value)


def test_validate_dataset_version_accepts_current_version() -> None:
    assert validate_dataset_version("yellow_2025_v001") == "yellow_2025_v001"


@pytest.mark.parametrize(
    "value",
    ["", "..", "a/../b", "a b", "a|b", "a$b", "a\x00b", "-leading", "x" * 65, None],
)
def test_validate_dataset_version_rejects_unsafe_components(value: object) -> None:
    with pytest.raises(ValueError):
        validate_dataset_version(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("/data/nyc_mobility", "/data/nyc_mobility"),
        (
            "/data/nyc_mobility/clean/yellow_taxi/year=2025",
            "/data/nyc_mobility/clean/yellow_taxi/year=2025",
        ),
        ("/data/nyc_mobility/", "/data/nyc_mobility"),
        ("/", "/"),
    ],
)
def test_validate_hdfs_path_accepts_safe_paths(value: str, expected: str) -> None:
    assert validate_hdfs_path(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        "data/nyc_mobility",
        "/data/../etc",
        "/data//x",
        "/data/./x",
        "/data/x y",
        "/data/x;y",
        "/data/x$y",
        "/data/x'y",
        None,
    ],
)
def test_validate_hdfs_path_rejects_unsafe_paths(value: object) -> None:
    with pytest.raises(ValueError):
        validate_hdfs_path(value)
