from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from src.core.config import Settings
from src.core.errors import AppError
from src.schemas.api import (
    OBSERVED_DEMAND_WARNING,
    DataPeriod,
    DemandHourlyRow,
    Envelope,
    Meta,
    OverviewData,
)
from src.services.analytics_service import AnalyticsService
from src.services.catalog_service import CatalogService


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

    def list_zones(self) -> list[dict]:
        return list(self.zones)


@dataclass
class FakeAnalyticsRepository:
    demand_hourly: list[dict] = field(default_factory=list)
    demand_daily: list[dict] = field(default_factory=list)
    performance_hourly: list[dict] = field(default_factory=list)
    performance_daily: list[dict] = field(default_factory=list)
    od_rows: list[dict] = field(default_factory=list)
    od_total: int = 0
    demand_totals: dict = field(default_factory=lambda: {"pickups_total": 0})
    previous_demand_totals: dict = field(default_factory=lambda: {"pickups_total": 0})
    performance_totals: dict = field(default_factory=lambda: {
        "trips_total": 0,
        "sum_duration_min": 0.0,
        "sum_distance_mi": 0.0,
        "speed_valid_count": 0,
        "sum_speed_mph": 0.0,
        "flagged_count": 0,
    })
    calls: list[tuple] = field(default_factory=list)
    demand_totals_sequence: list[dict] = field(default_factory=list)

    def find_demand_hourly(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("find_demand_hourly", dataset_version, run_id, zone_ids))
        return list(self.demand_hourly)

    def aggregate_demand_daily(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("aggregate_demand_daily", dataset_version, run_id, zone_ids))
        return list(self.demand_daily)

    def aggregate_demand_totals(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("aggregate_demand_totals", dataset_version, run_id, zone_ids))
        if self.demand_totals_sequence:
            return self.demand_totals_sequence.pop(0)
        return dict(self.demand_totals)

    def find_performance_hourly(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("find_performance_hourly", dataset_version, run_id, zone_ids))
        return list(self.performance_hourly)

    def aggregate_performance_daily(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("aggregate_performance_daily", dataset_version, run_id, zone_ids))
        return list(self.performance_daily)

    def aggregate_performance_totals(self, dataset_version, run_id, start, end, zone_ids):
        self.calls.append(("aggregate_performance_totals", dataset_version, run_id, zone_ids))
        return dict(self.performance_totals)

    def find_od_page(
        self, dataset_version, run_id, start, end, origin, dest, limit, page
    ):
        self.calls.append(
            ("find_od_page", dataset_version, run_id, origin, dest, limit, page)
        )
        return list(self.od_rows), self.od_total


ZONES = [
    {"location_id": 1, "borough": "EWR", "zone": "Newark Airport", "service_zone": "EWR"},
    {"location_id": 4, "borough": "Manhattan", "zone": "Alphabet City", "service_zone": "Yellow Zone"},
    {"location_id": 161, "borough": "Manhattan", "zone": "Midtown Center", "service_zone": "Yellow Zone"},
    {"location_id": 236, "borough": "Manhattan", "zone": "Upper East Side South", "service_zone": "Yellow Zone"},
]
SETTINGS = Settings(dataset_version="yellow_2025_v001")
ACTIVE_RUN = {
    "run_id": "run_active",
    "dataset_version": "yellow_2025_v001",
    "status": "SUCCEEDED",
}


def make_service(analytics=None, runs=None):
    analytics = analytics or FakeAnalyticsRepository()
    runs = runs or FakeRunsRepository(active_run=ACTIVE_RUN)
    service = AnalyticsService(
        analytics, runs, FakeZonesRepository(ZONES), SETTINGS
    )
    return service, analytics, runs


def test_no_active_run_is_explicit_404() -> None:
    service, _, _ = make_service(runs=FakeRunsRepository(active_run=None))
    with pytest.raises(AppError) as exc:
        service.overview("2025-01-01", "2025-01-02")
    assert exc.value.status_code == 404
    assert exc.value.code == "NO_ACTIVE_RUN"
    assert exc.value.details == {"dataset_version": "yellow_2025_v001"}


def test_analytics_calls_are_scoped_to_active_run_only() -> None:
    analytics = FakeAnalyticsRepository(demand_hourly=[{
        "hour_start": "2025-01-02T08:00:00",
        "pickup_location_id": 161,
        "pickup_count": 12,
    }])
    service, analytics, _ = make_service(analytics=analytics)
    envelope = service.demand("2025-01-02", "2025-01-02", zone_id=161)
    assert envelope.meta.run_id == "run_active"
    assert envelope.meta.dataset_version == "yellow_2025_v001"
    assert envelope.meta.cached is False
    assert envelope.meta.warnings == [OBSERVED_DEMAND_WARNING]
    assert envelope.meta.data_period is not None
    dumped = envelope.model_dump(mode="json", by_alias=True)
    assert dumped["meta"]["data_period"] == {
        "from": "2025-01-02", "to": "2025-01-02"
    }
    assert dumped["filters"] == {
        "from": "2025-01-02", "to": "2025-01-02",
        "granularity": "hour", "zone_id": 161,
    }
    assert dumped["data"] == [{
        "hour_start": "2025-01-02T08:00:00",
        "pickup_location_id": 161,
        "pickup_count": 12,
    }]
    method, dataset_version, run_id, zone_ids = analytics.calls[0]
    assert method == "find_demand_hourly"
    assert dataset_version == "yellow_2025_v001"
    assert run_id == "run_active"
    assert zone_ids == [161]


def test_borough_filter_resolves_reference_case_insensitively() -> None:
    analytics = FakeAnalyticsRepository()
    service, analytics, _ = make_service(analytics=analytics)
    envelope = service.demand("2025-01-02", "2025-01-02", borough="  MANHATTAN ")
    assert envelope.filters["borough"] == "manhattan"
    assert analytics.calls[0][3] == [4, 161, 236]


def test_unknown_zone_in_reference_is_404_and_out_of_range_is_400() -> None:
    service, _, _ = make_service()
    with pytest.raises(AppError) as exc:
        service.demand("2025-01-02", "2025-01-02", zone_id=200)
    assert exc.value.status_code == 404
    assert exc.value.code == "ZONE_NOT_FOUND"
    with pytest.raises(AppError) as exc:
        service.demand("2025-01-02", "2025-01-02", zone_id=266)
    assert exc.value.status_code == 400


def test_performance_day_recomputes_means_from_sums_and_counts() -> None:
    analytics = FakeAnalyticsRepository(performance_daily=[{
        "day_start": "2025-01-02",
        "pickup_location_id": 161,
        "trip_count": 4,
        "sum_duration_min": 40.0,
        "sum_distance_mi": 12.0,
        "speed_valid_count": 2,
        "sum_speed_mph": 30.0,
        "flagged_count": 1,
    }])
    service, _, _ = make_service(analytics=analytics)
    envelope = service.performance(
        "2025-01-02", "2025-01-02", zone_id=161, granularity="day"
    )
    row = envelope.data[0]
    assert row.trip_count == 4
    assert row.mean_duration_min == 10.0
    assert row.mean_distance_mi == 3.0
    assert row.mean_speed_mph == 15.0
    assert row.median_duration_min is None
    dumped = envelope.model_dump(mode="json", by_alias=True)
    assert dumped["data"][0]["median_duration_min"] is None
    assert dumped["data"][0]["day_start"] == "2025-01-02"


def test_overview_computes_indicators_and_comparison_from_active_run_totals() -> None:
    analytics = FakeAnalyticsRepository()
    analytics.demand_totals_sequence = [
        {"pickups_total": 150},
        {"pickups_total": 100},
    ]
    analytics.performance_totals = {
        "trips_total": 10,
        "sum_duration_min": 200.0,
        "sum_distance_mi": 50.0,
        "speed_valid_count": 4,
        "sum_speed_mph": 60.0,
        "flagged_count": 2,
    }
    service, _, _ = make_service(analytics=analytics)
    envelope = service.overview("2025-01-08", "2025-01-14")
    row = envelope.data[0]
    assert row.pickups_total == 150
    assert row.trips_total == 10
    assert row.mean_duration_min == 20.0
    assert row.mean_distance_mi == 5.0
    assert row.mean_speed_mph == 15.0
    assert row.median_duration_min is None
    assert row.comparison.previous_pickups == 100
    assert row.comparison.variation_pct == 50.0
    assert row.comparison.reference_period.from_ == "2025-01-01"
    assert row.comparison.reference_period.to == "2025-01-07"
    assert all(call[2] == "run_active" for call in analytics.calls)


def test_overview_masks_variation_below_threshold_and_zero_reference() -> None:
    analytics = FakeAnalyticsRepository()
    analytics.demand_totals_sequence = [{"pickups_total": 50}, {"pickups_total": 10}]
    service, _, _ = make_service(analytics=analytics)
    row = service.overview("2025-01-02", "2025-01-02").data[0]
    assert row.comparison.previous_pickups == 10
    assert row.comparison.variation_pct is None
    assert row.comparison.variation_pct_masked is True

    analytics.demand_totals_sequence = [{"pickups_total": 50}, {"pickups_total": 0}]
    row = service.overview("2025-01-02", "2025-01-02").data[0]
    assert row.comparison.previous_pickups == 0
    assert row.comparison.variation_pct is None
    assert row.comparison.variation_pct_masked is False
    assert row.comparison.mask_reason == "REFERENCE_ZERO"


def test_od_flows_pagination_and_bounds() -> None:
    analytics = FakeAnalyticsRepository(
        od_rows=[{
            "period_start": "2025-01-02T00:00:00",
            "pickup_location_id": 4,
            "dropoff_location_id": 10,
            "trip_count": 2,
        }],
        od_total=3,
    )
    service, analytics, _ = make_service(analytics=analytics)
    envelope = service.od_flows(
        "2025-01-02", "2025-01-02", origin_zone_id=4, limit=1, page=2
    )
    assert envelope.meta.pagination is not None
    assert envelope.meta.pagination.model_dump() == {
        "page": 2, "limit": 1, "total_items": 3, "total_pages": 3,
        "has_next": True, "has_previous": True,
    }
    assert envelope.filters["page"] == 2
    assert analytics.calls[-1] == (
        "find_od_page", "yellow_2025_v001", "run_active", 4, None, 1, 2
    )
    with pytest.raises(AppError):
        service.od_flows("2025-01-02", "2025-01-02", limit=501)
    with pytest.raises(AppError):
        service.od_flows("2025-01-02", "2025-01-02", page=101)


def test_catalog_services_serialize_envelopes_with_warning() -> None:
    runs = FakeRunsRepository(
        active_run=ACTIVE_RUN,
        runs=[{
            "run_id": "run_active", "dataset_version": "yellow_2025_v001",
            "status": "SUCCEEDED", "started_at": "2026-01-01T00:00:00Z",
        }],
    )
    catalog = CatalogService(runs, FakeZonesRepository(ZONES), SETTINGS)
    runs_envelope = catalog.list_runs(limit=5)
    assert runs_envelope.filters == {"limit": 5}
    assert runs_envelope.data[0].run_id == "run_active"
    zones_envelope = catalog.list_zones()
    assert [zone.location_id for zone in zones_envelope.data] == [1, 4, 161, 236]
    assert zones_envelope.meta.warnings == [OBSERVED_DEMAND_WARNING]

    meta = Meta(
        dataset_version="yellow_2025_v001",
        run_id="run_active",
        generated_at="2026-01-01T00:00:00Z",
        data_period=DataPeriod(from_="2025-01-01", to="2025-01-01"),
        warnings=[OBSERVED_DEMAND_WARNING],
    )
    envelope = Envelope[DemandHourlyRow](
        meta=meta,
        filters={"from": "2025-01-01"},
        data=[DemandHourlyRow(
            hour_start="2025-01-01T00:00:00",
            pickup_location_id=1,
            pickup_count=2,
        )],
    )
    dumped = envelope.model_dump(mode="json", by_alias=True)
    assert dumped["meta"]["data_period"]["from"] == "2025-01-01"
    assert dumped["meta"]["warnings"] == [OBSERVED_DEMAND_WARNING]
    assert dumped["data"][0]["pickup_count"] == 2
