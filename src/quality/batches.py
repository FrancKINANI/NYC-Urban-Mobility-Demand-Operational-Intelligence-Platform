"""Lecture/écriture Parquet par lots bornés (local et HDFS via téléchargement fichier).

Règle mémoire : un seul lot Arrow est matérialisé à la fois ; aucun fichier complet
n'est chargé en RAM. Côté HDFS, le fichier Parquet est téléchargé sur disque local
(56–74 MiB pour un mois 2025), lu par lots, puis supprimé.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import pyarrow as pa
import pyarrow.parquet as pq

from src.ingestion.hdfs_utils import HdfsClient


def iter_local_parquet_batches(
    path: Path,
    *,
    batch_size: int,
    columns: list[str] | None = None,
) -> Iterator[tuple[int, int, pa.RecordBatch]]:
    """Itère sur un Parquet local par lots de taille bornée.

    Retourne `(batch_index, start_row_number, batch)`, où `start_row_number` est
    l'index physique base 0 de la première ligne du lot dans le fichier.
    """
    if batch_size <= 0:
        raise ValueError(f"batch_size doit être > 0 (reçu {batch_size})")
    path = Path(path)
    parquet_file = pq.ParquetFile(path)
    row_start = 0
    for batch_index, batch in enumerate(
        parquet_file.iter_batches(batch_size=batch_size, columns=columns, use_threads=False)
    ):
        yield batch_index, row_start, batch
        row_start += batch.num_rows


@dataclass(frozen=True)
class HdfsDownloadInfo:
    hdfs_path: str
    local_path: Path
    size_bytes: int
    download_seconds: float


@contextmanager
def downloaded_hdfs_parquet(
    hdfs_path: str,
    *,
    workdir: Path,
    client: HdfsClient | None = None,
) -> Iterator[HdfsDownloadInfo]:
    """Télécharge un Parquet HDFS vers un fichier temporaire local et le supprime à la sortie.

    Le téléchargement passe par l'adaptateur existant `HdfsClient` (docker cp + hdfs dfs -get)
    sans nouvelle dépendance HDFS native. Le fichier local est supprimé même en cas d'erreur.
    """
    client = client or HdfsClient()
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    filename = Path(hdfs_path).name
    if not filename:
        raise ValueError(f"Chemin HDFS invalide : {hdfs_path!r}")
    local_path = workdir / filename
    timings = client.download_to_host(hdfs_path, local_path)
    download_seconds = float(timings.get("hdfs_get_seconds", 0.0)) + float(
        timings.get("docker_cp_seconds", 0.0)
    )
    try:
        size_bytes = local_path.stat().st_size
        yield HdfsDownloadInfo(
            hdfs_path=hdfs_path,
            local_path=local_path,
            size_bytes=size_bytes,
            download_seconds=download_seconds,
        )
    finally:
        if local_path.exists():
            local_path.unlink()


class BoundedParquetWriter:
    """Écrit des lots dans un Parquet local au fil de l'eau (un lot à la fois)."""

    def __init__(self, path: Path, schema: pa.Schema, *, compression: str = "zstd") -> None:
        self.path = Path(path)
        self.schema = schema
        self.compression = compression
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._writer = pq.ParquetWriter(self.path, schema, compression=compression)
        self.rows_written = 0
        self.batches_written = 0
        self._closed = False

    def write_batch(self, batch: pa.RecordBatch) -> None:
        if self._closed:
            raise RuntimeError("Writer déjà fermé")
        if batch.schema != self.schema:
            raise ValueError("Schéma du lot incompatible avec le writer")
        self._writer.write_batch(batch)
        self.rows_written += batch.num_rows
        self.batches_written += 1

    def close(self) -> None:
        if not self._closed:
            self._writer.close()
            self._closed = True

    def __enter__(self) -> "BoundedParquetWriter":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
