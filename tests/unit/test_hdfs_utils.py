"""Tests des validations d'identifiants et de chemins HDFS (Mission 010, S-09)."""
from __future__ import annotations

import pytest

from src.ingestion.hdfs_utils import (
    HdfsError,
    parse_hdfs_df_output,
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


def test_parse_hdfs_df_output_parses_standard_output() -> None:
    # Hadoop 3.5.0 sur Lab B n'affiche pas de colonne Mounted on.
    output = (
        "Filesystem                  Size         Used     Available  Use%\n"
        "hdfs://master:9000  507787608064  10952318976  238422040576    2%\n"
    )
    assert parse_hdfs_df_output(output) == {
        "size_bytes": 507787608064,
        "used_bytes": 10952318976,
        "available_bytes": 238422040576,
    }


def test_parse_hdfs_df_output_accepts_optional_mounted_on_column() -> None:
    output = (
        "Filesystem Size Used Available Use% Mounted on\n"
        "hdfs://localhost:9000 1000000 250000 750000 25% /\n"
    )
    assert parse_hdfs_df_output(output) == {
        "size_bytes": 1000000,
        "used_bytes": 250000,
        "available_bytes": 750000,
    }


def test_parse_hdfs_df_output_ignores_digits_in_filesystem_and_mount_path() -> None:
    output = (
        "Filesystem Size Used Available Use% Mounted on\n"
        "hdfs://node-2025:9000 999 111 888 12% /mount2025/path9\n"
    )
    assert parse_hdfs_df_output(output) == {
        "size_bytes": 999,
        "used_bytes": 111,
        "available_bytes": 888,
    }


def test_parse_hdfs_df_output_rejects_malformed_or_empty_output() -> None:
    for output in ["", "   \n", "Filesystem Size Used Available Use% Mounted on\n",
                   "hdfs://localhost:9000 100 200 300 /\n",
                   "hdfs://localhost:9000 1O0 200 300 10% /\n"]:
        with pytest.raises(HdfsError):
            parse_hdfs_df_output(output)
