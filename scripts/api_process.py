#!/usr/bin/env python3
"""Processus API enfant réutilisable pour les vérifications réelles isolées.

Lance une API Uvicorn sur un port libre de loopback avec une configuration
explicite (MongoDB/Redis/TTL/préfixe), capture les logs dans un fichier et
écrit les métriques du cache à l'arrêt propre. Utilisé par les scripts de
fiabilité et de charge ; il ne modifie jamais les services partagés.
"""
from __future__ import annotations

import json
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def serve_child(config_json: str, metrics_path: str) -> int:
    import uvicorn

    from src.api.app import create_app
    from src.core.config import Settings

    config = json.loads(config_json)
    settings = Settings(
        mongo_uri=config["mongo_uri"],
        mongodb_db=config["mongodb_db"],
        dataset_version=config["dataset_version"],
        mongo_timeout_ms=config.get("mongo_timeout_ms", 3000),
        redis_url=config["redis_url"],
        redis_cache_ttl_seconds=config.get("redis_cache_ttl_seconds", 300),
        redis_timeout_ms=config.get("redis_timeout_ms", 500),
        redis_key_prefix=config["redis_key_prefix"],
    )
    app = create_app(settings)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=int(config["port"]),
            log_level="warning",
        )
    )

    def _stop(_signum, _frame) -> None:
        server.should_exit = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    try:
        server.run()
    finally:
        cache = getattr(app.state, "cache", None)
        snapshot = cache.snapshot() if cache is not None else {}
        Path(metrics_path).write_text(
            json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8"
        )
    return 0


class ApiProcess:
    def __init__(
        self,
        name: str,
        workdir: Path,
        *,
        mongo_uri: str = "mongodb://127.0.0.1:27017",
        mongodb_db: str = "nyc_mobility",
        dataset_version: str = "yellow_2025_v001",
        mongo_timeout_ms: int = 3000,
        redis_url: str = "redis://127.0.0.1:6379/0",
        redis_cache_ttl_seconds: int = 300,
        redis_timeout_ms: int = 500,
        redis_key_prefix: str = "nyc-mob-rel",
    ) -> None:
        self.name = name
        self.port = free_port()
        self.metrics_path = workdir / f"metrics_{name}.json"
        self.log_path = workdir / f"logs_{name}.txt"
        self.config: dict[str, Any] = {
            "port": self.port,
            "mongo_uri": mongo_uri,
            "mongodb_db": mongodb_db,
            "dataset_version": dataset_version,
            "mongo_timeout_ms": mongo_timeout_ms,
            "redis_url": redis_url,
            "redis_cache_ttl_seconds": redis_cache_ttl_seconds,
            "redis_timeout_ms": redis_timeout_ms,
            "redis_key_prefix": redis_key_prefix,
        }
        self.proc: subprocess.Popen | None = None

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self, timeout: float = 25.0) -> None:
        log_handle = self.log_path.open("wb")
        self.proc = subprocess.Popen(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--serve",
                json.dumps(self.config),
                str(self.metrics_path),
            ],
            cwd=str(ROOT),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
        )
        log_handle.close()
        import httpx

        deadline = time.time() + timeout
        last_error = None
        while time.time() < deadline:
            if self.proc.poll() is not None:
                log_text = self.log_path.read_text(errors="replace")[-4000:]
                raise RuntimeError(
                    f"Processus {self.name} arrêté au démarrage "
                    f"(code {self.proc.returncode}): {log_text}"
                )
            try:
                with httpx.Client(timeout=2.0) as client:
                    client.get(f"{self.base_url}/health")
                # Toute réponse HTTP (y compris 503) prouve que l'API écoute.
                return
            except Exception as exc:  # port pas encore prêt
                last_error = type(exc).__name__
            time.sleep(0.15)
        raise RuntimeError(f"Processus {self.name} non prêt: {last_error}")

    def stop(self) -> dict:
        if self.proc is None:
            return {}
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        if not self.metrics_path.exists():
            return {}
        return json.loads(self.metrics_path.read_text(encoding="utf-8"))

    def logs(self) -> str:
        if not self.log_path.exists():
            return ""
        return self.log_path.read_text(errors="replace")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--serve":
        raise SystemExit(serve_child(sys.argv[2], sys.argv[3]))
    raise SystemExit("Usage: api_process.py --serve CONFIG_JSON METRICS_PATH")
