"""Dépôts MongoDB en lecture seule pour les agrégats analytiques.

Toutes les requêtes filtrent `dataset_version` ET `run_id` du run actif pour ne
jamais mélanger deux publications, utilisent des projections explicites et
bornent les lectures (période validée en amont, pagination OD).
"""
from __future__ import annotations

from pymongo.database import Database

from src.core.db import execute_mongo

DEMAND_HOURLY_PROJECTION = {
    "_id": 0,
    "hour_start": 1,
    "pickup_location_id": 1,
    "pickup_count": 1,
}

PERFORMANCE_HOURLY_PROJECTION = {
    "_id": 0,
    "hour_start": 1,
    "pickup_location_id": 1,
    "trip_count": 1,
    "sum_duration_min": 1,
    "sum_distance_mi": 1,
    "speed_valid_count": 1,
    "sum_speed_mph": 1,
    "flagged_count": 1,
}

OD_PROJECTION = {
    "_id": 0,
    "period_start": 1,
    "pickup_location_id": 1,
    "dropoff_location_id": 1,
    "trip_count": 1,
}


def _time_zone_filter(
    dataset_version: str,
    run_id: str,
    start_iso: str,
    end_exclusive_iso: str,
    time_field: str,
    zone_field: str | None,
    zone_ids: list[int] | None,
) -> dict:
    match: dict = {
        "dataset_version": dataset_version,
        "run_id": run_id,
        time_field: {"$gte": start_iso, "$lt": end_exclusive_iso},
    }
    if zone_ids is not None and zone_field is not None:
        match[zone_field] = {"$in": zone_ids}
    return match


class AnalyticsRepository:
    def __init__(self, db: Database) -> None:
        self._demand = db["demand_hourly_zone"]
        self._performance = db["performance_hourly_zone"]
        self._od = db["od_flows"]

    def find_demand_hourly(
        self,
        dataset_version: str,
        run_id: str,
        start_iso: str,
        end_exclusive_iso: str,
        zone_ids: list[int] | None,
    ) -> list[dict]:
        match = _time_zone_filter(
            dataset_version, run_id, start_iso, end_exclusive_iso,
            "hour_start", "pickup_location_id", zone_ids,
        )
        return execute_mongo(
            lambda: list(
                self._demand.find(match, DEMAND_HOURLY_PROJECTION)
                .sort([("hour_start", 1), ("pickup_location_id", 1)])
            )
        )

    def aggregate_demand_daily(
        self,
        dataset_version: str,
        run_id: str,
        start_iso: str,
        end_exclusive_iso: str,
        zone_ids: list[int] | None,
    ) -> list[dict]:
        match = _time_zone_filter(
            dataset_version, run_id, start_iso, end_exclusive_iso,
            "hour_start", "pickup_location_id", zone_ids,
        )
        pipeline = [
            {"$match": match},
            {
                "$group": {
                    "_id": {
                        "day": {"$substrCP": ["$hour_start", 0, 10]},
                        "zone": "$pickup_location_id",
                    },
                    "pickup_count": {"$sum": "$pickup_count"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "day_start": "$_id.day",
                    "pickup_location_id": "$_id.zone",
                    "pickup_count": 1,
                }
            },
            {"$sort": {"day_start": 1, "pickup_location_id": 1}},
        ]
        return execute_mongo(
            lambda: list(self._demand.aggregate(pipeline, allowDiskUse=True))
        )

    def aggregate_demand_totals(
        self,
        dataset_version: str,
        run_id: str,
        start_iso: str,
        end_exclusive_iso: str,
        zone_ids: list[int] | None,
    ) -> dict:
        match = _time_zone_filter(
            dataset_version, run_id, start_iso, end_exclusive_iso,
            "hour_start", "pickup_location_id", zone_ids,
        )
        pipeline = [
            {"$match": match},
            {"$group": {"_id": None, "pickups_total": {"$sum": "$pickup_count"}}},
            {"$project": {"_id": 0, "pickups_total": 1}},
        ]
        rows = execute_mongo(lambda: list(self._demand.aggregate(pipeline)))
        return rows[0] if rows else {"pickups_total": 0}

    def find_performance_hourly(
        self,
        dataset_version: str,
        run_id: str,
        start_iso: str,
        end_exclusive_iso: str,
        zone_ids: list[int] | None,
    ) -> list[dict]:
        match = _time_zone_filter(
            dataset_version, run_id, start_iso, end_exclusive_iso,
            "hour_start", "pickup_location_id", zone_ids,
        )
        return execute_mongo(
            lambda: list(
                self._performance.find(match, PERFORMANCE_HOURLY_PROJECTION)
                .sort([("hour_start", 1), ("pickup_location_id", 1)])
            )
        )

    def aggregate_performance_daily(
        self,
        dataset_version: str,
        run_id: str,
        start_iso: str,
        end_exclusive_iso: str,
        zone_ids: list[int] | None,
    ) -> list[dict]:
        match = _time_zone_filter(
            dataset_version, run_id, start_iso, end_exclusive_iso,
            "hour_start", "pickup_location_id", zone_ids,
        )
        pipeline = [
            {"$match": match},
            {
                "$group": {
                    "_id": {
                        "day": {"$substrCP": ["$hour_start", 0, 10]},
                        "zone": "$pickup_location_id",
                    },
                    "trip_count": {"$sum": "$trip_count"},
                    "sum_duration_min": {"$sum": "$sum_duration_min"},
                    "sum_distance_mi": {"$sum": "$sum_distance_mi"},
                    "speed_valid_count": {"$sum": "$speed_valid_count"},
                    "sum_speed_mph": {"$sum": "$sum_speed_mph"},
                    "flagged_count": {"$sum": "$flagged_count"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "day_start": "$_id.day",
                    "pickup_location_id": "$_id.zone",
                    "trip_count": 1,
                    "sum_duration_min": 1,
                    "sum_distance_mi": 1,
                    "speed_valid_count": 1,
                    "sum_speed_mph": 1,
                    "flagged_count": 1,
                }
            },
            {"$sort": {"day_start": 1, "pickup_location_id": 1}},
        ]
        return execute_mongo(
            lambda: list(self._performance.aggregate(pipeline, allowDiskUse=True))
        )

    def aggregate_performance_totals(
        self,
        dataset_version: str,
        run_id: str,
        start_iso: str,
        end_exclusive_iso: str,
        zone_ids: list[int] | None,
    ) -> dict:
        match = _time_zone_filter(
            dataset_version, run_id, start_iso, end_exclusive_iso,
            "hour_start", "pickup_location_id", zone_ids,
        )
        pipeline = [
            {"$match": match},
            {
                "$group": {
                    "_id": None,
                    "trips_total": {"$sum": "$trip_count"},
                    "sum_duration_min": {"$sum": "$sum_duration_min"},
                    "sum_distance_mi": {"$sum": "$sum_distance_mi"},
                    "speed_valid_count": {"$sum": "$speed_valid_count"},
                    "sum_speed_mph": {"$sum": "$sum_speed_mph"},
                    "flagged_count": {"$sum": "$flagged_count"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "trips_total": 1,
                    "sum_duration_min": 1,
                    "sum_distance_mi": 1,
                    "speed_valid_count": 1,
                    "sum_speed_mph": 1,
                    "flagged_count": 1,
                }
            },
        ]
        rows = execute_mongo(lambda: list(self._performance.aggregate(pipeline)))
        if rows:
            return rows[0]
        return {
            "trips_total": 0,
            "sum_duration_min": 0.0,
            "sum_distance_mi": 0.0,
            "speed_valid_count": 0,
            "sum_speed_mph": 0.0,
            "flagged_count": 0,
        }

    def find_od_page(
        self,
        dataset_version: str,
        run_id: str,
        start_iso: str,
        end_exclusive_iso: str,
        origin_zone_id: int | None,
        dest_zone_id: int | None,
        limit: int,
        page: int,
    ) -> tuple[list[dict], int]:
        match = _time_zone_filter(
            dataset_version, run_id, start_iso, end_exclusive_iso,
            "period_start", None, None,
        )
        match["period_grain"] = "day"
        if origin_zone_id is not None:
            match["pickup_location_id"] = origin_zone_id
        if dest_zone_id is not None:
            match["dropoff_location_id"] = dest_zone_id

        def operation() -> tuple[list[dict], int]:
            total = self._od.count_documents(match)
            rows = list(
                self._od.find(match, OD_PROJECTION)
                .sort([
                    ("period_start", 1),
                    ("pickup_location_id", 1),
                    ("dropoff_location_id", 1),
                ])
                .skip((page - 1) * limit)
                .limit(limit)
            )
            return rows, total

        return execute_mongo(operation)
