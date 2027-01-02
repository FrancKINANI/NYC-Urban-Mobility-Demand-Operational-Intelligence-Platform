"""Invalidation ciblée du cache Redis (jamais FLUSHDB/FLUSHALL)."""
from __future__ import annotations

from typing import Any

import redis


def forecast_cache_pattern(
    prefix: str,
    dataset_version: str,
    run_id: str,
    endpoint: str = "forecast",
) -> str:
    """Motif ciblé des clés d'un endpoint pour un dataset et un run donnés."""
    return f"{prefix.rstrip(':')}:{dataset_version}:{run_id}:{endpoint.strip().lower()}:*"


def invalidate_forecast_cache(
    client: Any,
    *,
    prefix: str,
    dataset_version: str,
    run_id: str,
    endpoint: str = "forecast",
    dry_run: bool = False,
    batch_size: int = 500,
) -> dict[str, Any]:
    """Supprime uniquement les clés correspondant au préfixe dataset/run/endpoint.

    Utilise `SCAN` + `DEL` ciblés. Ne touche jamais aux autres préfixes, runs,
    datasets ou endpoints et n'émet jamais `FLUSHDB`/`FLUSHALL`.
    """
    pattern = forecast_cache_pattern(prefix, dataset_version, run_id, endpoint)
    deleted: list[str] = []
    batch: list[str] = []
    scanned = 0
    for key in client.scan_iter(match=pattern, count=batch_size):
        scanned += 1
        batch.append(str(key))
        if len(batch) >= batch_size:
            if not dry_run:
                client.delete(*batch)
            deleted.extend(batch)
            batch.clear()
    if batch:
        if not dry_run:
            client.delete(*batch)
        deleted.extend(batch)
    return {
        "pattern": pattern,
        "dry_run": dry_run,
        "scanned": scanned,
        "matched": len(deleted),
        "deleted_keys": sorted(deleted) if dry_run else [],
        "remaining": len(list(client.scan_iter(match=pattern, count=batch_size))),
        "operation": "SCAN + DEL ciblé (aucun FLUSHDB/FLUSHALL)",
    }


def invalidate_prefix(client: Any, prefix: str, *, dry_run: bool = False) -> dict[str, Any]:
    """Supprime les clés d'un préfixe applicatif isolé (tests/fixtures uniquement)."""
    pattern = f"{prefix.rstrip(':')}:*"
    keys = [str(key) for key in client.scan_iter(match=pattern)]
    if keys and not dry_run:
        client.delete(*keys)
    return {
        "pattern": pattern,
        "dry_run": dry_run,
        "matched": len(keys),
        "remaining": len(list(client.scan_iter(match=pattern))),
    }


def make_redis_client(redis_url: str) -> redis.Redis:
    return redis.Redis.from_url(
        redis_url,
        decode_responses=True,
        socket_connect_timeout=3.0,
        socket_timeout=3.0,
    )
