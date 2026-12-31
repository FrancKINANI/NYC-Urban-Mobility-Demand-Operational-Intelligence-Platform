"""Configuration centralisée de l'API (variables d'environnement, sans secrets versionnés)."""
from __future__ import annotations

import os
from dataclasses import dataclass

from src.ingestion.contracts import DATASET_VERSION

DEFAULT_CORS_ORIGINS = (
    "http://127.0.0.1:5173",
    "http://localhost:5173",
)


@dataclass(frozen=True)
class Settings:
    mongo_uri: str = "mongodb://127.0.0.1:27017"
    mongodb_db: str = "nyc_mobility"
    dataset_version: str = DATASET_VERSION
    mongo_timeout_ms: int = 3000
    redis_url: str = "redis://127.0.0.1:6379/0"
    redis_cache_ttl_seconds: int = 300
    redis_timeout_ms: int = 500
    redis_key_prefix: str = "nyc-mob"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS

    @classmethod
    def from_env(cls) -> "Settings":
        origins_raw = os.environ.get("NYC_API_CORS_ORIGINS")
        if origins_raw is None:
            origins = DEFAULT_CORS_ORIGINS
        else:
            origins = tuple(
                origin.strip() for origin in origins_raw.split(",") if origin.strip()
            )
        return cls(
            mongo_uri=os.environ.get("NYC_MONGODB_URI", "mongodb://127.0.0.1:27017"),
            mongodb_db=os.environ.get("NYC_MONGODB_DB", "nyc_mobility"),
            dataset_version=os.environ.get("NYC_DATASET_VERSION", DATASET_VERSION),
            mongo_timeout_ms=int(os.environ.get("NYC_MONGODB_TIMEOUT_MS", "3000")),
            redis_url=os.environ.get("NYC_REDIS_URL", "redis://127.0.0.1:6379/0"),
            redis_cache_ttl_seconds=int(
                os.environ.get("NYC_REDIS_CACHE_TTL_SECONDS", "300")
            ),
            redis_timeout_ms=int(os.environ.get("NYC_REDIS_TIMEOUT_MS", "500")),
            redis_key_prefix=os.environ.get("NYC_REDIS_KEY_PREFIX", "nyc-mob"),
            api_host=os.environ.get("NYC_API_HOST", "127.0.0.1"),
            api_port=int(os.environ.get("NYC_API_PORT", "8000")),
            cors_origins=origins,
        )
