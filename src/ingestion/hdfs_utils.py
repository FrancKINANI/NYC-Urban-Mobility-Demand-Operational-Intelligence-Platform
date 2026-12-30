"""Adaptateur étroit Docker CLI + WebHDFS pour l'ingestion Mission 004.

Transferts en masse : `docker cp` puis `hdfs dfs -put` (ou `-get`) exécutés via
le conteneur Hadoop existant. Métadonnées : WebHDFS sur le NameNode (loopback).
Aucune écriture directe depuis Python dans HDFS, aucun chargement de fichier
complet en mémoire.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any


class HdfsError(RuntimeError):
    pass


_SAFE_COMPONENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_HDFS_PATH_RE = re.compile(r"^/[A-Za-z0-9_./=-]*$")
_DF_LINE_RE = re.compile(r"^\S+\s+(\d+)\s+(\d+)\s+(\d+)\s+\d+%(?:\s+.*)?$")


def parse_hdfs_df_output(output: str) -> dict[str, int]:
    """Parse la dernière ligne de `hdfs dfs -df` (octets) sans confondre les
    chiffres du filesystem ou du point de montage avec les volumes."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if not lines:
        raise HdfsError(f"Sortie hdfs dfs -df vide : {output!r}")
    match = _DF_LINE_RE.match(lines[-1])
    if not match:
        raise HdfsError(f"Impossible de lire hdfs dfs -df : {lines[-1]!r}")
    size, used, available = match.groups()[:3]
    return {
        "size_bytes": int(size),
        "used_bytes": int(used),
        "available_bytes": int(available),
    }


def _validate_component(value: object, label: str, max_len: int) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > max_len
        or ".." in value
        or not _SAFE_COMPONENT_RE.fullmatch(value)
    ):
        raise ValueError(
            f"{label} invalide : {value!r} (1–{max_len} caractères [A-Za-z0-9_.-], sans '..')"
        )
    return value


def validate_run_id(value: object, label: str = "run_id") -> str:
    """Valide un identifiant de run destiné à un chemin HDFS ou un manifeste."""
    return _validate_component(value, label, 128)


def validate_dataset_version(value: object, label: str = "dataset_version") -> str:
    """Valide une version de dataset destinée à un chemin HDFS ou un manifeste."""
    return _validate_component(value, label, 64)


def validate_hdfs_path(value: object, label: str = "hdfs_root") -> str:
    """Valide un chemin HDFS absolu (pas de traversée, de double slash ou d'espace)."""
    if not isinstance(value, str) or not value.startswith("/"):
        raise ValueError(f"{label} invalide : {value!r} (chemin HDFS absolu attendu)")
    normalized = value.rstrip("/") or "/"
    if (
        not _HDFS_PATH_RE.fullmatch(normalized)
        or "//" in normalized
        or any(segment in (".", "..") for segment in normalized.split("/"))
    ):
        raise ValueError(f"{label} invalide : {value!r} (caractères ou segments de chemin interdits)")
    return normalized


def run_cmd(cmd: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    return proc


class HdfsClient:
    def __init__(
        self,
        container: str | None = None,
        user: str = "ubuntu",
        webhdfs_url: str | None = None,
        docker_bin: str = "docker",
        timeout: int = 900,
    ) -> None:
        # Défauts dev inchangés ; Lab B (permanent) se sélectionne par variables
        # d'environnement sans dupliquer l'adaptateur :
        # NYC_HDFS_CONTAINER=nyc-mobility-lab-master
        # NYC_WEBHDFS_URL=http://127.0.0.1:19870/webhdfs/v1
        self.container = container or os.environ.get("NYC_HDFS_CONTAINER", "nyc-mobility-hadoop")
        self.user = user
        self.webhdfs_url = (
            webhdfs_url
            or os.environ.get("NYC_WEBHDFS_URL", "http://127.0.0.1:9870/webhdfs/v1")
        ).rstrip("/")
        self.docker_bin = docker_bin
        self.timeout = timeout

    # --- Docker CLI -----------------------------------------------------
    def docker_exec(self, args: list[str], timeout: int | None = None) -> subprocess.CompletedProcess[str]:
        cmd = [self.docker_bin, "exec", "-u", self.user, self.container, *args]
        proc = run_cmd(cmd, timeout=timeout or self.timeout)
        if proc.returncode != 0:
            raise HdfsError(f"Commande conteneur échouée : {' '.join(cmd)}\n{proc.stderr.strip()}")
        return proc

    def docker_cp_to_container(self, host_path: Path, container_path: str) -> float:
        start = time.perf_counter()
        cmd = [self.docker_bin, "cp", str(host_path), f"{self.container}:{container_path}"]
        proc = run_cmd(cmd, timeout=self.timeout)
        if proc.returncode != 0:
            raise HdfsError(f"docker cp échoué : {proc.stderr.strip()}")
        return time.perf_counter() - start

    def docker_cp_from_container(self, container_path: str, host_path: Path) -> float:
        start = time.perf_counter()
        host_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [self.docker_bin, "cp", f"{self.container}:{container_path}", str(host_path)]
        proc = run_cmd(cmd, timeout=self.timeout)
        if proc.returncode != 0:
            raise HdfsError(f"docker cp échoué : {proc.stderr.strip()}")
        return time.perf_counter() - start

    # --- CLI hdfs dfs ---------------------------------------------------
    def hdfs(self, args: list[str], timeout: int | None = None) -> subprocess.CompletedProcess[str]:
        cmd = [
            self.docker_bin, "exec", "-u", self.user, self.container,
            "hdfs", "dfs", *args,
        ]
        proc = run_cmd(cmd, timeout=timeout or self.timeout)
        if proc.returncode != 0:
            raise HdfsError(f"hdfs dfs {' '.join(args)} échoué :\n{proc.stderr.strip()}")
        return proc

    def hdfs_mkdir(self, path: str) -> None:
        self.hdfs(["-mkdir", "-p", path])

    def hdfs_put_no_overwrite(self, container_path: str, hdfs_path: str) -> float:
        start = time.perf_counter()
        self.hdfs(["-put", container_path, hdfs_path])
        return time.perf_counter() - start

    def hdfs_mv(self, src: str, dst: str) -> float:
        start = time.perf_counter()
        self.hdfs(["-mv", src, dst])
        return time.perf_counter() - start

    def hdfs_rm(self, path: str) -> None:
        self.hdfs(["-rm", "-f", path])

    def hdfs_rm_r(self, path: str) -> None:
        self.hdfs(["-rm", "-r", "-f", path])

    def hdfs_df_bytes(self) -> dict[str, int]:
        proc = self.hdfs(["-df", "/"])
        return parse_hdfs_df_output(proc.stdout)

    # --- WebHDFS (métadonnées / petits fichiers) ------------------------
    def _webhdfs_url(self, path: str, op: str, **params: str) -> str:
        quoted = urllib.parse.quote(path, safe="/")
        query = urllib.parse.urlencode({"op": op, **params})
        return f"{self.webhdfs_url}{quoted}?{query}"

    def _webhdfs_request(self, path: str, op: str, **params: str) -> bytes:
        url = self._webhdfs_url(path, op, **params)
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise FileNotFoundError(path) from exc
            body = exc.read().decode("utf-8", errors="replace")
            raise HdfsError(f"WebHDFS {op} {path} : HTTP {exc.code} {body}") from exc
        except urllib.error.URLError as exc:
            raise HdfsError(f"WebHDFS indisponible pour {url} : {exc}") from exc

    def exists(self, path: str) -> bool:
        try:
            self.status(path)
            return True
        except FileNotFoundError:
            return False

    def status(self, path: str) -> dict[str, Any]:
        payload = json.loads(self._webhdfs_request(path, "GETFILESTATUS").decode("utf-8"))
        return payload["FileStatus"]

    def list_status(self, path: str) -> list[dict[str, Any]]:
        payload = json.loads(self._webhdfs_request(path, "LISTSTATUS").decode("utf-8"))
        return payload.get("FileStatuses", {}).get("FileStatus", [])

    def list_recursive(self, path: str) -> list[str]:
        results: list[str] = []
        try:
            entries = self.list_status(path)
        except FileNotFoundError:
            return results
        for entry in entries:
            suffix = entry["pathSuffix"]
            child = f"{path.rstrip('/')}/{suffix}"
            results.append(child)
            if entry.get("type") == "DIRECTORY":
                results.extend(self.list_recursive(child))
        return results

    def read_text(self, path: str) -> str:
        # WebHDFS OPEN redirige vers le hostname interne du DataNode (non résoluble
        # depuis l'hôte) : on lit les petits fichiers texte via la CLI du conteneur.
        return self.hdfs(["-cat", path]).stdout

    # --- Transferts complets -------------------------------------------
    def download_to_host(self, hdfs_path: str, host_path: Path) -> dict[str, float]:
        """Copie HDFS → hôte en passant par un répertoire temporaire conteneur unique."""
        if host_path.exists():
            host_path.unlink()
        container_dir = f"/tmp/nyc-mobility-ingestion/download-{uuid.uuid4().hex}"
        container_file = f"{container_dir}/{host_path.name}"
        self.docker_exec(["mkdir", "-p", container_dir])
        try:
            start = time.perf_counter()
            self.hdfs(["-get", hdfs_path, container_file])
            get_seconds = time.perf_counter() - start
            cp_seconds = self.docker_cp_from_container(container_file, host_path)
            return {"hdfs_get_seconds": get_seconds, "docker_cp_seconds": cp_seconds}
        finally:
            self._cleanup_container_dir(container_dir)

    def upload_from_host(self, host_path: Path, hdfs_path: str) -> dict[str, float]:
        """Copie hôte → HDFS via un répertoire temporaire conteneur unique, sans écrasement."""
        container_dir = f"/tmp/nyc-mobility-ingestion/upload-{uuid.uuid4().hex}"
        container_file = f"{container_dir}/{host_path.name}"
        self.docker_exec(["mkdir", "-p", container_dir])
        try:
            cp_seconds = self.docker_cp_to_container(host_path, container_file)
            put_seconds = self.hdfs_put_no_overwrite(container_file, hdfs_path)
            return {"docker_cp_seconds": cp_seconds, "hdfs_put_seconds": put_seconds}
        finally:
            self._cleanup_container_dir(container_dir)

    def _cleanup_container_dir(self, container_dir: str) -> None:
        # Un échec de nettoyage ne doit pas masquer l'erreur d'origine du transfert.
        active_exception = sys.exc_info()[0] is not None
        cleanup_error: str | None = None
        try:
            cleanup = run_cmd(
                [self.docker_bin, "exec", "-u", self.user, self.container,
                 "rm", "-rf", container_dir],
                timeout=60,
            )
            if cleanup.returncode != 0:
                cleanup_error = cleanup.stderr.strip()
        except Exception as exc:  # noqa: BLE001
            cleanup_error = str(exc)
        if cleanup_error and not active_exception:
            raise HdfsError(f"Nettoyage conteneur impossible : {cleanup_error}")
