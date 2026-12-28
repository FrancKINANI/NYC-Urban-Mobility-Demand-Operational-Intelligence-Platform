"""Profilage incrémental par lots (aucune accumulation de lignes en RAM).

Le profileur couvre les comptages nulls, les bornes min/max des colonnes numériques
et temporelles, et les comptages des zones 264/265 pour `pickup_location_id` /
`dropoff_location_id`. Les distributions détaillées et les doublons exacts restent
fournis par le profilage DuckDB complet du 2026-12-22 (`scripts/profile_data.py`).
"""
from __future__ import annotations

from typing import Any, Iterable

import pyarrow as pa
import pyarrow.compute as pc

from src.quality.canonical import staging_schema


def _scalar_to_json(value: Any, dtype: pa.DataType) -> Any:
    if value is None:
        return None
    if pa.types.is_timestamp(dtype):
        py_value = value.as_py() if hasattr(value, "as_py") else value
        if py_value is None:
            return None
        return py_value.isoformat(sep="T")
    if hasattr(value, "as_py"):
        return value.as_py()
    return value


class BatchProfiler:
    """Accumule des statistiques déterministes lot par lot."""

    def __init__(self, expected_schema: pa.Schema | None = None) -> None:
        self.expected_schema = expected_schema or staging_schema()
        self.rows = 0
        self._order: list[str] = [field.name for field in self.expected_schema]
        self._nulls: dict[str, int] = {name: 0 for name in self._order}
        self._dtypes: dict[str, pa.DataType] = {
            field.name: field.type for field in self.expected_schema
        }
        self._mins: dict[str, Any] = {name: None for name in self._order}
        self._maxs: dict[str, Any] = {name: None for name in self._order}
        self.zone_counts: dict[str, dict[str, int]] = {
            "pickup_location_id": {"264": 0, "265": 0},
            "dropoff_location_id": {"264": 0, "265": 0},
        }

    def update(self, batch: pa.RecordBatch) -> None:
        if batch.schema != self.expected_schema:
            raise ValueError("Schéma du lot incompatible avec le profileur")
        self.rows += batch.num_rows
        for name in self._order:
            column = batch.column(name)
            dtype = self._dtypes[name]
            self._nulls[name] += column.null_count
            if (pa.types.is_integer(dtype) or pa.types.is_floating(dtype) or pa.types.is_timestamp(dtype)):
                mm = pc.min_max(column)
                low = _scalar_to_json(mm["min"], dtype)
                high = _scalar_to_json(mm["max"], dtype)
                if low is not None and (self._mins[name] is None or low < self._mins[name]):
                    self._mins[name] = low
                if high is not None and (self._maxs[name] is None or high > self._maxs[name]):
                    self._maxs[name] = high
            if name in self.zone_counts:
                for zone in ("264", "265"):
                    equal = pc.equal(column, pa.scalar(int(zone), type=dtype))
                    self.zone_counts[name][zone] += pc.sum(pc.cast(equal, pa.int64())).as_py() or 0

    def result(self) -> dict[str, Any]:
        columns: dict[str, Any] = {}
        for name in self._order:
            dtype = self._dtypes[name]
            entry: dict[str, Any] = {
                "type": str(dtype),
                "null_count": self._nulls[name],
                "non_null_count": self.rows - self._nulls[name],
            }
            if (pa.types.is_integer(dtype) or pa.types.is_floating(dtype) or pa.types.is_timestamp(dtype)):
                entry["min"] = self._mins[name]
                entry["max"] = self._maxs[name]
            columns[name] = entry
        return {
            "rows": self.rows,
            "columns": columns,
            "zones_264_265": self.zone_counts,
        }


def profile_batches(batches: Iterable[pa.RecordBatch], schema: pa.Schema | None = None) -> dict[str, Any]:
    profiler = BatchProfiler(schema)
    for batch in batches:
        profiler.update(batch)
    return profiler.result()
