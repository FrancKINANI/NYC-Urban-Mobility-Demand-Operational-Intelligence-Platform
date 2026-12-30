"""Tests d'intégration HDFS contre le cluster Lab B réel (master + 2 workers).

Exécution opt-in uniquement, pour ne jamais écrire dans HDFS par accident :

    NYC_RUN_INTEGRATION=1 \\
    NYC_HDFS_CONTAINER=nyc-mobility-lab-master \\
    NYC_WEBHDFS_URL=http://127.0.0.1:19870/webhdfs/v1 \\
    .venv/bin/python -m pytest tests/integration -q -m integration

Les tests créent un répertoire isolé `/tmp/nyc-mobility-it-<uuid>` puis le
suppriment systématiquement ; aucune donnée du pipeline n'est lue, modifiée ou
supprimée. Si NYC_RUN_INTEGRATION n'est pas `1`, le module est ignoré.
"""
from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path

import pytest

from src.ingestion.hdfs_utils import HdfsClient, HdfsError
from src.quality.hdfs_layout import ensure_layout, layout_paths

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("NYC_RUN_INTEGRATION") != "1",
        reason="Tests d'intégration HDFS désactivés (définir NYC_RUN_INTEGRATION=1 avec le Lab B actif)",
    ),
]


@pytest.fixture(scope="module")
def client() -> HdfsClient:
    hdfs_client = HdfsClient(
        container=os.environ.get("NYC_HDFS_CONTAINER", "nyc-mobility-lab-master"),
        webhdfs_url=os.environ.get(
            "NYC_WEBHDFS_URL", "http://127.0.0.1:19870/webhdfs/v1"
        ),
        timeout=120,
    )
    # Échoue franchement si le cluster n'est pas joignable (pas de skip silencieux).
    root_status = hdfs_client.status("/")
    assert root_status.get("type") == "DIRECTORY"
    return hdfs_client


@pytest.fixture()
def temp_root(client: HdfsClient):
    root = f"/tmp/nyc-mobility-it-{uuid.uuid4().hex[:12]}"
    client.hdfs_mkdir(root)
    try:
        yield root
    finally:
        if client.exists(root):
            client.hdfs_rm_r(root)


def test_layout_is_created_idempotently_in_isolated_root(client: HdfsClient, temp_root: str) -> None:
    first = ensure_layout(client=client, hdfs_root=temp_root)
    second = ensure_layout(client=client, hdfs_root=temp_root)
    expected = layout_paths(temp_root)
    assert first["status"] == second["status"] == "SUCCEEDED"
    assert [entry["path"] for entry in first["directories"]] == expected
    assert all(entry["type"] == "DIRECTORY" for entry in second["directories"])
    for path in expected:
        status = client.status(path)
        assert status["type"] == "DIRECTORY"
    assert client.list_recursive(temp_root)


def test_upload_download_roundtrip_preserves_bytes_and_metadata(
    client: HdfsClient, temp_root: str, tmp_path: Path
) -> None:
    source = tmp_path / "payload.txt"
    payload = ("ligne-1\nligne-2 avec accents éàü\n" * 200).encode("utf-8")
    source.write_bytes(payload)
    expected_sha = hashlib.sha256(payload).hexdigest()

    hdfs_file = f"{temp_root}/payload.txt"
    timings = client.upload_from_host(source, hdfs_file)
    assert timings["hdfs_put_seconds"] >= 0
    assert client.exists(hdfs_file)
    status = client.status(hdfs_file)
    assert status["type"] == "FILE"
    assert status["length"] == len(payload)
    assert hdfs_file in client.list_recursive(temp_root)

    restored = tmp_path / "restored.txt"
    client.download_to_host(hdfs_file, restored)
    assert hashlib.sha256(restored.read_bytes()).hexdigest() == expected_sha
    assert client.read_text(hdfs_file).encode("utf-8") == payload


def test_upload_refuses_overwrite_existing_file(
    client: HdfsClient, temp_root: str, tmp_path: Path
) -> None:
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    first.write_text("version-1\n", encoding="utf-8")
    second.write_text("version-2\n", encoding="utf-8")
    hdfs_file = f"{temp_root}/existing.txt"
    client.upload_from_host(first, hdfs_file)
    with pytest.raises(HdfsError):
        client.upload_from_host(second, hdfs_file)
    assert client.read_text(hdfs_file) == "version-1\n"


def test_missing_path_status_and_delete_are_consistent(
    client: HdfsClient, temp_root: str, tmp_path: Path
) -> None:
    missing = f"{temp_root}/does-not-exist"
    assert client.exists(missing) is False
    with pytest.raises(FileNotFoundError):
        client.status(missing)
    assert client.list_recursive(missing) == []

    folder = f"{temp_root}/nested/dir"
    client.hdfs_mkdir(folder)
    source = tmp_path / "nested.txt"
    source.write_text("nested\n", encoding="utf-8")
    client.upload_from_host(source, f"{folder}/nested.txt")
    assert client.exists(f"{folder}/nested.txt")
    client.hdfs_rm_r(f"{temp_root}/nested")
    assert client.exists(folder) is False
    assert client.exists(f"{folder}/nested.txt") is False


def test_hdfs_df_bytes_reports_coherent_cluster_capacity(client: HdfsClient) -> None:
    df = client.hdfs_df_bytes()
    assert set(df) == {"size_bytes", "used_bytes", "available_bytes"}
    assert df["size_bytes"] > 0
    assert df["used_bytes"] > 0
    assert df["available_bytes"] >= 0
    assert df["used_bytes"] + df["available_bytes"] <= df["size_bytes"]
