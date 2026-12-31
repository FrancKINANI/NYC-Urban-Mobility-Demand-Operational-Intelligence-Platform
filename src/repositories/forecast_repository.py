"""Dépôt MongoDB en lecture seule pour les prévisions publiées (`forecast_hourly_zone`)."""
from __future__ import annotations

from pymongo.database import Database

from src.core.db import execute_mongo

FORECAST_COLLECTION = "forecast_hourly_zone"

FORECAST_PROJECTION = {
    "_id": 0,
    "target_hour": 1,
    "pickup_location_id": 1,
    "predicted_pickups": 1,
    "horizon_hour": 1,
    "forecast_origin": 1,
    "forecast_timestamp": 1,
    "model_version": 1,
    "model_type": 1,
    "dataset_version": 1,
    "run_id": 1,
    "generated_at": 1,
}


class ForecastRepository:
    def __init__(self, db: Database) -> None:
        self._collection = db[FORECAST_COLLECTION]

    def find_latest_model_version(
        self, dataset_version: str, run_id: str
    ) -> str | None:
        def operation() -> str | None:
            doc = self._collection.find_one(
                {"dataset_version": dataset_version, "run_id": run_id},
                {"_id": 0, "model_version": 1},
                sort=[("forecast_timestamp", -1), ("model_version", -1)],
            )
            if not doc or not doc.get("model_version"):
                return None
            return str(doc["model_version"])

        return execute_mongo(operation)

    def model_version_exists(
        self, dataset_version: str, run_id: str, model_version: str
    ) -> bool:
        return execute_mongo(
            lambda: self._collection.count_documents(
                {
                    "dataset_version": dataset_version,
                    "run_id": run_id,
                    "model_version": model_version,
                },
                limit=1,
            )
            > 0
        )

    def find_forecast(
        self,
        dataset_version: str,
        run_id: str,
        model_version: str,
        start_iso: str,
        end_exclusive_iso: str,
        zone_id: int | None,
    ) -> list[dict]:
        match: dict = {
            "dataset_version": dataset_version,
            "run_id": run_id,
            "model_version": model_version,
            "target_hour": {"$gte": start_iso, "$lt": end_exclusive_iso},
        }
        if zone_id is not None:
            match["pickup_location_id"] = zone_id
        return execute_mongo(
            lambda: list(
                self._collection.find(match, FORECAST_PROJECTION).sort(
                    [("target_hour", 1), ("pickup_location_id", 1)]
                )
            )
        )
