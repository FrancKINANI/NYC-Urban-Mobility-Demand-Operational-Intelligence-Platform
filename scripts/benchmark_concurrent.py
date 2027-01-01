#!/usr/bin/env python3
"""Benchmark concurrent borné de l'API FastAPI + MongoDB + Redis (Mission 014.1).

Mesure, via de vraies requêtes HTTP contre des processus API enfants isolés :
- latences p50/p95/p99 (si n >= 20), throughput et taux d'erreur ;
- modes `no_cache` (MongoDB seule), `cold_miss` (burst clé froide après purge),
  `hits` (clé préchauffée) et `fallback` (Redis injoignable) ;
- concurrence 1, 2, 4, 8 workers (bornée pour 4 vCPU / ~2,8 GiB disponibles) ;
- endpoints principaux + période OD large de 31 jours et `explain` MongoDB.

Lecture seule sur MongoDB (`nyc_mobility`). Redis nettoyé uniquement par
préfixe unique SCAN/DEL (jamais FLUSHDB/FLUSHALL). Aucun service partagé
n'est arrêté ni redémarré.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import statistics
import sys
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from api_process import ApiProcess  # noqa: E402

MONGO_URI = os.environ.get("NYC_MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.environ.get("NYC_MONGODB_DB", "nyc_mobility")
DATASET_VERSION = os.environ.get("NYC_DATASET_VERSION", "yellow_2025_v001")
REDIS_URI = os.environ.get("NYC_REDIS_URL", "redis://127.0.0.1:6379/0")
FALLBACK_REDIS_URI = "redis://127.0.0.1:1"
DEFAULT_OUTPUT = ROOT / "reports" / "evidence" / "mission014-1" / "backend-concurrency-benchmark.json"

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
    "od_flows_week": (
        "/api/v1/analytics/od-flows?from=2025-01-01&to=2025-01-07&limit=100&page=1"
    ),
    "forecast_day": (
        "/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=161"
    ),
    "od_flows_31days": (
        "/api/v1/analytics/od-flows?from=2025-01-01&to=2025-01-31&limit=100&page=1"
    ),
}
MODES = ("no_cache", "cold_miss", "hits", "fallback")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _business(body: dict) -> dict:
    meta = dict(body.get("meta", {}))
    meta.pop("cached", None)
    meta.pop("generated_at", None)
    return {"meta": meta, "filters": body.get("filters"), "data": body.get("data")}


def _business_sha256(body: dict) -> str:
    canonical = json.dumps(_business(body), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _percentile(samples: list[float], percentile: float) -> float:
    ordered = sorted(samples)
    rank = math.ceil(percentile / 100.0 * len(ordered))
    return ordered[max(0, rank - 1)]


def _latency_stats(samples: list[float]) -> dict[str, Any]:
    ordered = sorted(samples)
    return {
        "samples": len(samples),
        "min_ms": round(min(samples), 4),
        "median_ms": round(statistics.median(samples), 4),
        "mean_ms": round(statistics.mean(samples), 4),
        "p95_ms": round(_percentile(samples, 95.0), 4),
        "p99_ms": round(_percentile(samples, 99.0), 4) if len(samples) >= 20 else None,
        "max_ms": round(max(samples), 4),
    }


def _clear_prefix(redis_client, prefix: str) -> int:
    keys = list(redis_client.scan_iter(match=f"{prefix}:*"))
    if keys:
        redis_client.delete(*keys)
    return len(keys)


def _measure_wave(
    base_url: str,
    path: str,
    concurrency: int,
    repetitions: int,
    mode: str,
    redis_client,
    prefix: str,
    extra_headers: dict | None = None,
) -> dict[str, Any]:
    del extra_headers
    import httpx

    clients = [httpx.Client(timeout=60.0) for _ in range(concurrency)]

    def request_once(index: int) -> tuple[float, int, bool, str, dict]:
        started = time.perf_counter()
        response = clients[index].get(f"{base_url}{path}")
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
        cached = bool(body.get("meta", {}).get("cached"))
        business_hash = _business_sha256(body) if response.status_code == 200 else ""
        return elapsed_ms, response.status_code, cached, business_hash, body

    try:
        # Pré-chauffage serveur/connexions hors mesure pour modes non froids.
        if mode != "cold_miss":
            warm = clients[0].get(f"{base_url}{path}")
            if warm.status_code != 200:
                raise RuntimeError(f"Pré-chauffage {mode}: HTTP {warm.status_code} {warm.text[:300]}")
            warm.json()
        else:
            warm = clients[0].get(f"{base_url}{path}")
            if warm.status_code != 200:
                raise RuntimeError(f"Pré-chauffage cold: HTTP {warm.status_code}")
            warm.json()

        latencies: list[float] = []
        statuses: list[int] = []
        cached_flags: list[bool] = []
        hashes: set[str] = set()
        wall_started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            for _ in range(repetitions):
                if mode == "cold_miss":
                    _clear_prefix(redis_client, prefix)
                futures = [pool.submit(request_once, index) for index in range(concurrency)]
                for future in futures:
                    elapsed_ms, status, cached, business_hash, _ = future.result()
                    latencies.append(elapsed_ms)
                    statuses.append(status)
                    cached_flags.append(cached)
                    if business_hash:
                        hashes.add(business_hash)
        wall_seconds = time.perf_counter() - wall_started
    finally:
        for client in clients:
            client.close()

    expected_cached = {"hits": True, "no_cache": False, "fallback": False}.get(mode)
    cached_distribution = {
        "true": cached_flags.count(True),
        "false": cached_flags.count(False),
    }
    return {
        "latency": _latency_stats(latencies),
        "throughput_requests_per_second": round(len(latencies) / wall_seconds, 3) if wall_seconds > 0 else None,
        "requests": len(latencies),
        "error_rate": round(
            sum(1 for status in statuses if status != 200) / len(statuses), 6
        ),
        "status_codes": sorted(set(statuses)),
        "cached_distribution": cached_distribution,
        "expected_cached": expected_cached,
        "cached_consistent": (
            (cached_distribution["true"] == len(cached_flags) if expected_cached is True else
             cached_distribution["false"] == len(cached_flags)) if expected_cached is not None
            else None
        ),
        "business_hashes": sorted(hashes),
    }


def _measure_od_large(client) -> dict[str, Any]:
    """Mesure ciblée de la requête OD 31 jours et de son plan d'exécution (R-008)."""
    db = client[MONGO_DB]
    run = db.pipeline_runs.find_one(
        {"status": "SUCCEEDED", "dataset_version": DATASET_VERSION},
        sort=[("started_at", -1)],
    )
    if not run:
        raise RuntimeError("Aucun run SUCCEEDED pour mesurer OD.")
    match = {
        "dataset_version": run["dataset_version"],
        "run_id": run["run_id"],
        "period_grain": "day",
        "period_start": {"$gte": "2025-01-01T00:00:00", "$lt": "2025-02-01T00:00:00"},
    }
    timings: list[float] = []
    for _ in range(5):
        started = time.perf_counter()
        total = db.od_flows.count_documents(match)
        timings.append((time.perf_counter() - started) * 1000.0)
    explain = db.command(
        "explain",
        {"count": "od_flows", "query": match},
        verbosity="executionStats",
    )
    execution = explain.get("executionStats", {})
    winning = explain.get("queryPlanner", {}).get("winningPlan", {})
    stages: list[str] = []

    def collect(node: Any) -> None:
        if not isinstance(node, dict):
            return
        if "stage" in node:
            stages.append(str(node["stage"]))
        for key in ("inputStage", "winningPlan"):
            collect(node.get(key))
        for child in node.get("inputStages", []) or []:
            collect(child)

    collect(winning)
    index_name = None

    def find_index(node: Any) -> None:
        nonlocal index_name
        if not isinstance(node, dict):
            return
        if node.get("stage") in {"IXSCAN", "COUNT_SCAN", "DISTINCT_SCAN"} and node.get("indexName"):
            index_name = node.get("indexName")
        for key in ("inputStage", "winningPlan"):
            find_index(node.get(key))
        for child in node.get("inputStages", []) or []:
            find_index(child)

    find_index(winning)
    return {
        "query": "od_flows count 31 jours (2025-01-01..2025-01-31, period_grain=day, sans filtre zone)",
        "match": match,
        "count": total,
        "count_documents_ms": {
            "samples": len(timings),
            "median_ms": round(statistics.median(timings), 4),
            "max_ms": round(max(timings), 4),
        },
        "explain": {
            "stages": stages,
            "index_name": index_name,
            "docs_examined": execution.get("totalDocsExamined"),
            "keys_examined": execution.get("totalKeysExamined"),
            "n_returned": execution.get("nReturned"),
            "execution_time_millis": execution.get("executionTimeMillis"),
            "uses_index_scan": any(stage in {"IXSCAN", "COUNT_SCAN"} for stage in stages),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--repetitions", type=int, default=5, help="Vagues mesurées par niveau/catégorie")
    parser.add_argument(
        "--concurrency",
        default="1,2,4,8",
        help="Niveaux de concurrence séparés par des virgules",
    )
    args = parser.parse_args()

    concurrency_levels = [int(value) for value in args.concurrency.split(",") if value.strip()]
    if args.repetitions < 1 or not concurrency_levels:
        raise SystemExit("--repetitions >= 1 et --concurrency non vide requis")

    import redis
    from pymongo import MongoClient

    redis_check = redis.Redis.from_url(
        REDIS_URI, decode_responses=True, socket_connect_timeout=1.0, socket_timeout=1.0
    )
    if redis_check.ping() is not True:
        raise SystemExit(f"Redis réel requis sur {REDIS_URI}")
    redis_check.close()

    started_at = _utc_now_iso()
    all_results: dict[str, dict] = {}
    snapshots: dict[str, dict] = {}
    request_totals: dict[str, int] = {}
    with tempfile.TemporaryDirectory(prefix="nyc-mob-concurrent-") as tmp:
        workdir = Path(tmp)
        for mode in MODES:
            prefix = f"nyc-mob-bench-c-{uuid.uuid4().hex[:12]}"
            redis_url = {
                "no_cache": "",
                "cold_miss": REDIS_URI,
                "hits": REDIS_URI,
                "fallback": FALLBACK_REDIS_URI,
            }[mode]
            server = ApiProcess(
                f"concurrent_{mode}",
                workdir,
                mongo_uri=MONGO_URI,
                mongodb_db=MONGO_DB,
                dataset_version=DATASET_VERSION,
                redis_url=redis_url,
                redis_cache_ttl_seconds=300,
                redis_timeout_ms=500 if mode != "fallback" else 200,
                redis_key_prefix=prefix,
            )
            redis_client = redis.Redis.from_url(
                REDIS_URI, decode_responses=True, socket_connect_timeout=1.0, socket_timeout=1.0
            )
            mode_results: dict[str, dict] = {}
            total_requests = 0
            try:
                server.start()
                for category, path in CATEGORIES.items():
                    category_results: dict[str, dict] = {}
                    for concurrency in concurrency_levels:
                        metrics = _measure_wave(
                            server.base_url,
                            path,
                            concurrency,
                            args.repetitions,
                            mode,
                            redis_client,
                            prefix,
                        )
                        category_results[str(concurrency)] = metrics
                        total_requests += metrics["requests"]
                    mode_results[category] = category_results
            finally:
                snapshots[mode] = server.stop()
                _clear_prefix(redis_client, prefix)
                redis_client.close()
            all_results[mode] = mode_results
            request_totals[mode] = total_requests

    # Vérifications d'identité métier inter-modes/concurrences.
    verification: dict[str, Any] = {
        "all_status_200": True,
        "error_rate_zero": True,
        "cached_flags_consistent": True,
        "single_business_hash_per_category": True,
        "redis_cleanup_limited_to_prefix": True,
        "mongo_read_only": True,
    }
    category_summary: dict[str, dict] = {}
    for category in CATEGORIES:
        hashes: set[str] = set()
        for mode in MODES:
            for concurrency in concurrency_levels:
                entry = all_results[mode][category][str(concurrency)]
                if entry["status_codes"] != [200]:
                    verification["all_status_200"] = False
                if entry["error_rate"] != 0:
                    verification["error_rate_zero"] = False
                if entry["cached_consistent"] is False:
                    verification["cached_flags_consistent"] = False
                hashes.update(entry["business_hashes"])
        if len(hashes) != 1:
            verification["single_business_hash_per_category"] = False
        category_summary[category] = {
            "url": CATEGORIES[category],
            "business_sha256": next(iter(hashes)) if len(hashes) == 1 else None,
            "modes": {
                mode: {
                    str(concurrency): {
                        "p50_ms": all_results[mode][category][str(concurrency)]["latency"]["median_ms"],
                        "p95_ms": all_results[mode][category][str(concurrency)]["latency"]["p95_ms"],
                        "p99_ms": all_results[mode][category][str(concurrency)]["latency"]["p99_ms"],
                        "throughput_rps": all_results[mode][category][str(concurrency)]["throughput_requests_per_second"],
                    }
                    for concurrency in concurrency_levels
                }
                for mode in MODES
            },
        }

    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    try:
        od_large = _measure_od_large(client)
    finally:
        client.close()

    report = {
        "mission": "014.1",
        "manifest_type": "backend_concurrency_benchmark",
        "started_at_utc": started_at,
        "generated_at_utc": _utc_now_iso(),
        "methodology": {
            "api": "processus Uvicorn enfants sur loopback, requêtes HTTP réelles via httpx (clients persistants par worker)",
            "mongodb": {
                "uri": MONGO_URI,
                "database": MONGO_DB,
                "dataset_version": DATASET_VERSION,
                "writes": "aucune (GET et explain/count en lecture seule)",
            },
            "redis": {
                "uri": REDIS_URI,
                "fallback_uri": FALLBACK_REDIS_URI,
                "ttl_seconds": 300,
                "cleanup": "SCAN/DEL limité au préfixe unique de ce benchmark (jamais FLUSHDB)",
            },
            "concurrency_levels": concurrency_levels,
            "measured_waves_per_level_category_mode": args.repetitions,
            "requests_per_wave": "concurrence (vagues simultanées)",
            "p99_rule": "calculé si n >= 20, sinon null",
            "modes": {
                "no_cache": "NYC_REDIS_URL vide : MongoDB seule",
                "cold_miss": "Redis réel ; préfixe purgé avant chaque vague simultanée (clé froide, courses de miss/hit possibles)",
                "hits": "Redis réel ; clé préchauffée hors mesure puis lue",
                "fallback": "Redis injoignable (127.0.0.1:1), repli MongoDB",
            },
            "host_constraint": "4 vCPU, ~2,8 GiB disponibles — charge volontairement bornée",
        },
        "categories": all_results,
        "category_summary": category_summary,
        "metrics_snapshots_including_warmup": snapshots,
        "total_measured_requests_by_mode": request_totals,
        "od_large_query": od_large,
        "verification": verification,
        "passed": all(
            verification[key]
            for key in (
                "all_status_200",
                "error_rate_zero",
                "cached_flags_consistent",
                "single_business_hash_per_category",
            )
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "passed": report["passed"],
                "verification": verification,
                "od_large_query": od_large,
                "p50_p95_ms_samples": {
                    category: {
                        mode: {
                            str(c): all_results[mode][category][str(c)]["latency"]["median_ms"],
                            **{"p95": all_results[mode][category][str(c)]["latency"]["p95_ms"]},
                        }
                        for c in concurrency_levels
                    }
                    for mode in MODES
                    for category in list(CATEGORIES)[:1]
                },
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
