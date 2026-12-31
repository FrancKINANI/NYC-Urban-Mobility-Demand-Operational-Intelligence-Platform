"""Application FastAPI : cycle de vie MongoDB, CORS restreint, erreurs structurées."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.api.routes import router
from src.cache import RedisCache
from src.core.config import Settings
from src.core.db import MongoConnection
from src.core.errors import AppError, error_payload
from src.repositories.analytics_repository import AnalyticsRepository
from src.repositories.forecast_repository import ForecastRepository
from src.repositories.runs_repository import RunsRepository
from src.repositories.zones_repository import ZonesRepository
from src.services.analytics_service import AnalyticsService
from src.services.catalog_service import CatalogService

logger = logging.getLogger("nyc_mobility.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    mongo = MongoConnection(settings)
    app.state.mongo = mongo
    cache = RedisCache(settings)
    app.state.cache = cache
    database = mongo.database
    runs_repository = RunsRepository(database)
    zones_repository = ZonesRepository(database)
    app.state.catalog_service = CatalogService(
        runs_repository, zones_repository, settings
    )
    app.state.analytics_service = AnalyticsService(
        AnalyticsRepository(database),
        runs_repository,
        zones_repository,
        settings,
        cache=cache,
        forecast_repository=ForecastRepository(database),
    )
    try:
        yield
    finally:
        cache.close()
        mongo.close()


def _validation_details(exc: RequestValidationError) -> dict:
    errors = []
    for item in exc.errors():
        location = ".".join(str(part) for part in item.get("loc", ()))
        errors.append(
            {
                "field": location,
                "reason": item.get("type", "invalid"),
                "message": item.get("msg", "Valeur invalide"),
            }
        )
    return {"errors": errors}


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or Settings.from_env()
    app = FastAPI(
        title="NYC Urban Mobility Intelligence API",
        version="0.1.0",
        description=(
            "API analytique en lecture seule — cache-aside Redis (D-10), "
            "fallback MongoDB, prévisions horaires par zone (D-11)."
        ),
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_payload())

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content=error_payload(
                "INVALID_PARAMETER",
                "Paramètres invalides.",
                _validation_details(exc),
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(
        _: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        if exc.status_code == 404:
            code, message = "NOT_FOUND", "Ressource introuvable."
        elif exc.status_code == 405:
            code, message = "METHOD_NOT_ALLOWED", "Méthode HTTP non autorisée."
        else:
            code, message = "HTTP_ERROR", "Erreur HTTP."
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(code, message, {}),
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Erreur interne non gérée", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content=error_payload("INTERNAL_ERROR", "Erreur interne du serveur.", {}),
        )

    app.include_router(router)
    return app


app = create_app()
