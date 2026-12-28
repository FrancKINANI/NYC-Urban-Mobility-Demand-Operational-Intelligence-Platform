"""Fixtures déterministes variante C 2025 (générées à la volée, non versionnées en binaire).

Les fixtures contiennent volontairement des anomalies (NULL, timestamps incohérents,
zones 264/265, montants négatifs, durée/distance nulles, heures DST) pour vérifier que
l'harmonisation les conserve sans décider de leur validité.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from src.ingestion.contracts import EXPECTED_COLUMNS


def variant_c_schema() -> pa.Schema:
    return pa.schema([pa.field(name, dtype, nullable=True) for name, dtype in EXPECTED_COLUMNS])


def variant_c_rows() -> list[dict[str, Any]]:
    """12 lignes couvrant cas normaux et anomalies (les valeurs sont synthétiques)."""
    def row(**overrides: Any) -> dict[str, Any]:
        base: dict[str, Any] = {
            "VendorID": 1,
            "tpep_pickup_datetime": dt.datetime(2025, 1, 1, 8, 0, 0),
            "tpep_dropoff_datetime": dt.datetime(2025, 1, 1, 8, 15, 0),
            "passenger_count": 1,
            "trip_distance": 2.5,
            "RatecodeID": 1,
            "store_and_fwd_flag": "N",
            "PULocationID": 161,
            "DOLocationID": 236,
            "payment_type": 1,
            "fare_amount": 12.5,
            "extra": 0.0,
            "mta_tax": 0.5,
            "tip_amount": 2.0,
            "tolls_amount": 0.0,
            "improvement_surcharge": 1.0,
            "total_amount": 16.0,
            "congestion_surcharge": 2.5,
            "Airport_fee": 0.0,
            "cbd_congestion_fee": 0.75,
        }
        base.update(overrides)
        return base

    return [
        row(),
        # pickup manquant, zones 264/265, passager NULL, paiement 0, montant négatif
        row(
            VendorID=2,
            tpep_pickup_datetime=None,
            tpep_dropoff_datetime=dt.datetime(2025, 1, 1, 8, 20, 0),
            passenger_count=None,
            trip_distance=0.0,
            RatecodeID=None,
            store_and_fwd_flag=None,
            PULocationID=264,
            DOLocationID=265,
            payment_type=0,
            fare_amount=-5.0,
            total_amount=-2.25,
            Airport_fee=None,
        ),
        # dropoff avant pickup, flag Y, vendor 2
        row(
            VendorID=2,
            tpep_pickup_datetime=dt.datetime(2025, 1, 1, 9, 0, 0),
            tpep_dropoff_datetime=dt.datetime(2025, 1, 1, 8, 30, 0),
            passenger_count=2,
            trip_distance=3.0,
            RatecodeID=2,
            store_and_fwd_flag="Y",
            PULocationID=1,
            DOLocationID=1,
        ),
        # durée nulle, PU 265, DO 264, distance faible
        row(
            tpep_pickup_datetime=dt.datetime(2025, 1, 1, 10, 0, 0),
            tpep_dropoff_datetime=dt.datetime(2025, 1, 1, 10, 0, 0),
            passenger_count=0,
            trip_distance=0.5,
            PULocationID=265,
            DOLocationID=264,
        ),
        row(
            tpep_pickup_datetime=dt.datetime(2025, 2, 10, 14, 30, 0),
            tpep_dropoff_datetime=dt.datetime(2025, 2, 10, 14, 45, 0),
            trip_distance=7.25,
            PULocationID=132,
            DOLocationID=161,
            fare_amount=24.0,
            total_amount=30.0,
        ),
        # passager NULL, paiement 0, montant négatif, DO 265
        row(
            passenger_count=None,
            payment_type=0,
            fare_amount=-10.0,
            total_amount=-7.5,
            store_and_fwd_flag="Y",
            PULocationID=161,
            DOLocationID=265,
        ),
        # hors période 2025, VendorID NULL
        row(
            VendorID=None,
            tpep_pickup_datetime=dt.datetime(2025, 12, 31, 23, 55, 0),
            tpep_dropoff_datetime=dt.datetime(2026, 1, 1, 0, 10, 0),
            passenger_count=None,
            trip_distance=10.0,
            RatecodeID=None,
            store_and_fwd_flag=None,
            PULocationID=1,
            DOLocationID=2,
        ),
        row(
            tpep_pickup_datetime=dt.datetime(2025, 6, 15, 12, 0, 0),
            tpep_dropoff_datetime=dt.datetime(2025, 6, 15, 12, 30, 0),
            trip_distance=4.0,
            PULocationID=161,
            DOLocationID=236,
        ),
        # heure inexistante spring-forward et heure répétée fall-back (sans décision D-06)
        row(
            tpep_pickup_datetime=dt.datetime(2025, 3, 9, 2, 30, 0),
            tpep_dropoff_datetime=dt.datetime(2025, 3, 9, 3, 15, 0),
            trip_distance=6.0,
        ),
        row(
            tpep_pickup_datetime=dt.datetime(2025, 11, 2, 1, 30, 0),
            tpep_dropoff_datetime=dt.datetime(2025, 11, 2, 1, 50, 0),
            trip_distance=1.75,
        ),
        # PU 264, paiement 4, montant négatif
        row(
            payment_type=4,
            fare_amount=-20.0,
            total_amount=-15.0,
            PULocationID=264,
            DOLocationID=161,
        ),
        row(
            tpep_pickup_datetime=dt.datetime(2025, 8, 1, 0, 5, 0),
            tpep_dropoff_datetime=dt.datetime(2025, 8, 1, 0, 25, 0),
            passenger_count=3,
            trip_distance=1.0,
            PULocationID=132,
            DOLocationID=132,
            tip_amount=0.0,
            total_amount=8.25,
        ),
    ]


def build_variant_c_fixture(path: Path, *, row_group_size: int = 7) -> Path:
    """Écrit la fixture variante C avec 2 row groups (7 + 5 lignes par défaut)."""
    rows = variant_c_rows()
    schema = variant_c_schema()
    arrays = [
        pa.array([row[name] for row in rows], type=dtype)
        for name, dtype in EXPECTED_COLUMNS
    ]
    table = pa.Table.from_arrays(arrays, schema=schema)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path, row_group_size=row_group_size, compression="zstd")
    return path
