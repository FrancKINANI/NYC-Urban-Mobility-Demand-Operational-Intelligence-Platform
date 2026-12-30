"""Dépôt du référentiel des zones (`zones`, 265 documents)."""
from __future__ import annotations

from pymongo.database import Database

from src.core.db import execute_mongo


class ZonesRepository:
    def __init__(self, db: Database) -> None:
        self._collection = db["zones"]

    def list_zones(self) -> list[dict]:
        return execute_mongo(
            lambda: list(
                self._collection.find(
                    {}, {"_id": 0, "location_id": 1, "borough": 1, "zone": 1, "service_zone": 1}
                ).sort([("location_id", 1)])
            )
        )
