"""Client Redis cache-aside : lecture/écriture JSON, erreurs non bloquantes, métriques."""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import redis

from src.core.config import Settings

logger = logging.getLogger("nyc_mobility.cache")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class CacheReadResult:
    """Résultat d'une lecture cache : payload éventuel et statut explicite."""

    payload: dict[str, Any] | None
    status: str  # "hit" | "miss" | "fallback" | "invalid"
    elapsed_ms: float = 0.0


class CacheMetrics:
    """Compteurs minimaux sans labels (évite toute cardinalité élevée)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.cache_hit = 0
        self.cache_miss = 0
        self.cache_error = 0
        self.cache_fallback = 0
        self.redis_read_ms_total = 0.0
        self.redis_read_count = 0
        self.redis_write_ms_total = 0.0
        self.redis_write_count = 0
        self.mongo_ms_total = 0.0
        self.mongo_count = 0

    def record_hit(self) -> None:
        with self._lock:
            self.cache_hit += 1

    def record_miss(self) -> None:
        with self._lock:
            self.cache_miss += 1

    def record_error(self, operation: str) -> None:
        # `operation` n'est utilisé que pour le journal, jamais comme label exporté.
        del operation
        with self._lock:
            self.cache_error += 1

    def record_fallback(self) -> None:
        with self._lock:
            self.cache_fallback += 1

    def record_redis_read(self, elapsed_ms: float) -> None:
        with self._lock:
            self.redis_read_ms_total += elapsed_ms
            self.redis_read_count += 1

    def record_redis_write(self, elapsed_ms: float) -> None:
        with self._lock:
            self.redis_write_ms_total += elapsed_ms
            self.redis_write_count += 1

    def record_mongo(self, elapsed_ms: float) -> None:
        with self._lock:
            self.mongo_ms_total += elapsed_ms
            self.mongo_count += 1

    @staticmethod
    def _avg(total: float, count: int) -> float | None:
        return round(total / count, 6) if count > 0 else None

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "cache_hit": self.cache_hit,
                "cache_miss": self.cache_miss,
                "cache_error": self.cache_error,
                "cache_fallback": self.cache_fallback,
                "redis_read_ms_total": round(self.redis_read_ms_total, 6),
                "redis_read_count": self.redis_read_count,
                "redis_read_ms_avg": self._avg(
                    self.redis_read_ms_total, self.redis_read_count
                ),
                "redis_write_ms_total": round(self.redis_write_ms_total, 6),
                "redis_write_count": self.redis_write_count,
                "redis_write_ms_avg": self._avg(
                    self.redis_write_ms_total, self.redis_write_count
                ),
                "mongo_ms_total": round(self.mongo_ms_total, 6),
                "mongo_count": self.mongo_count,
                "mongo_ms_avg": self._avg(self.mongo_ms_total, self.mongo_count),
            }


class RedisCache:
    """Cache Redis volatile ; toute panne Redis est absorbée (fallback MongoDB)."""

    def __init__(
        self,
        settings: Settings,
        client: Any | None = None,
    ) -> None:
        self._settings = settings
        self.key_prefix = (settings.redis_key_prefix or "nyc-mob").rstrip(":")
        self.ttl_seconds = max(1, int(settings.redis_cache_ttl_seconds))
        self.metrics = CacheMetrics()
        self._client = client
        if self._client is not None:
            return
        redis_url = (settings.redis_url or "").strip()
        if not redis_url:
            return
        timeout_s = max(1, int(settings.redis_timeout_ms)) / 1000.0
        try:
            self._client = redis.Redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=timeout_s,
                socket_timeout=timeout_s,
            )
        except Exception as exc:  # URL invalide : cache désactivé, API opérationnelle
            logger.warning(
                "cache_init_error error_type=%s; cache disabled, fallback MongoDB",
                type(exc).__name__,
            )

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def ping(self) -> bool:
        if self._client is None:
            return False
        try:
            return bool(self._client.ping())
        except Exception as exc:
            logger.debug("cache_ping_error error_type=%s", type(exc).__name__)
            return False

    def _invalidate_entry(self, key: str, operation: str) -> None:
        if self._client is None:
            return
        try:
            self._client.delete(key)
        except Exception as exc:
            self.metrics.record_error("delete")
            logger.warning(
                "cache_error operation=delete error_type=%s", type(exc).__name__
            )
        else:
            logger.debug("cache_delete operation=%s", operation)

    def get(
        self,
        key: str,
        dataset_version: str,
        run_id: str,
        *,
        defer_hit: bool = False,
    ) -> CacheReadResult:
        """Retourne hit/miss/fallback/invalid sans jamais propager d'erreur Redis.

        `defer_hit=True` laisse l'appelant compter le hit après validation complète
        du schéma métier (un payload mal formé ne doit pas être compté comme hit).
        """
        if self._client is None:
            return CacheReadResult(None, "fallback")
        started = time.perf_counter()
        try:
            raw = self._client.get(key)
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            self.metrics.record_redis_read(elapsed_ms)
            self.metrics.record_error("get")
            self.metrics.record_fallback()
            logger.warning(
                "cache_error operation=get error_type=%s; fallback MongoDB",
                type(exc).__name__,
            )
            return CacheReadResult(None, "fallback", elapsed_ms)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        self.metrics.record_redis_read(elapsed_ms)
        if raw is None:
            self.metrics.record_miss()
            logger.debug("cache_miss")
            return CacheReadResult(None, "miss", elapsed_ms)
        try:
            record = json.loads(raw)
            if not isinstance(record, dict):
                raise ValueError("record_not_object")
            if not isinstance(record.get("cached_at"), str):
                raise ValueError("cached_at_invalid")
            if (
                record.get("dataset_version") != dataset_version
                or record.get("run_id") != run_id
            ):
                raise ValueError("metadata_mismatch")
            payload = record.get("payload")
            if not isinstance(payload, dict):
                raise ValueError("payload_not_object")
            meta = payload.get("meta")
            if (
                not isinstance(meta, dict)
                or meta.get("dataset_version") != dataset_version
                or meta.get("run_id") != run_id
                or "filters" not in payload
                or "data" not in payload
            ):
                raise ValueError("payload_shape_invalid")
        except Exception as exc:
            self.metrics.record_error("deserialize")
            self.metrics.record_miss()
            logger.warning(
                "cache_error operation=deserialize error_type=%s; "
                "invalid entry deleted and recovered from MongoDB",
                type(exc).__name__,
            )
            self._invalidate_entry(key, "invalid_entry")
            return CacheReadResult(None, "invalid", elapsed_ms)
        if not defer_hit:
            self.metrics.record_hit()
        logger.debug("cache_hit")
        return CacheReadResult(payload, "hit", elapsed_ms)

    def set(
        self,
        key: str,
        dataset_version: str,
        run_id: str,
        payload: dict[str, Any],
        ttl_seconds: int | None = None,
    ) -> bool:
        if self._client is None:
            return False
        ttl = self.ttl_seconds if ttl_seconds is None else max(1, int(ttl_seconds))
        value = json.dumps(
            {
                "cached_at": _utc_now_iso(),
                "dataset_version": dataset_version,
                "run_id": run_id,
                "payload": payload,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        started = time.perf_counter()
        try:
            result = self._client.set(key, value, ex=ttl)
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            self.metrics.record_redis_write(elapsed_ms)
            self.metrics.record_error("set")
            logger.warning(
                "cache_error operation=set error_type=%s; "
                "response served from MongoDB",
                type(exc).__name__,
            )
            return False
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        self.metrics.record_redis_write(elapsed_ms)
        if not result:
            self.metrics.record_error("set")
            logger.warning("cache_error operation=set result=false")
            return False
        return True

    def delete(self, key: str) -> bool:
        if self._client is None:
            return False
        try:
            return bool(self._client.delete(key))
        except Exception as exc:
            self.metrics.record_error("delete")
            logger.warning(
                "cache_error operation=delete error_type=%s", type(exc).__name__
            )
            return False

    def snapshot(self) -> dict[str, Any]:
        return self.metrics.snapshot()

    def close(self) -> None:
        if self._client is None:
            return
        try:
            self._client.close()
        except Exception as exc:
            logger.warning(
                "cache_error operation=close error_type=%s", type(exc).__name__
            )
