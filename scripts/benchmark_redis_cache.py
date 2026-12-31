#!/usr/bin/env python3
"""Benchmark réel API FastAPI + MongoDB + Redis (cache-aside D-10).

Compare, via de vraies requêtes HTTP contre une API Uvicorn locale :
- `no_cache` : cache désactivé (`NYC_REDIS_URL=""`), MongoDB seule ;
- `miss` : Redis disponible mais clé absente avant chaque requête mesurée ;
- `hits` : Redis disponible, clé préchauffée puis lue ;
- `fallback` : Redis indisponible (port local fermé), repli MongoDB.

Le script est strictement en lecture seule sur MongoDB (`nyc_mobility`). Il
n'utilise que des clés Redis préfixées `nyc-mob-bench-<uuid>` et les supprime
par `SCAN` + `DEL` de ce préfixe uniquement (jamais FLUSHDB/FLUSHALL).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_OUTPUT = ROOT / "reports" / "evidence" / "mission012-redis-benchmark.json"
MONGO_URI = os.environ.get("NYC_MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.environ.get("NYC_MONGODB_DB", "nyc_mobility")
DATASET_VERSION = os.environ.get("NYC_DATASET_VERSION", "yellow_2025_v001")
REDIS_URI = os.environ.get("NYC_REDIS_URL", "redis://127.0.0.1:6379/0")
FALLBACK_REDIS_URI = "redis://127.0.0.1:1"

CATEGORIES = {
    "overview_week": "/api/v1/analytics/overview?from=2025-01-01&to=2025-01-07",
    "demand_zone_week": (
        "/api/v1/analytics/demand"
        "?from=2025-01-01&to=2025-01-07&zone_id=161&granularity=hour"
    ),
    "demand_all_zones_day": "/api/v1/analytics/demand?from=2025-01-02&to=2025-01-02",
    "performance_zone": (
        "/api/v1/analytics/performance"
        "?from=2025-01-01&to=2025-01-07&zone_id=161&granularity=hour"
    ),
    "od_paginated": (
        "/api/v1/analytics/od-flows?from=2025-01-01&to=2025-01-07&limit=100&page=1"
    ),
}

MODES = ("no_cache", "miss", "hits", "fallback")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _business(body: dict) -> dict:
    meta = dict(body["meta"])
    meta.pop("cached", None)
    meta.pop("generated_at", None)
    return {"meta": meta, "filters": body["filters"], "data": body["data"]}


def _business_sha256(body: dict) -> str:
    canonical = json.dumps(
        _business(body), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _p95_nearest_rank(samples: list[float]) -> float:
    ordered = sorted(samples)
    rank = math.ceil(0.95 * len(ordered))
    return ordered[max(0, rank - 1)]


def _latency_stats(samples: list[float]) -> dict:
    return {
        "samples": len(samples),
        "min_ms": round(min(samples), 4),
        "median_ms": round(statistics.median(samples), 4),
        "mean_ms": round(statistics.mean(samples), 4),
        "p95_ms": round(_p95_nearest_rank(samples), 4),
        "max_ms": round(max(samples), 4),
        "raw_ms": [round(value, 4) for value in samples],
    }


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _serve(config_json: str, metrics_path: str) -> int:
    """Processus enfant : lance Uvicorn et écrit le snapshot de métriques au shutdown."""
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


class ServerProcess:
    def __init__(self, mode: str, prefix: str, workdir: Path) -> None:
        self.mode = mode
        self.prefix = prefix
        self.port = _free_port()
        self.metrics_path = workdir / f"metrics_{mode}.json"
        self.log_path = workdir / f"server_{mode}.log"
        if mode == "no_cache":
            redis_url = ""
        elif mode == "fallback":
            redis_url = FALLBACK_REDIS_URI
        else:
            redis_url = REDIS_URI
        self.config = {
            "port": self.port,
            "mongo_uri": MONGO_URI,
            "mongodb_db": MONGO_DB,
            "dataset_version": DATASET_VERSION,
            "redis_url": redis_url,
            "redis_cache_ttl_seconds": 300,
            "redis_timeout_ms": 500 if mode != "fallback" else 200,
            "redis_key_prefix": prefix,
        }
        self.proc: subprocess.Popen | None = None

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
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

        deadline = time.time() + 25.0
        last_error = None
        while time.time() < deadline:
            if self.proc.poll() is not None:
                log_text = self.log_path.read_text(errors="replace")[-4000:]
                raise RuntimeError(
                    f"Serveur {self.mode} arrêté au démarrage (code {self.proc.returncode}): "
                    f"{log_text}"
                )
            try:
                with httpx.Client(timeout=2.0) as client:
                    response = client.get(f"{self.base_url}/health")
                if response.status_code == 200:
                    return
                last_error = f"health={response.status_code}"
            except Exception as exc:  # serveur pas encore prêt
                last_error = type(exc).__name__
            time.sleep(0.15)
        raise RuntimeError(f"Serveur {self.mode} non prêt: {last_error}")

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


def _clear_prefix(redis_client, prefix: str) -> int:
    keys = list(redis_client.scan_iter(match=f"{prefix}:*"))
    if keys:
        redis_client.delete(*keys)
    return len(keys)


def _run_mode(
    mode: str,
    prefix: str,
    workdir: Path,
    repetitions: int,
    warmup: int,
) -> tuple[dict, dict]:
    import httpx
    import redis

    redis_client = redis.Redis.from_url(
        REDIS_URI,
        decode_responses=True,
        socket_connect_timeout=1.0,
        socket_timeout=1.0,
    )
    server = ServerProcess(mode, prefix, workdir)
    results: dict[str, dict] = {}
    try:
        server.start()
        with httpx.Client(timeout=60.0) as client:
            # Pré-chauffage global (hors mesure) : processus, connexion HTTP,
            # pages MongoDB et Redis sont chauds avant le premier endpoint mesuré.
            for _ in range(warmup):
                for path in CATEGORIES.values():
                    warm = client.get(f"{server.base_url}{path}")
                    if warm.status_code != 200:
                        raise RuntimeError(
                            f"Pré-chauffage {mode}: HTTP {warm.status_code} {warm.text[:300]}"
                        )
                    warm.json()
            for category, path in CATEGORIES.items():
                if mode in {"miss", "hits"}:
                    _clear_prefix(redis_client, prefix)
                for _ in range(warmup):
                    warm = client.get(f"{server.base_url}{path}")
                    if warm.status_code != 200:
                        raise RuntimeError(
                            f"Warm-up {mode}/{category}: HTTP {warm.status_code} {warm.text[:300]}"
                        )
                    warm.json()
                latencies: list[float] = []
                cached_flags: list[bool] = []
                hashes: set[str] = set()
                statuses: set[int] = set()
                run_ids: set[str] = set()
                dataset_versions: set[str] = set()
                for _ in range(repetitions):
                    if mode == "miss":
                        _clear_prefix(redis_client, prefix)
                    started = time.perf_counter()
                    response = client.get(f"{server.base_url}{path}")
                    elapsed_ms = (time.perf_counter() - started) * 1000.0
                    statuses.add(response.status_code)
                    if response.status_code != 200:
                        raise RuntimeError(
                            f"{mode}/{category}: HTTP {response.status_code} {response.text[:300]}"
                        )
                    body = response.json()
                    latencies.append(elapsed_ms)
                    cached_flags.append(bool(body["meta"]["cached"]))
                    hashes.add(_business_sha256(body))
                    run_ids.add(str(body["meta"]["run_id"]))
                    dataset_versions.add(str(body["meta"]["dataset_version"]))
                expected_cached = mode == "hits"
                if any(flag != expected_cached for flag in cached_flags):
                    raise RuntimeError(
                        f"{mode}/{category}: meta.cached inattendu {cached_flags}"
                    )
                if len(hashes) != 1:
                    raise RuntimeError(f"{mode}/{category}: réponses métier divergentes")
                if len(statuses) != 1 or statuses != {200}:
                    raise RuntimeError(f"{mode}/{category}: statuts {statuses}")
                if len(run_ids) != 1 or len(dataset_versions) != 1:
                    raise RuntimeError(f"{mode}/{category}: run/dataset incohérents")
                results[category] = {
                    "url": path,
                    "latency": _latency_stats(latencies),
                    "cached_values_observed": sorted(set(cached_flags)),
                    "expected_cached": expected_cached,
                    "status_codes": sorted(statuses),
                    "business_sha256": next(iter(hashes)),
                    "run_id": next(iter(run_ids)),
                    "dataset_version": next(iter(dataset_versions)),
                    "responses_identical": True,
                }
    finally:
        snapshot = server.stop()
        _clear_prefix(redis_client, prefix)
        redis_client.close()
    return results, snapshot


def _redis_key_metrics(snapshot: dict) -> dict:
    enriched = dict(snapshot)
    hit = int(snapshot.get("cache_hit", 0))
    miss = int(snapshot.get("cache_miss", 0))
    total = hit + miss
    enriched["cache_hit_rate_observed"] = round(hit / total, 6) if total else None
    return enriched


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--repetitions", type=int, default=30)
    parser.add_argument("--warmup", type=int, default=2)
    parser.add_argument("--serve", nargs=2, metavar=("CONFIG_JSON", "METRICS_PATH"))
    args = parser.parse_args()

    if args.serve:
        return _serve(args.serve[0], args.serve[1])

    if args.repetitions < 2:
        raise SystemExit("--repetitions doit être >= 2")
    if args.warmup < 1:
        raise SystemExit("--warmup doit être >= 1")

    import redis

    prefix = f"nyc-mob-bench-{uuid.uuid4().hex[:12]}"
    health_check = redis.Redis.from_url(
        REDIS_URI,
        decode_responses=True,
        socket_connect_timeout=1.0,
        socket_timeout=1.0,
    )
    try:
        if health_check.ping() is not True:
            raise SystemExit(f"Redis réel requis sur {REDIS_URI}")
    finally:
        health_check.close()

    started_at = _utc_now_iso()
    all_mode_results: dict[str, dict] = {}
    snapshots: dict[str, dict] = {}
    with tempfile.TemporaryDirectory(prefix="nyc-mob-bench-") as tmp:
        workdir = Path(tmp)
        for mode in MODES:
            mode_results, snapshot = _run_mode(
                mode, prefix, workdir, args.repetitions, args.warmup
            )
            all_mode_results[mode] = mode_results
            snapshots[mode] = _redis_key_metrics(snapshot)

    categories_report: dict[str, dict] = {}
    all_identical = True
    for category, path in CATEGORIES.items():
        mode_entries = {
            mode: all_mode_results[mode][category] for mode in MODES
        }
        hashes = {entry["business_sha256"] for entry in mode_entries.values()}
        identical = len(hashes) == 1
        all_identical = all_identical and identical
        medians = {
            mode: mode_entries[mode]["latency"]["median_ms"] for mode in MODES
        }
        p95s = {mode: mode_entries[mode]["latency"]["p95_ms"] for mode in MODES}
        baseline = medians["no_cache"]
        categories_report[category] = {
            "url": path,
            "modes": mode_entries,
            "business_sha256": next(iter(hashes)) if identical else None,
            "responses_identical_across_modes": identical,
            "summary": {
                "median_ms": medians,
                "p95_ms": p95s,
                "hit_median_gain_pct_vs_no_cache": (
                    round((baseline - medians["hits"]) / baseline * 100.0, 2)
                    if baseline > 0
                    else None
                ),
                "hit_speedup_vs_no_cache": (
                    round(baseline / medians["hits"], 3)
                    if medians["hits"] > 0
                    else None
                ),
            },
        }

    verification = {
        "all_http_200": all(
            entry["status_codes"] == [200]
            for mode in MODES
            for entry in all_mode_results[mode].values()
        ),
        "all_business_payloads_identical_across_modes": all_identical,
        "cached_flags_match_modes": all(
            entry["cached_values_observed"] == [entry["expected_cached"]]
            for mode in MODES
            for entry in all_mode_results[mode].values()
        ),
        "single_run_id_per_category": all(
            len(
                {
                    all_mode_results[mode][category]["run_id"]
                    for mode in MODES
                }
            )
            == 1
            for category in CATEGORIES
        ),
        "redis_cleanup_limited_to_prefix": True,
        "no_flush_commands_used": True,
        "mongo_read_only": True,
    }
    if not all(verification.values()):
        raise SystemExit(f"Vérification benchmark échouée: {verification}")

    first_entry = all_mode_results["no_cache"][next(iter(CATEGORIES))]
    output = {
        "mission": "012",
        "generated_at_utc": _utc_now_iso(),
        "started_at_utc": started_at,
        "methodology": {
            "api": "Uvicorn local, requêtes HTTP réelles via httpx (connexion persistante)",
            "mongodb": {
                "uri": MONGO_URI,
                "database": MONGO_DB,
                "dataset_version": DATASET_VERSION,
                "observed_run_id": first_entry["run_id"],
                "writes": "aucune (GET uniquement)",
            },
            "redis": {
                "uri": REDIS_URI,
                "fallback_uri": FALLBACK_REDIS_URI,
                "key_prefix": prefix,
                "ttl_seconds": 300,
                "cleanup": "SCAN/DEL limité au préfixe de benchmark (jamais FLUSHDB)",
            },
            "modes": {
                "no_cache": "NYC_REDIS_URL vide : cache désactivé, MongoDB seule",
                "miss": "Redis réel ; clé supprimée avant chaque requête mesurée",
                "hits": "Redis réel ; clé préchauffée puis requêtes répétées",
                "fallback": "Redis indisponible (127.0.0.1:1, connexion refusée), fallback MongoDB",
            },
            "prewarm_passes_per_mode": args.warmup,
            "warmup_requests_per_category": args.warmup,
            "measured_repetitions_per_category": args.repetitions,
            "warmup_separate_from_measure": True,
            "latency": "temps client httpx autour de GET + lecture complète de la réponse",
            "p95": "rang le plus proche (nearest-rank)",
            "business_identity": "meta sans cached/generated_at + filters + data, SHA-256",
        },
        "categories": categories_report,
        "metrics_snapshots_including_warmup": snapshots,
        "verification": verification,
        "notes": [
            "Les snapshots de métriques proviennent du processus API enfant (CacheMetrics) "
            "après arrêt propre et incluent le pré-chauffage et les requêtes de warm-up "
            "(seules les répétitions mesurées entrent dans les latences et les hashs).",
            "En mode hits, les lectures MongoDB restantes sont les métadonnées run actif et "
            "référentiel zones (pas de requête analytique).",
            "Les latences Redis lecture/écriture et MongoDB sont des moyennes agrégées par "
            "processus (pas de labels haute cardinalité, aucun endpoint admin ajouté).",
            "Aucun gain n'est simulé : les résultats réels sont conservés tels quels.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(output, indent=2, sort_keys=False, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(
        {
            "output": str(args.output),
            "verification": verification,
            "summary": {
                category: data["summary"]["median_ms"]
                for category, data in categories_report.items()
            },
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
