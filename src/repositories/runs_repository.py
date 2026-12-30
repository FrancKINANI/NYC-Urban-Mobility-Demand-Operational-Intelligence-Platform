"""Dépôt des métadonnées de runs publiés (`pipeline_runs`)."""
from __future__ import annotations

from pymongo.database import Database

from src.core.db import execute_mongo

RUN_SUMMARY_PROJECTION = {
    "_id": 0,
    "run_id": 1,
    "dataset_version": 1,
    "started_at": 1,
    "completed_at": 1,
    "status": 1,
    "code_version": 1,
    "config_hash": 1,
    "input_files": 1,
    "raw_rows": 1,
    "valid_rows": 1,
    "flagged_rows": 1,
    "rejected_rows": 1,
    "notes": 1,
}

ACTIVE_RUN_PROJECTION = {
    "_id": 0,
    "run_id": 1,
    "dataset_version": 1,
    "started_at": 1,
    "completed_at": 1,
    "status": 1,
}


class RunsRepository:
    def __init__(self, db: Database) -> None:
        self._collection = db["pipeline_runs"]

    def find_active_run(self, dataset_version: str) -> dict | None:
        return execute_mongo(
            lambda: self._collection.find_one(
                {"status": "SUCCEEDED", "dataset_version": dataset_version},
                sort=[("started_at", -1)],
                projection=ACTIVE_RUN_PROJECTION,
            )
        )

    def list_runs(self, limit: int) -> list[dict]:
        return execute_mongo(
            lambda: list(
                self._collection.find({}, RUN_SUMMARY_PROJECTION)
                .sort([("started_at", -1)])
                .limit(limit)
            )
        )
