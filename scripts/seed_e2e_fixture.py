#!/usr/bin/env python3
"""Fixture E2E déterministe et isolée pour le dashboard et l'API (Mission 014.1).

Crée une base éphémère `nyc_mobility_e2e_<suffixe>` (ou un nom explicitement
préfixé `nyc_mobility_e2e_` / `nyc_mobility_it_`) contenant un run `SUCCEEDED`,
des zones, les agrégats demande/performance/OD, une prévision 24 h rétrospective
2025 pour deux zones (dont une sans observation) et des heures absentes.

La base `nyc_mobility` n'est jamais lue, écrite ni supprimée. Le script refuse
tout nom de base non préfixé par `nyc_mobility_e2e_` ou `nyc_mobility_it_`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_DATASET_VERSION = "yellow_2025_v001"
RUN_ID = "run_e2e_fixture"
ALLOWED_DB_PREFIXES = ("nyc_mobility_e2e_", "nyc_mobility_it_")

ZONES = [
    {"_id": 1, "location_id": 1, "borough": "EWR", "zone": "Newark Airport", "service_zone": "EWR"},
    {"_id": 4, "location_id": 4, "borough": "Manhattan", "zone": "Alphabet City", "service_zone": "Yellow Zone"},
    {"_id": 10, "location_id": 10, "borough": "Queens", "zone": "Astoria", "service_zone": "Boro Zone"},
    {"_id": 132, "location_id": 132, "borough": "Queens", "zone": "JFK Airport", "service_zone": "Airports"},
    {"_id": 161, "location_id": 161, "borough": "Manhattan", "zone": "Midtown Center", "service_zone": "Yellow Zone"},
    {"_id": 237, "location_id": 237, "borough": "Manhattan", "zone": "Upper East Side South", "service_zone": "Yellow Zone"},
]
ZONE_FACTORS = {1: 2, 4: 12, 10: 8, 132: 20, 161: 45, 237: 18}
FORECAST_ZONES = (161, 4)
FORECAST_DATE = datetime(2025, 11, 1)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_db_name(db_name: str) -> None:
    if not db_name.startswith(ALLOWED_DB_PREFIXES) or db_name == "nyc_mobility":
        raise ValueError(
            f"Nom de base refusé: {db_name!r} "
            f"(préfixes autorisés: {', '.join(ALLOWED_DB_PREFIXES)})"
        )


def drop_fixture(client, db_name: str) -> None:
    _safe_db_name(db_name)
    client.drop_database(db_name)


def _hourly_demand_count(zone: int, hour: int, day: int) -> int:
    factor = ZONE_FACTORS[zone]
    peak = 2 if 7 <= hour <= 9 or 16 <= hour <= 19 else 1
    day_factor = 1 + (day % 3)
    return max(1, int(round(factor * peak * day_factor * (0.6 + (hour % 5) * 0.1))))


def seed_fixture(
    db,
    *,
    dataset_version: str = DEFAULT_DATASET_VERSION,
    run_id: str = RUN_ID,
    extra_forecast_model: bool = False,
) -> dict[str, Any]:
    """Insère un jeu de données minimal, déterministe et idempotent."""
    for collection in (
        "zones",
        "pipeline_runs",
        "demand_hourly_zone",
        "performance_hourly_zone",
        "od_flows",
        "forecast_hourly_zone",
    ):
        db[collection].delete_many({})

    db.zones.insert_many([dict(zone) for zone in ZONES])
    db.pipeline_runs.insert_one(
        {
            "_id": run_id,
            "run_id": run_id,
            "dataset_version": dataset_version,
            "status": "SUCCEEDED",
            "started_at": "2026-01-05T00:00:00Z",
            "completed_at": "2026-01-05T00:02:00Z",
            "code_version": "e2e-fixture",
            "config_hash": "fixture",
            "input_files": 1,
            "raw_rows": 1000,
            "valid_rows": 1000,
            "flagged_rows": 10,
            "rejected_rows": 0,
            "notes": "Fixture E2E déterministe — aucune donnée de production.",
        }
    )

    demand_docs: list[dict[str, Any]] = []
    performance_docs: list[dict[str, Any]] = []
    start = datetime(2025, 1, 1)
    for day_offset in range(7):
        day = start + timedelta(days=day_offset)
        for hour in range(24):
            hour_start = (day + timedelta(hours=hour)).strftime("%Y-%m-%dT%H:%M:%S")
            for zone in ZONE_FACTORS:
                # Cellules volontairement absentes (jamais assimilées à zéro).
                if zone == 1 and (hour + day_offset) % 6 != 0:
                    continue
                if (zone + hour + day_offset) % 11 == 0:
                    continue
                count = _hourly_demand_count(zone, hour, day_offset)
                demand_docs.append(
                    {
                        "_id": f"{dataset_version}|{hour_start}|{zone}",
                        "dataset_version": dataset_version,
                        "run_id": run_id,
                        "hour_start": hour_start,
                        "timezone": "America/New_York",
                        "pickup_location_id": zone,
                        "pickup_count": count,
                    }
                )
                distance = round(count * 2.1, 3)
                duration = round(count * 12.5, 3)
                speed_valid = 0 if (hour + day_offset) % 7 == 0 else count
                speed_sum = round(speed_valid * 9.5, 3) if speed_valid else 0.0
                performance_docs.append(
                    {
                        "_id": f"{dataset_version}|{hour_start}|{zone}",
                        "dataset_version": dataset_version,
                        "run_id": run_id,
                        "hour_start": hour_start,
                        "timezone": "America/New_York",
                        "pickup_location_id": zone,
                        "trip_count": count,
                        "sum_duration_min": duration,
                        "mean_duration_min": round(duration / count, 6),
                        "median_duration_min": None,
                        "sum_distance_mi": distance,
                        "mean_distance_mi": round(distance / count, 6),
                        "speed_valid_count": speed_valid,
                        "sum_speed_mph": speed_sum,
                        "mean_speed_mph": round(speed_sum / speed_valid, 6) if speed_valid else None,
                        "flagged_count": count // 20,
                    }
                )

    # Observation du 2025-11-01 pour la zone 161 : heures 0..23 sauf l'heure 5
    # (comparaison Forecast avec une heure sans observation). Zone 4 : aucune
    # observation à cette date (cas « absence d'observation Forecast »).
    for hour in range(24):
        if hour == 5:
            continue
        hour_start = (FORECAST_DATE + timedelta(hours=hour)).strftime("%Y-%m-%dT%H:%M:%S")
        count = 10 + (hour % 7) * 4
        demand_docs.append(
            {
                "_id": f"{dataset_version}|{hour_start}|161",
                "dataset_version": dataset_version,
                "run_id": run_id,
                "hour_start": hour_start,
                "timezone": "America/New_York",
                "pickup_location_id": 161,
                "pickup_count": count,
            }
        )

    db.demand_hourly_zone.insert_many(demand_docs)
    db.performance_hourly_zone.insert_many(performance_docs)

    od_docs: list[dict[str, Any]] = []
    zone_ids = [zone["location_id"] for zone in ZONES]
    for day_offset in range(7):
        day = start + timedelta(days=day_offset)
        day_start = day.strftime("%Y-%m-%dT00:00:00")
        for origin in zone_ids:
            for dest in zone_ids:
                if origin == dest:
                    continue
                trip_count = 1 + ((origin + dest + day_offset * 3) % 47)
                od_docs.append(
                    {
                        "_id": f"{dataset_version}|{day_start}|{origin}|{dest}",
                        "dataset_version": dataset_version,
                        "run_id": run_id,
                        "period_start": day_start,
                        "period_grain": "day",
                        "timezone": "America/New_York",
                        "pickup_location_id": origin,
                        "dropoff_location_id": dest,
                        "trip_count": trip_count,
                    }
                )
    db.od_flows.insert_many(od_docs)

    forecast_docs: list[dict[str, Any]] = []
    generated_at = "2026-01-05T00:05:00Z"
    forecast_timestamp = "2026-01-05T00:05:00Z"
    v1_params = {
        "alpha_zone_hour": 1.0,
        "alpha_zone_hour_dow": 1.0,
        "weekly_lag_weight": 0.3,
        "lag_hours": 168,
    }
    v2_params = {
        **v1_params,
        "profile_weight": 0.6,
        "lag24_weight": 0.1,
        "lag168_weight": 0.3,
        "fallback_policy": "renormalisation sur composantes disponibles, sinon profil",
    }
    models = [
        (
            "seasonal_blend_v1",
            "seasonal_profile_blend",
            forecast_timestamp,
            1.0,
            v1_params,
        ),
    ]
    if extra_forecast_model:
        models.append(
            (
                "seasonal_blend_v2",
                "seasonal_two_lag_blend",
                "2026-01-06T00:05:00Z",
                1.15,
                v2_params,
            )
        )
    for model_version, model_type, model_timestamp, scale, model_params in models:
        for zone in FORECAST_ZONES:
            base = 30 if zone == 161 else 8
            for hour in range(24):
                target = FORECAST_DATE + timedelta(hours=hour)
                target_hour = target.strftime("%Y-%m-%dT%H:%M:%S")
                predicted = round(
                    max(0.0, (base + (hour % 7) * 3.5) * scale),
                    3,
                )
                forecast_docs.append(
                    {
                        "_id": (
                            f"{dataset_version}|{model_version}|"
                            f"{target_hour[:16]}|{zone}"
                        ),
                        "dataset_version": dataset_version,
                        "run_id": run_id,
                        "model_version": model_version,
                        "model_type": model_type,
                        "forecast_origin": "2025-10-31T23:00:00",
                        "forecast_timestamp": model_timestamp,
                        "generated_at": generated_at,
                        "target_hour": target_hour,
                        "horizon_hour": hour + 1,
                        "pickup_location_id": zone,
                        "predicted_pickups": predicted,
                        "timezone": "America/New_York",
                        "training_start": "2025-01-01T00:00:00",
                        "training_end": "2025-08-31T23:00:00",
                        "model_params": dict(model_params),
                    }
                )
    db.forecast_hourly_zone.insert_many(forecast_docs)
    db.forecast_hourly_zone.create_index(
        [("dataset_version", 1), ("model_version", 1), ("pickup_location_id", 1), ("target_hour", 1)],
        unique=True,
        name="forecast_unique_logical_key",
    )
    db.forecast_hourly_zone.create_index(
        [("dataset_version", 1), ("run_id", 1), ("model_version", 1), ("target_hour", 1), ("pickup_location_id", 1)],
        name="forecast_query_by_run_target",
    )
    db.forecast_hourly_zone.create_index(
        [("dataset_version", 1), ("run_id", 1), ("forecast_timestamp", -1), ("model_version", -1)],
        name="forecast_latest_model",
    )
    db.demand_hourly_zone.create_index(
        [("dataset_version", 1), ("pickup_location_id", 1), ("hour_start", 1)], unique=True
    )
    db.demand_hourly_zone.create_index([("dataset_version", 1), ("hour_start", 1)])
    db.performance_hourly_zone.create_index(
        [("dataset_version", 1), ("pickup_location_id", 1), ("hour_start", 1)], unique=True
    )
    db.performance_hourly_zone.create_index([("dataset_version", 1), ("hour_start", 1)])
    db.od_flows.create_index(
        [
            ("dataset_version", 1),
            ("period_grain", 1),
            ("period_start", 1),
            ("pickup_location_id", 1),
            ("dropoff_location_id", 1),
        ],
        unique=True,
    )
    db.pipeline_runs.create_index([("status", 1), ("started_at", -1)])
    db.zones.create_index([("borough", 1)])

    return {
        "db_name": db.name,
        "dataset_version": dataset_version,
        "run_id": run_id,
        "counts": {
            "zones": db.zones.count_documents({}),
            "pipeline_runs": db.pipeline_runs.count_documents({}),
            "demand_hourly_zone": db.demand_hourly_zone.count_documents({}),
            "performance_hourly_zone": db.performance_hourly_zone.count_documents({}),
            "od_flows": db.od_flows.count_documents({}),
            "forecast_hourly_zone": db.forecast_hourly_zone.count_documents({}),
        },
        "forecast_models": [model[0] for model in models],
        "forecast_zones": list(FORECAST_ZONES),
        "forecast_date": FORECAST_DATE.strftime("%Y-%m-%d"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db",
        default=f"nyc_mobility_e2e_{uuid.uuid4().hex[:10]}",
        help="Base cible (doit commencer par nyc_mobility_e2e_ ou nyc_mobility_it_)",
    )
    parser.add_argument(
        "--dataset-version",
        default=os.environ.get("NYC_DATASET_VERSION", DEFAULT_DATASET_VERSION),
    )
    parser.add_argument("--extra-forecast-model", action="store_true")
    parser.add_argument("--drop", action="store_true", help="Supprime la base cible au lieu de la créer")
    args = parser.parse_args()

    _safe_db_name(args.db)
    from pymongo import MongoClient

    mongo_uri = os.environ.get("NYC_MONGODB_URI", "mongodb://127.0.0.1:27017")
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
        if args.drop:
            drop_fixture(client, args.db)
            print(json.dumps({"dropped": args.db}))
            return 0
        summary = seed_fixture(
            client[args.db],
            dataset_version=args.dataset_version,
            extra_forecast_model=args.extra_forecast_model,
        )
        summary["seeded_at"] = _utc_now_iso()
    finally:
        client.close()
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
