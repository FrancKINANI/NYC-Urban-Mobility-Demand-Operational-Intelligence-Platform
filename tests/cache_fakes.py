"""Faux clients Redis et dépôts en mémoire pour les tests unitaires du cache."""
from __future__ import annotations

from dataclasses import dataclass, field


class FakeRedisClient:
    """Client Redis en mémoire minimal (GET/SET/DELETE/TTL/PING), sans réseau."""

    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.expiries: dict[str, float | None] = {}
        self.now = 0.0
        self.ttl_calls: list[tuple[str, int | None]] = []
        self.get_calls: list[str] = []
        self.set_calls: list[str] = []
        self.delete_calls: list[str] = []
        self.ping_result = True
        self.fail_get = False
        self.fail_set = False
        self.fail_delete = False
        self.fail_ping = False
        self.closed = False

    def get(self, key: str) -> str | None:
        self.get_calls.append(key)
        if self.fail_get:
            raise ConnectionError("redis unavailable")
        expiry = self.expiries.get(key)
        if expiry is not None and self.now >= expiry:
            self.data.pop(key, None)
            self.expiries.pop(key, None)
            return None
        return self.data.get(key)

    def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self.set_calls.append(key)
        if self.fail_set:
            raise TimeoutError("redis write timeout")
        self.data[key] = value
        self.ttl_calls.append((key, ex))
        self.expiries[key] = None if ex is None else self.now + ex
        return True

    def delete(self, key: str) -> int:
        self.delete_calls.append(key)
        if self.fail_delete:
            raise ConnectionError("redis delete failed")
        removed = 1 if key in self.data else 0
        self.data.pop(key, None)
        self.expiries.pop(key, None)
        return removed

    def ping(self) -> bool:
        if self.fail_ping:
            raise ConnectionError("redis ping failed")
        return self.ping_result

    def close(self) -> None:
        self.closed = True


class FailingGetRedisClient(FakeRedisClient):
    def __init__(self) -> None:
        super().__init__()
        self.fail_get = True


class FailingSetRedisClient(FakeRedisClient):
    def __init__(self) -> None:
        super().__init__()
        self.fail_set = True


@dataclass
class FakeRunsRepository:
    active_run: dict | None
    runs: list[dict] = field(default_factory=list)
    calls: list[tuple[str, str]] = field(default_factory=list)

    def find_active_run(self, dataset_version: str) -> dict | None:
        self.calls.append(("find_active_run", dataset_version))
        return self.active_run

    def list_runs(self, limit: int) -> list[dict]:
        self.calls.append(("list_runs", str(limit)))
        return self.runs[:limit]


@dataclass
class FakeZonesRepository:
    zones: list[dict]
    calls: int = 0

    def list_zones(self) -> list[dict]:
        self.calls += 1
        return list(self.zones)


@dataclass
class FakeAnalyticsRepository:
    demand_hourly: list[dict] = field(default_factory=list)
    demand_totals: list[dict] = field(default_factory=list)
    performance_totals: dict = field(
        default_factory=lambda: {
            "trips_total": 0,
            "sum_duration_min": 0.0,
            "sum_distance_mi": 0.0,
            "speed_valid_count": 0,
            "sum_speed_mph": 0.0,
            "flagged_count": 0,
        }
    )
    od_rows: list[dict] = field(default_factory=list)
    od_total: int = 0
    calls: list[tuple] = field(default_factory=list)
    fail_demand: bool = False

    def find_demand_hourly(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("find_demand_hourly", dataset_version, run_id, zone_ids))
        if self.fail_demand:
            raise RuntimeError("analytics failure")
        return list(self.demand_hourly)

    def aggregate_demand_daily(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("aggregate_demand_daily", dataset_version, run_id, zone_ids))
        return list(self.demand_hourly)

    def aggregate_demand_totals(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("aggregate_demand_totals", dataset_version, run_id, zone_ids))
        if self.demand_totals:
            return dict(self.demand_totals.pop(0))
        return {"pickups_total": 0}

    def find_performance_hourly(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("find_performance_hourly", dataset_version, run_id, zone_ids))
        return []

    def aggregate_performance_daily(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("aggregate_performance_daily", dataset_version, run_id, zone_ids))
        return []

    def aggregate_performance_totals(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("aggregate_performance_totals", dataset_version, run_id, zone_ids))
        return dict(self.performance_totals)

    def find_od_page(self, dataset_version, run_id, start, end, origin, dest, limit, page):
        self.calls.append(("find_od_page", dataset_version, run_id, origin, dest, limit, page))
        return list(self.od_rows), self.od_total


ZONES = [
    {"location_id": 1, "borough": "EWR", "zone": "Newark Airport", "service_zone": "EWR"},
    {"location_id": 4, "borough": "Manhattan", "zone": "Alphabet City", "service_zone": "Yellow Zone"},
    {"location_id": 161, "borough": "Manhattan", "zone": "Midtown Center", "service_zone": "Yellow Zone"},
]

ACTIVE_RUN = {
    "run_id": "run_active",
    "dataset_version": "yellow_2025_v001",
    "status": "SUCCEEDED",
}


@dataclass
class FakeForecastRepository:
    latest_model_version: str | None = "seasonal_blend_v1"
    existing_model_versions: set[str] = field(
        default_factory=lambda: {"seasonal_blend_v1"}
    )
    rows: list[dict] = field(default_factory=list)
    calls: list[tuple] = field(default_factory=list)

    def find_latest_model_version(self, dataset_version: str, run_id: str) -> str | None:
        self.calls.append(("find_latest_model_version", dataset_version, run_id))
        return self.latest_model_version

    def model_version_exists(
        self, dataset_version: str, run_id: str, model_version: str
    ) -> bool:
        self.calls.append(
            ("model_version_exists", dataset_version, run_id, model_version)
        )
        return model_version in self.existing_model_versions

    def find_forecast(
        self,
        dataset_version: str,
        run_id: str,
        model_version: str,
        start_iso: str,
        end_exclusive_iso: str,
        zone_id: int | None,
    ) -> list[dict]:
        self.calls.append(
            (
                "find_forecast",
                dataset_version,
                run_id,
                model_version,
                start_iso,
                end_exclusive_iso,
                zone_id,
            )
        )
        result = []
        for row in self.rows:
            if not (start_iso <= row["target_hour"] < end_exclusive_iso):
                continue
            if zone_id is not None and row["pickup_location_id"] != zone_id:
                continue
            result.append(dict(row))
        return result
