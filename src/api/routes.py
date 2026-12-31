"""Routes HTTP en lecture seule de l'API analytique."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from src.api.dependencies import get_analytics_service, get_catalog_service
from src.core.db import execute_mongo
from src.schemas.api import (
    DemandDailyRow,
    DemandHourlyRow,
    Envelope,
    ForecastRow,
    HealthResponse,
    OdFlowRow,
    OverviewData,
    PerformanceDailyRow,
    PerformanceHourlyRow,
    RunInfo,
    ZoneInfo,
)
from src.services.analytics_service import AnalyticsService
from src.services.catalog_service import CatalogService
from src.services.validation import OD_LIMIT_DEFAULT, RUNS_LIMIT_DEFAULT

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    execute_mongo(request.app.state.mongo.ping)
    redis_status = "ok" if request.app.state.cache.ping() else "unavailable"
    return HealthResponse(status="ok", mongodb="ok", redis=redis_status)


@router.get("/api/v1/meta/runs", response_model=Envelope[RunInfo])
def list_runs(
    limit: int = Query(RUNS_LIMIT_DEFAULT),
    service: CatalogService = Depends(get_catalog_service),
) -> Envelope[RunInfo]:
    return service.list_runs(limit=limit)


@router.get("/api/v1/zones", response_model=Envelope[ZoneInfo])
def list_zones(
    service: CatalogService = Depends(get_catalog_service),
) -> Envelope[ZoneInfo]:
    return service.list_zones()


@router.get("/api/v1/analytics/overview", response_model=Envelope[OverviewData])
def analytics_overview(
    from_: str = Query(..., alias="from"),
    to: str = Query(...),
    borough: str | None = Query(None),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Envelope[OverviewData]:
    return service.overview(from_raw=from_, to_raw=to, borough=borough)


@router.get(
    "/api/v1/analytics/demand",
    response_model=Envelope[DemandHourlyRow | DemandDailyRow],
)
def analytics_demand(
    from_: str = Query(..., alias="from"),
    to: str = Query(...),
    zone_id: int | None = Query(None),
    borough: str | None = Query(None),
    granularity: str = Query("hour"),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Envelope[DemandHourlyRow | DemandDailyRow]:
    return service.demand(
        from_raw=from_,
        to_raw=to,
        zone_id=zone_id,
        borough=borough,
        granularity=granularity,
    )


@router.get(
    "/api/v1/analytics/performance",
    response_model=Envelope[PerformanceHourlyRow | PerformanceDailyRow],
)
def analytics_performance(
    from_: str = Query(..., alias="from"),
    to: str = Query(...),
    zone_id: int | None = Query(None),
    borough: str | None = Query(None),
    granularity: str = Query("hour"),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Envelope[PerformanceHourlyRow | PerformanceDailyRow]:
    return service.performance(
        from_raw=from_,
        to_raw=to,
        zone_id=zone_id,
        borough=borough,
        granularity=granularity,
    )


@router.get("/api/v1/analytics/od-flows", response_model=Envelope[OdFlowRow])
def analytics_od_flows(
    from_: str = Query(..., alias="from"),
    to: str = Query(...),
    origin_zone_id: int | None = Query(None),
    dest_zone_id: int | None = Query(None),
    limit: int = Query(OD_LIMIT_DEFAULT),
    page: int = Query(1),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Envelope[OdFlowRow]:
    return service.od_flows(
        from_raw=from_,
        to_raw=to,
        origin_zone_id=origin_zone_id,
        dest_zone_id=dest_zone_id,
        limit=limit,
        page=page,
    )


@router.get("/api/v1/analytics/forecast", response_model=Envelope[ForecastRow])
def analytics_forecast(
    from_: str = Query(..., alias="from"),
    to: str = Query(...),
    zone_id: int | None = Query(None),
    model_version: str | None = Query(None),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Envelope[ForecastRow]:
    return service.forecast(
        from_raw=from_,
        to_raw=to,
        zone_id=zone_id,
        model_version=model_version,
    )
