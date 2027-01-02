"""Tests unitaires de l'invalidation Redis ciblée (sans Redis réel)."""
from __future__ import annotations

from src.cache.maintenance import forecast_cache_pattern, invalidate_forecast_cache, invalidate_prefix


class FakeRedis:
    def __init__(self, keys: list[str]) -> None:
        self.store = set(keys)
        self.deleted_calls: list[list[str]] = []

    def scan_iter(self, match: str = "*", count: int = 10):
        prefix = match.rstrip("*")
        del count
        for key in sorted(self.store):
            if key.startswith(prefix):
                yield key

    def delete(self, *keys: str) -> int:
        self.deleted_calls.append(list(keys))
        removed = 0
        for key in keys:
            if key in self.store:
                self.store.remove(key)
                removed += 1
        return removed


def test_pattern_is_scoped_to_prefix_dataset_run_endpoint() -> None:
    pattern = forecast_cache_pattern("nyc-mob", "yellow_2025_v001", "run_active")
    assert pattern == "nyc-mob:yellow_2025_v001:run_active:forecast:*"


def test_invalidate_forecast_cache_deletes_only_targeted_keys() -> None:
    keys = [
        "nyc-mob:yellow_2025_v001:run_active:forecast:from=2025-11-01:model_version=seasonal_blend_v1:to=2025-11-01",
        "nyc-mob:yellow_2025_v001:run_active:forecast:from=2025-11-01:model_version=seasonal_blend_v2:to=2025-11-01",
        "nyc-mob:yellow_2025_v001:run_active:overview:from=2025-11-01",
        "nyc-mob:yellow_2025_v001:run_other:forecast:from=2025-11-01",
        "nyc-mob:other_dataset:run_active:forecast:from=2025-11-01",
        "other-prefix:yellow_2025_v001:run_active:forecast:from=2025-11-01",
    ]
    fake = FakeRedis(keys)
    result = invalidate_forecast_cache(
        fake,
        prefix="nyc-mob",
        dataset_version="yellow_2025_v001",
        run_id="run_active",
        batch_size=1,
    )
    assert result["matched"] == 2
    assert result["remaining"] == 0
    assert result["dry_run"] is False
    assert len(fake.store) == 4
    assert "nyc-mob:yellow_2025_v001:run_active:overview:from=2025-11-01" in fake.store
    assert "nyc-mob:yellow_2025_v001:run_other:forecast:from=2025-11-01" in fake.store
    assert all(len(call) <= 1 for call in fake.deleted_calls)
    assert result["operation"].startswith("SCAN + DEL")


def test_invalidate_forecast_cache_dry_run_changes_nothing() -> None:
    fake = FakeRedis(
        [
            "nyc-mob:dv:run:forecast:from=2025-11-01:model_version=v2:to=2025-11-01",
        ]
    )
    result = invalidate_forecast_cache(
        fake, prefix="nyc-mob", dataset_version="dv", run_id="run", dry_run=True
    )
    assert result["matched"] == 1
    assert result["remaining"] == 1
    assert len(fake.store) == 1
    assert fake.deleted_calls == []


def test_invalidate_prefix_isolated_fixture() -> None:
    fake = FakeRedis(["p1:a", "p1:b", "p2:c"])
    result = invalidate_prefix(fake, "p1")
    assert result["matched"] == 2
    assert fake.store == {"p2:c"}
