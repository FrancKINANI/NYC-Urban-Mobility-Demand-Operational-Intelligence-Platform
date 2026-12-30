"""Mécanique de séparation valide/rejeté et réconciliation — sans règle métier.

Ce module ne contient **aucune règle qualité de production** (les règles D-05/D-06/D-14 sont
implémentées dans `src/quality/policy.py`).
Il fournit uniquement le contrat d'exécution :
- l'appelant fournit des masques booléens (un par code de rejet bloquant / flag non bloquant) ;
- chaque ligne harmonisée est classée dans exactement une sortie : valide ou rejetée ;
- une ligne rejetée porte au moins un motif ; un flag non bloquant ne s'applique qu'aux valides ;
- l'invariant `raw_rows == valid_rows + rejected_rows` est vérifié à chaque lot.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import pyarrow as pa
import pyarrow.compute as pc

from src.quality.canonical import staging_schema


class ReconciliationError(ValueError):
    """Échec de l'invariant de réconciliation des comptages."""


def clean_schema() -> pa.Schema:
    return pa.schema(
        [
            *staging_schema(),
            pa.field("quality_flags", pa.list_(pa.string()), nullable=False),
            pa.field("is_valid", pa.bool_(), nullable=False),
        ]
    )


def quarantine_schema() -> pa.Schema:
    return pa.schema(
        [
            *staging_schema(),
            pa.field("quarantine_reasons", pa.list_(pa.string()), nullable=False),
            pa.field("is_valid", pa.bool_(), nullable=False),
        ]
    )


def assert_reconciliation(raw_rows: int, valid_rows: int, rejected_rows: int) -> None:
    if raw_rows != valid_rows + rejected_rows:
        raise ReconciliationError(
            f"Réconciliation invalide : raw_rows={raw_rows} != "
            f"valid_rows={valid_rows} + rejected_rows={rejected_rows}"
        )


def _codes_per_row(n: int, masks: Mapping[str, pa.Array]) -> pa.ListArray:
    codes: list[list[str]] = [[] for _ in range(n)]
    for code, mask in masks.items():
        if not isinstance(mask, (pa.Array, pa.ChunkedArray)):
            raise TypeError(f"Masque {code!r} de type inattendu : {type(mask)!r}")
        if len(mask) != n:
            raise ValueError(f"Masque {code!r} de longueur {len(mask)} != {n}")
        if not pa.types.is_boolean(mask.type):
            raise ValueError(f"Masque {code!r} non booléen : {mask.type}")
        if mask.null_count:
            raise ValueError(f"Masque {code!r} contient des valeurs nulles")
        for raw_index in pc.indices_nonzero(mask).to_pylist():
            codes[int(raw_index)].append(code)
    return pa.array(codes, type=pa.list_(pa.string()))


@dataclass(frozen=True)
class PartitionResult:
    clean: pa.RecordBatch
    quarantine: pa.RecordBatch
    raw_rows: int
    valid_rows: int
    rejected_rows: int
    flagged_rows: int
    reason_counts: dict[str, int]
    flag_counts: dict[str, int]


def partition_batch(
    harmonized: pa.RecordBatch,
    *,
    blocking_masks: Mapping[str, pa.Array],
    flag_masks: Mapping[str, pa.Array] | None = None,
) -> PartitionResult:
    """Sépare un lot harmonisé en valides/rejetés selon des masques fournis par l'appelant."""
    if harmonized.schema != staging_schema():
        raise ValueError("Le lot à classifier doit respecter le schéma staging")
    n = harmonized.num_rows
    flag_masks = flag_masks or {}

    blocked = pa.array([False] * n, type=pa.bool_())
    for code, mask in blocking_masks.items():
        if not isinstance(mask, (pa.Array, pa.ChunkedArray)):
            raise TypeError(f"Masque {code!r} de type inattendu : {type(mask)!r}")
        if len(mask) != n:
            raise ValueError(f"Masque {code!r} de longueur {len(mask)} != {n}")
        if not pa.types.is_boolean(mask.type):
            raise ValueError(f"Masque {code!r} non booléen : {mask.type}")
        if mask.null_count:
            raise ValueError(f"Masque {code!r} contient des valeurs nulles")
        blocked = pc.or_(blocked, mask)

    reasons = _codes_per_row(n, blocking_masks)
    flags = _codes_per_row(n, flag_masks)

    has_reason = pc.greater(pc.list_value_length(reasons), 0)
    blocked_and_no_reason = pc.and_(blocked, pc.invert(has_reason))
    if pc.any(blocked_and_no_reason).as_py():
        raise AssertionError("Ligne bloquée sans motif de rejet")

    valid_mask = pc.invert(blocked)
    rejected_mask = blocked
    valid_rows = int(pc.sum(pc.cast(valid_mask, pa.int64())).as_py() or 0)
    rejected_rows = int(pc.sum(pc.cast(rejected_mask, pa.int64())).as_py() or 0)
    assert_reconciliation(n, valid_rows, rejected_rows)

    clean_base = harmonized.filter(valid_mask)
    quarantine_base = harmonized.filter(rejected_mask)

    flagged_valid_mask = pc.fill_null(pc.and_(valid_mask, pc.greater(pc.list_value_length(flags), 0)), False)
    flagged_rows = int(pc.sum(pc.cast(flagged_valid_mask, pa.int64())).as_py() or 0)

    clean = pa.RecordBatch.from_arrays(
        [
            *[clean_base.column(i) for i in range(clean_base.num_columns)],
            flags.filter(valid_mask),
            pa.repeat(pa.scalar(True, type=pa.bool_()), valid_rows),
        ],
        schema=clean_schema(),
    )
    quarantine = pa.RecordBatch.from_arrays(
        [
            *[quarantine_base.column(i) for i in range(quarantine_base.num_columns)],
            reasons.filter(rejected_mask),
            pa.repeat(pa.scalar(False, type=pa.bool_()), rejected_rows),
        ],
        schema=quarantine_schema(),
    )

    reason_counts = {
        code: int(pc.sum(pc.cast(mask, pa.int64())).as_py() or 0)
        for code, mask in blocking_masks.items()
    }
    # Les flags non bloquants ne comptent que sur les lignes valides (sous-ensemble de valid_rows).
    flag_counts = {}
    for code, mask in flag_masks.items():
        only_valid = pc.fill_null(pc.and_(mask, valid_mask), False)
        flag_counts[code] = int(pc.sum(pc.cast(only_valid, pa.int64())).as_py() or 0)

    return PartitionResult(
        clean=clean,
        quarantine=quarantine,
        raw_rows=n,
        valid_rows=valid_rows,
        rejected_rows=rejected_rows,
        flagged_rows=flagged_rows,
        reason_counts=reason_counts,
        flag_counts=flag_counts,
    )
