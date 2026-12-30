"""Cycle de vie de la connexion MongoDB et traduction des indisponibilités en 503."""
from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from src.core.config import Settings
from src.core.errors import AppError

T = TypeVar("T")


class MongoConnection:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = MongoClient(
            settings.mongo_uri,
            serverSelectionTimeoutMS=settings.mongo_timeout_ms,
            connectTimeoutMS=settings.mongo_timeout_ms,
            socketTimeoutMS=settings.mongo_timeout_ms,
        )

    @property
    def database(self) -> Database:
        return self._client[self._settings.mongodb_db]

    def ping(self) -> None:
        self._client.admin.command("ping")

    def close(self) -> None:
        self._client.close()


def execute_mongo(operation: Callable[[], T]) -> T:
    try:
        return operation()
    except PyMongoError as exc:
        raise AppError(
            503,
            "MONGODB_UNAVAILABLE",
            "Backend MongoDB indisponible.",
            {},
        ) from exc
