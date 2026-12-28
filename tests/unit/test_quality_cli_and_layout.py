from __future__ import annotations

import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from src.quality.hdfs_layout import SUBDIRS, ensure_layout, layout_paths
from src.quality.prepare_batches import main as prepare_main


def test_prepare_batches_cli_bounded_sample_with_output(
    fixture_parquet: Path, tmp_path: Path, capsys
) -> None:
    out_dir = tmp_path / "out"
    json_out = tmp_path / "metrics.json"
    code = prepare_main(
        [
            "--input-file",
            str(fixture_parquet),
            "--batch-size",
            "5",
            "--max-rows",
            "8",
            "--output-dir",
            str(out_dir),
            "--run-id",
            "run_cli_test",
            "--json-out",
            str(json_out),
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["status"] == "SUCCEEDED"
    assert payload["scope"] == "bounded_batch_sample"
    assert payload["production_B_run"] is False
    assert payload["counts"]["raw_rows_read"] == 8
    assert payload["counts"]["staged_rows_written"] == 8
    assert payload["counts"]["batches"] == 2  # lots 5 + 3 (tronqué par --max-rows)
    assert payload["counts"]["valid_rows"] is None
    assert payload["counts"]["rejected_rows"] is None
    assert payload["counts"]["reconciliation_raw_eq_staged"] is True
    assert payload["profile"]["rows"] == 8
    outputs = list(out_dir.glob("*.parquet"))
    assert len(outputs) == 1
    assert pq.ParquetFile(outputs[0]).metadata.num_rows == 8
    assert payload["metrics"]["output_bytes"] == outputs[0].stat().st_size


def test_prepare_batches_cli_directory_full_fixture(
    fixture_dir: Path, tmp_path: Path, capsys
) -> None:
    code = prepare_main(
        [
            "--input-dir",
            str(fixture_dir),
            "--batch-size",
            "7",
            "--run-id",
            "run_cli_dir_test",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "SUCCEEDED"
    assert payload["parameters"]["max_rows"] is None
    assert payload["counts"]["raw_rows_read"] == 24
    assert payload["counts"]["staged_rows_written"] == 24
    assert len(payload["counts"]["files"]) == 2
    assert payload["counts"]["reconciliation_raw_eq_staged"] is True


def test_prepare_batches_cli_requires_max_rows_for_hdfs(capsys) -> None:
    code = prepare_main(["--hdfs-path", "/data/nyc_mobility/raw/x.parquet"])
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "FAILED"
    assert "max-rows" in payload["error"]


class _FakeHdfsClient:
    def __init__(self) -> None:
        self.mkdir_calls: list[list[str]] = []
        self.status_calls: list[str] = []

    def hdfs(self, args: list[str]) -> None:
        self.mkdir_calls.append(args)

    def status(self, path: str) -> dict[str, str]:
        self.status_calls.append(path)
        return {"type": "DIRECTORY"}


def test_ensure_layout_creates_all_dirs_in_one_command() -> None:
    client = _FakeHdfsClient()
    result = ensure_layout(client=client, hdfs_root="/data/nyc_mobility")
    expected = layout_paths("/data/nyc_mobility")
    assert expected == [f"/data/nyc_mobility/{sub}" for sub in SUBDIRS]
    assert len(expected) == 5
    assert client.mkdir_calls == [["-mkdir", "-p", *expected]]
    assert client.status_calls == expected
    assert result["status"] == "SUCCEEDED"
    assert [item["path"] for item in result["directories"]] == expected
    assert all(item["type"] == "DIRECTORY" for item in result["directories"])


def test_ensure_layout_rejects_non_directory() -> None:
    class _BadStatusClient(_FakeHdfsClient):
        def status(self, path: str) -> dict[str, str]:
            return {"type": "FILE"}

    with pytest.raises(Exception, match="pas un répertoire"):
        ensure_layout(client=_BadStatusClient())
