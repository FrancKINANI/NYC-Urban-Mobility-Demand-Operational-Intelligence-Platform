"""Dépendances HTTP : accès aux services initialisés dans le cycle de vie de l'app."""
from __future__ import annotations

from fastapi import Request

from src.services.analytics_service import AnalyticsService
from src.services.catalog_service import CatalogService


def get_catalog_service(request: Request) -> CatalogService:
    return request.app.state.catalog_service


def get_analytics_service(request: Request) -> AnalyticsService:
    return request.app.state.analytics_service
