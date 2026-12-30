"""Services de métadonnées système et référentiel des zones (lecture seule)."""
from __future__ import annotations

from datetime import datetime, timezone

from src.core.config import Settings
from src.repositories.runs_repository import RunsRepository
from src.repositories.zones_repository import ZonesRepository
from src.schemas.api import (
    OBSERVED_DEMAND_WARNING,
    Envelope,
    Meta,
    RunInfo,
    ZoneInfo,
)
from src.services.validation import (
    RUNS_LIMIT_DEFAULT,
    RUNS_LIMIT_MAX,
    validate_limit,
)


def generated_at_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class CatalogService:
    def __init__(
        self,
        runs_repository: RunsRepository,
        zones_repository: ZonesRepository,
        settings: Settings,
    ) -> None:
        self._runs = runs_repository
        self._zones = zones_repository
        self._settings = settings

    def list_runs(self, limit: int = RUNS_LIMIT_DEFAULT) -> Envelope[RunInfo]:
        validated_limit = validate_limit(limit, RUNS_LIMIT_MAX)
        rows = self._runs.list_runs(validated_limit)
        return Envelope[RunInfo](
            meta=Meta(
                dataset_version=None,
                run_id=None,
                generated_at=generated_at_utc(),
                cached=False,
                warnings=[OBSERVED_DEMAND_WARNING],
            ),
            filters={"limit": validated_limit},
            data=[RunInfo(**row) for row in rows],
        )

    def list_zones(self) -> Envelope[ZoneInfo]:
        rows = self._zones.list_zones()
        return Envelope[ZoneInfo](
            meta=Meta(
                dataset_version=self._settings.dataset_version,
                run_id=None,
                generated_at=generated_at_utc(),
                cached=False,
                warnings=[OBSERVED_DEMAND_WARNING],
            ),
            filters={},
            data=[ZoneInfo(**row) for row in rows],
        )
