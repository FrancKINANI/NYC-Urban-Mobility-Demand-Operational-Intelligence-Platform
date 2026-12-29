"""Règles de qualité de production (D-05, D-06, D-14) et features de trajet.

Ce module implémente la politique décidée le 2026-12-29 :
- rejet minimal (timestamps obligatoires, dropoff < pickup, distance négative,
  zones absentes/hors 1..265, pickup hors période/mois du fichier) ;
- flags non bloquants (durée/distance nulle, extrêmes configurables, zones 264/265,
  montants négatifs, valeurs nulles, candidat doublon) ;
- features temporelles naïves en heure locale NYC (`America/New_York`, fall-back
  fusionné dans le bucket mural, aucune reconstruction UTC) et vitesse ;
- hash déterministe 128 bits des 20 champs canoniques pour le flag doublon
  (`DUPLICATE_CANDIDATE`), sans suppression automatique.

Aucune règle de décision n'est masquée : les seuils sont explicites dans
`QualityPolicy` et consignés dans le manifeste de run.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Mapping

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from src.quality.canonical import staging_schema

QUALITY_POLICY_VERSION = "quality_policy_d05_d06_d14_v1"
DUPLICATE_HASH_VERSION = "splitmix64_128_columns_v1"

TARGET_YEAR = 2025

# Codes de rejet (D-05, ordre stable pour les listes de motifs).
REJECTION_CODES = (
    "MISSING_PICKUP_TIMESTAMP",
    "MISSING_DROPOFF_TIMESTAMP",
    "DROPOFF_BEFORE_PICKUP",
    "NEGATIVE_DURATION",
    "NEGATIVE_DISTANCE",
    "MISSING_PICKUP_LOCATION",
    "MISSING_DROPOFF_LOCATION",
    "LOCATION_NOT_IN_LOOKUP",
    "PICKUP_OUTSIDE_TARGET_PERIOD",
)

# Codes de flags (D-05/D-14, ordre stable pour les listes quality_flags).
FLAG_CODES = (
    "ZERO_DURATION",
    "ZERO_DISTANCE",
    "EXTREME_DURATION",
    "EXTREME_DISTANCE",
    "EXTREME_SPEED",
    "UNKNOWN_ZONE_264",
    "OUTSIDE_NYC_265",
    "NEGATIVE_AMOUNT",
    "NULL_VALUE",
    "DUPLICATE_CANDIDATE",
)

CANONICAL_DATA_COLUMNS = (
    "vendor_id",
    "pickup_datetime",
    "dropoff_datetime",
    "passenger_count",
    "trip_distance_mi",
    "ratecode_id",
    "store_and_fwd_flag",
    "pickup_location_id",
    "dropoff_location_id",
    "payment_type",
    "fare_amount",
    "extra",
    "mta_tax",
    "tip_amount",
    "tolls_amount",
    "improvement_surcharge",
    "total_amount",
    "congestion_surcharge",
    "airport_fee",
    "cbd_congestion_fee",
)

FEATURE_FIELDS: tuple[tuple[str, pa.DataType], ...] = (
    ("duration_minutes", pa.float64()),
    ("estimated_speed_mph", pa.float64()),
    ("pickup_hour", pa.timestamp("us")),
    ("pickup_date", pa.date32()),
    ("pickup_dow", pa.int8()),
    ("pickup_month", pa.int8()),
)


@dataclass(frozen=True)
class QualityPolicy:
    """Seuils configurables D-05 (valeurs par défaut justifiées par le profilage 2025)."""

    target_year: int = TARGET_YEAR
    max_duration_min: float = 360.0  # 6 h, borne de mesure du profilage 2025
    max_distance_mi: float = 100.0
    max_speed_mph: float = 100.0
    location_min: int = 1
    location_max: int = 265
    # Champs sur lesquels NULL_VALUE est flaggé (tous les champs canoniques de données).
    null_flag_columns: tuple[str, ...] = field(default_factory=lambda: CANONICAL_DATA_COLUMNS)

    def config_dict(self) -> dict[str, Any]:
        return {
            "policy_version": QUALITY_POLICY_VERSION,
            "target_year": self.target_year,
            "max_duration_min": self.max_duration_min,
            "max_distance_mi": self.max_distance_mi,
            "max_speed_mph": self.max_speed_mph,
            "location_min": self.location_min,
            "location_max": self.location_max,
            "null_flag_columns": list(self.null_flag_columns),
            "duplicate_hash_version": DUPLICATE_HASH_VERSION,
            "duplicate_hash_columns": list(CANONICAL_DATA_COLUMNS),
            "duplicate_action": "flag_only_no_suppression",
            "timezone": "America/New_York",
            "dst_policy": "naive_local_wall_bucket_fallback_merged",
            "duration_unit": "minutes",
            "speed_unit": "mph",
            "speed_rule": "defined_if_duration_minutes>0_and_distance_mi>0",
            "pickup_dow_convention": "0=monday..6=sunday",
        }


def production_clean_schema() -> pa.Schema:
    """Schéma clean de production : staging (25) + 6 features + flags + is_valid."""
    return pa.schema(
        [
            *[field_ for field_ in staging_schema()],
            *[pa.field(name, dtype, nullable=True) for name, dtype in FEATURE_FIELDS],
            pa.field("quality_flags", pa.list_(pa.string()), nullable=False),
            pa.field("is_valid", pa.bool_(), nullable=False),
        ]
    )


def _filled_bool(mask: Any) -> pa.Array:
    return pc.fill_null(pc.cast(mask, pa.bool_()), False)


def _timestamp_has(mask: Any) -> pa.Array:
    return pc.fill_null(pc.cast(mask, pa.bool_()), False)


def _null_mask(column: pa.Array) -> pa.Array:
    return pc.is_null(column)


def _int_field(column: pa.Array) -> pa.Array:
    """Valeur int64 nullable d'un timestamp (microsecondes) pour calculs de durée."""
    return pc.cast(column, pa.int64())


def compute_features(harmonized: pa.RecordBatch) -> dict[str, pa.Array]:
    """Calcule les features déterministes de trajet/temps (D-06) hors staging."""
    pickup = harmonized.column("pickup_datetime")
    dropoff = harmonized.column("dropoff_datetime")
    distance = harmonized.column("trip_distance_mi")

    pickup_i = _int_field(pickup)
    dropoff_i = _int_field(dropoff)
    # pc.subtract propage les NULL ; 1 minute = 60 000 000 microsecondes.
    diff_us = pc.subtract(dropoff_i, pickup_i)
    duration_minutes = pc.divide(pc.cast(diff_us, pa.float64()), 60_000_000.0)

    has_duration = _filled_bool(
        pc.and_(pc.is_valid(duration_minutes), pc.greater(duration_minutes, 0.0))
    )
    has_distance = _filled_bool(pc.and_(pc.is_valid(distance), pc.greater(distance, 0.0)))
    speed_defined = pc.and_(has_duration, has_distance)
    speed = pc.divide(pc.multiply(pc.cast(distance, pa.float64()), 60.0), duration_minutes)
    estimated_speed_mph = pc.if_else(
        speed_defined, speed, pa.scalar(None, pa.float64())
    )

    pickup_hour = pc.floor_temporal(pickup, unit="hour")
    pickup_date = pc.cast(pickup, pa.date32())
    pickup_dow = pc.cast(pc.day_of_week(pickup), pa.int8())
    pickup_month = pc.cast(pc.month(pickup), pa.int8())

    return {
        "duration_minutes": duration_minutes,
        "estimated_speed_mph": estimated_speed_mph,
        "pickup_hour": pickup_hour,
        "pickup_date": pickup_date,
        "pickup_dow": pickup_dow,
        "pickup_month": pickup_month,
    }


def build_blocking_masks(
    harmonized: pa.RecordBatch,
    policy: QualityPolicy,
    expected_month: str | None = None,
) -> dict[str, pa.Array]:
    """Construit les masques booléens de rejet minimal (D-05/D-06)."""
    pickup = harmonized.column("pickup_datetime")
    dropoff = harmonized.column("dropoff_datetime")
    distance = harmonized.column("trip_distance_mi")
    pu = harmonized.column("pickup_location_id")
    do = harmonized.column("dropoff_location_id")

    pickup_valid = pc.is_valid(pickup)
    dropoff_valid = pc.is_valid(dropoff)
    both_valid = pc.and_(pickup_valid, dropoff_valid)

    duration_neg = _filled_bool(
        pc.and_(both_valid, pc.less(dropoff, pickup))
    )
    distance_neg = _filled_bool(
        pc.and_(pc.is_valid(distance), pc.less(distance, 0.0))
    )

    pu_missing = pc.is_null(pu)
    do_missing = pc.is_null(do)
    pu_out = _filled_bool(
        pc.and_(
            pc.is_valid(pu),
            pc.or_(
                pc.less(pu, pa.scalar(policy.location_min, pu.type)),
                pc.greater(pu, pa.scalar(policy.location_max, pu.type)),
            ),
        )
    )
    do_out = _filled_bool(
        pc.and_(
            pc.is_valid(do),
            pc.or_(
                pc.less(do, pa.scalar(policy.location_min, do.type)),
                pc.greater(do, pa.scalar(policy.location_max, do.type)),
            ),
        )
    )
    location_out = pc.or_(pu_out, do_out)

    year = pc.year(pickup)
    month = pc.month(pickup)
    outside = pc.and_(
        pc.is_valid(pickup),
        pc.not_equal(year, pa.scalar(policy.target_year, year.type)),
    )
    if expected_month is not None:
        # expected_month au format YYYY-MM.
        try:
            exp_year, exp_month = (int(part) for part in expected_month.split("-"))
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"expected_month invalide : {expected_month!r}") from exc
        if exp_year != policy.target_year:
            outside = pc.fill_null(pc.cast(outside, pa.bool_()), False)
        same_month = pc.and_(
            pc.equal(year, pa.scalar(exp_year, year.type)),
            pc.equal(month, pa.scalar(exp_month, month.type)),
        )
        outside_month = pc.and_(pc.is_valid(pickup), pc.invert(_filled_bool(same_month)))
        outside = pc.or_(_filled_bool(outside), outside_month)
    outside = _filled_bool(outside)

    masks: dict[str, pa.Array] = {
        "MISSING_PICKUP_TIMESTAMP": _filled_bool(pc.is_null(pickup)),
        "MISSING_DROPOFF_TIMESTAMP": _filled_bool(pc.is_null(dropoff)),
        "DROPOFF_BEFORE_PICKUP": duration_neg,
        "NEGATIVE_DURATION": duration_neg,
        "NEGATIVE_DISTANCE": distance_neg,
        "MISSING_PICKUP_LOCATION": _filled_bool(pu_missing),
        "MISSING_DROPOFF_LOCATION": _filled_bool(do_missing),
        "LOCATION_NOT_IN_LOOKUP": _filled_bool(location_out),
        "PICKUP_OUTSIDE_TARGET_PERIOD": outside,
    }
    return masks


def build_flag_masks(
    harmonized: pa.RecordBatch,
    policy: QualityPolicy,
    *,
    duplicate_mask: pa.Array | None = None,
) -> dict[str, pa.Array]:
    """Construit les masques de flags non bloquants (D-05/D-14)."""
    features = compute_features(harmonized)
    duration = features["duration_minutes"]
    speed = features["estimated_speed_mph"]
    distance = harmonized.column("trip_distance_mi")
    pu = harmonized.column("pickup_location_id")
    do = harmonized.column("dropoff_location_id")
    fare = harmonized.column("fare_amount")
    total = harmonized.column("total_amount")

    def cmp_gt(column: pa.Array, threshold: float) -> pa.Array:
        return _filled_bool(
            pc.and_(pc.is_valid(column), pc.greater(column, pa.scalar(threshold, column.type)))
        )

    def eq_int(column: pa.Array, value: int) -> pa.Array:
        return _filled_bool(pc.equal(column, pa.scalar(value, column.type)))

    zero_duration = _filled_bool(
        pc.and_(pc.is_valid(duration), pc.equal(duration, pa.scalar(0.0, pa.float64())))
    )
    zero_distance = _filled_bool(
        pc.and_(pc.is_valid(distance), pc.equal(distance, pa.scalar(0.0, pa.float64())))
    )
    extreme_duration = cmp_gt(duration, policy.max_duration_min)
    extreme_distance = cmp_gt(distance, policy.max_distance_mi)
    extreme_speed = cmp_gt(speed, policy.max_speed_mph)

    zone_264 = _filled_bool(pc.or_(eq_int(pu, 264), eq_int(do, 264)))
    zone_265 = _filled_bool(pc.or_(eq_int(pu, 265), eq_int(do, 265)))

    negative_amount = _filled_bool(
        pc.or_(
            pc.and_(pc.is_valid(fare), pc.less(fare, pa.scalar(0.0, fare.type))),
            pc.and_(pc.is_valid(total), pc.less(total, pa.scalar(0.0, total.type))),
        )
    )

    null_any = pa.array([False] * harmonized.num_rows, type=pa.bool_())
    for name in policy.null_flag_columns:
        null_any = pc.or_(null_any, pc.is_null(harmonized.column(name)))

    if duplicate_mask is None:
        duplicate = pa.array([False] * harmonized.num_rows, type=pa.bool_())
    else:
        if len(duplicate_mask) != harmonized.num_rows:
            raise ValueError("duplicate_mask de longueur incompatible")
        duplicate = _filled_bool(duplicate_mask)

    return {
        "ZERO_DURATION": zero_duration,
        "ZERO_DISTANCE": zero_distance,
        "EXTREME_DURATION": extreme_duration,
        "EXTREME_DISTANCE": extreme_distance,
        "EXTREME_SPEED": extreme_speed,
        "UNKNOWN_ZONE_264": zone_264,
        "OUTSIDE_NYC_265": zone_265,
        "NEGATIVE_AMOUNT": negative_amount,
        "NULL_VALUE": _filled_bool(null_any),
        "DUPLICATE_CANDIDATE": duplicate,
    }


# --- Hash déterministe 128 bits (D-14) -------------------------------------

_MASK64 = np.uint64(0xFFFFFFFFFFFFFFFF)
_C1 = np.uint64(0x9E3779B97F4A7C15)
_C2 = np.uint64(0xBF58476D1CE4E5B9)
_C3 = np.uint64(0x94D049BB133111EB)
_SEED1 = np.uint64(0x243F6A8885A308D3)
_SEED2 = np.uint64(0x13198A2E03707344)


def _splitmix64(x: np.ndarray) -> np.ndarray:
    with np.errstate(over="ignore"):
        x = np.asarray(x, dtype=np.uint64) + _C1
        x = (x ^ (x >> np.uint64(30))) * _C2
        x = (x ^ (x >> np.uint64(27))) * _C3
        x = x ^ (x >> np.uint64(31))
    return x


def _string_hash_pair(value: str | None) -> tuple[int, int]:
    if value is None:
        return 0, 0
    digest = hashlib.blake2b(value.encode("utf-8"), digest_size=16).digest()
    return int.from_bytes(digest[:8], "big"), int.from_bytes(digest[8:], "big")


def _column_value_words(column: pa.Array) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Retourne (v1, v2, null_mask) uint64/bool vectorisés pour une colonne."""
    n = len(column)
    dtype = column.type
    null_mask = np.asarray(pc.is_null(column).to_numpy(zero_copy_only=False), dtype=bool)

    if pa.types.is_string(dtype) or pa.types.is_large_string(dtype):
        encoded = pc.dictionary_encode(column)
        indices = encoded.indices
        indices_np = np.asarray(
            pc.fill_null(pc.cast(indices, pa.int64()), 0).to_numpy(zero_copy_only=False),
            dtype=np.int64,
        )
        dict_len = len(encoded.dictionary)
        if dict_len == 0:
            # Lot entièrement NULL (dictionnaire vide) : aucune valeur à hacher,
            # le masque de nullité distingue ces lignes des valeurs zéro.
            zeros = np.zeros(n, dtype=np.uint64)
            return zeros, zeros.copy(), null_mask
        mapping1 = np.zeros(dict_len, dtype=np.uint64)
        mapping2 = np.zeros(dict_len, dtype=np.uint64)
        for idx, val in enumerate(encoded.dictionary.to_pylist()):
            h1, h2 = _string_hash_pair(val)
            mapping1[idx] = np.uint64(h1 & 0xFFFFFFFFFFFFFFFF)
            mapping2[idx] = np.uint64(h2 & 0xFFFFFFFFFFFFFFFF)
        return mapping1[indices_np], mapping2[indices_np], null_mask

    if pa.types.is_timestamp(dtype):
        filled = pc.fill_null(pc.cast(column, pa.int64()), 0)
        raw = np.asarray(filled.to_numpy(zero_copy_only=False), dtype=np.int64).view(np.uint64)
    elif pa.types.is_floating(dtype):
        filled = pc.fill_null(column, 0.0)
        raw = np.asarray(filled.to_numpy(zero_copy_only=False), dtype=np.float64).view(np.uint64)
    elif pa.types.is_integer(dtype) or pa.types.is_boolean(dtype):
        filled = pc.fill_null(pc.cast(column, pa.int64()), 0)
        raw = np.asarray(filled.to_numpy(zero_copy_only=False), dtype=np.int64).view(np.uint64)
    elif pa.types.is_date(dtype):
        filled = pc.fill_null(pc.cast(column, pa.int64()), 0)
        raw = np.asarray(filled.to_numpy(zero_copy_only=False), dtype=np.int64).view(np.uint64)
    else:  # pragma: no cover - variante C ne contient pas d'autre type
        raise TypeError(f"Type non supporté pour le hash doublon : {dtype}")

    if raw.shape[0] != n:
        raise AssertionError("Hash: dimension inattendue")
    v1 = _splitmix64(raw)
    v2 = _splitmix64(raw ^ np.uint64(0xD1B54A32D192ED03))
    return v1, v2, null_mask


def compute_row_hash(batch: pa.RecordBatch) -> tuple[np.ndarray, np.ndarray]:
    """Hash 128 bits déterministe des 20 colonnes canoniques (NULL distinct de 0)."""
    n = batch.num_rows
    h1 = np.full(n, _SEED1, dtype=np.uint64)
    h2 = np.full(n, _SEED2, dtype=np.uint64)
    with np.errstate(over="ignore"):
        for col_index, name in enumerate(CANONICAL_DATA_COLUMNS):
            v1, v2, null_mask = _column_value_words(batch.column(name))
            null_u = null_mask.astype(np.uint64)
            salt = np.uint64((col_index + 1) * 0x9E3779B97F4A7C15 & 0xFFFFFFFFFFFFFFFF)
            salt2 = np.uint64((col_index + 1) * 0xD6E8FEB86659FD93 & 0xFFFFFFFFFFFFFFFF)
            null_salt = np.uint64(0xA0761D6478BD642F)
            h1 = _splitmix64(h1 ^ _splitmix64(v1 ^ salt) ^ (null_u * null_salt))
            h2 = _splitmix64(
                h2 ^ _splitmix64(v2 ^ salt2) ^ (null_u * np.uint64(0xE7037ED1A0B428DB))
            )
    return h1, h2


def duplicate_mask_for_batch(
    h1: np.ndarray, h2: np.ndarray, duplicate_keys: set[tuple[int, int]]
) -> pa.Array:
    n = len(h1)
    mask = np.zeros(n, dtype=bool)
    for k1, k2 in duplicate_keys:
        mask |= (h1 == np.uint64(k1 & 0xFFFFFFFFFFFFFFFF)) & (
            h2 == np.uint64(k2 & 0xFFFFFFFFFFFFFFFF)
        )
    return pa.array(mask.tolist(), type=pa.bool_())


def with_features_clean_batch(partition_clean: pa.RecordBatch) -> pa.RecordBatch:
    """Réordonne le clean de partition et ajoute les 6 features (D-06)."""
    staging_names = [field.name for field in staging_schema()]
    staging_batch = pa.RecordBatch.from_arrays(
        [partition_clean.column(name) for name in staging_names], schema=staging_schema()
    )
    features = compute_features(staging_batch)
    arrays = [partition_clean.column(name) for name in staging_names]
    arrays.extend(features[name] for name, _ in FEATURE_FIELDS)
    arrays.append(partition_clean.column("quality_flags"))
    arrays.append(partition_clean.column("is_valid"))
    return pa.RecordBatch.from_arrays(arrays, schema=production_clean_schema())
