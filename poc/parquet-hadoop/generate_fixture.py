#!/usr/bin/env python3
"""Generate a tiny synthetic Yellow Taxi 2025 Parquet fixture (mission 002 PoC)."""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

SCHEMA = pa.schema([
    ("VendorID", pa.int32()),
    ("tpep_pickup_datetime", pa.timestamp("us")),
    ("tpep_dropoff_datetime", pa.timestamp("us")),
    ("passenger_count", pa.int64()),
    ("trip_distance", pa.float64()),
    ("RatecodeID", pa.int64()),
    ("store_and_fwd_flag", pa.large_string()),
    ("PULocationID", pa.int32()),
    ("DOLocationID", pa.int32()),
    ("payment_type", pa.int64()),
    ("fare_amount", pa.float64()),
    ("extra", pa.float64()),
    ("mta_tax", pa.float64()),
    ("tip_amount", pa.float64()),
    ("tolls_amount", pa.float64()),
    ("improvement_surcharge", pa.float64()),
    ("total_amount", pa.float64()),
    ("congestion_surcharge", pa.float64()),
    ("Airport_fee", pa.float64()),
    ("cbd_congestion_fee", pa.float64()),
])

def row(**overrides):
    base = dict(
        VendorID=1,
        tpep_pickup_datetime=dt.datetime(2025, 1, 1, 0, 18, 38, 123456),
        tpep_dropoff_datetime=dt.datetime(2025, 1, 1, 0, 26, 59, 654321),
        passenger_count=1,
        trip_distance=1.6,
        RatecodeID=1,
        store_and_fwd_flag="N",
        PULocationID=229,
        DOLocationID=237,
        payment_type=1,
        fare_amount=10.0,
        extra=3.5,
        mta_tax=0.5,
        tip_amount=3.0,
        tolls_amount=0.0,
        improvement_surcharge=1.0,
        total_amount=18.0,
        congestion_surcharge=2.5,
        Airport_fee=0.0,
        cbd_congestion_fee=0.0,
    )
    base.update(overrides)
    return base

def build_rows() -> list[dict]:
    rows = [
        row(
            trip_distance=1.2345678901234567,
            fare_amount=12.34,
            total_amount=18.0,
            cbd_congestion_fee=0.0,
        ),
        # Toutes les colonnes optionnelles sélectionnées sont NULL sauf les timestamps.
        row(
            passenger_count=None,
            RatecodeID=None,
            store_and_fwd_flag=None,
            congestion_surcharge=None,
            Airport_fee=None,
            cbd_congestion_fee=None,
            trip_distance=0.5,
            fare_amount=5.1,
            total_amount=12.12,
        ),
        # Transition DST printemps (heure locale inexistante dans le fuseau NYC).
        row(
            tpep_pickup_datetime=dt.datetime(2025, 3, 9, 2, 30, 0, 123456),
            tpep_dropoff_datetime=dt.datetime(2025, 3, 9, 3, 15, 0, 654321),
        ),
        # Heure locale ambiguë du fall-back DST.
        row(
            tpep_pickup_datetime=dt.datetime(2025, 11, 2, 1, 30, 0, 1),
            tpep_dropoff_datetime=dt.datetime(2025, 11, 2, 1, 45, 0, 999999),
        ),
        # Bornes d'année et microsecondes extrêmes.
        row(
            tpep_pickup_datetime=dt.datetime(2025, 1, 1, 0, 0, 0, 0),
            tpep_dropoff_datetime=dt.datetime(2025, 12, 31, 23, 59, 59, 999999),
        ),
        # Valeurs numériques négatives, zéro et précision binaire.
        row(
            trip_distance=0.0,
            fare_amount=-2.5,
            total_amount=0.30000000000000004,
            cbd_congestion_fee=1.0e-7,
            passenger_count=6,
            store_and_fwd_flag="Y",
        ),
        # Date antérieure à 2025 (présente dans le fichier réel) et double NULL.
        row(
            tpep_pickup_datetime=dt.datetime(2007, 12, 5, 18, 45, 0, 0),
            tpep_dropoff_datetime=dt.datetime(2007, 12, 5, 19, 2, 0, 0),
            trip_distance=None,
            fare_amount=None,
            total_amount=None,
            cbd_congestion_fee=None,
        ),
    ]
    # Complète à 120 lignes avec des NULL et des valeurs variées, de façon déterministe.
    for i in range(7, 120):
        pickup = dt.datetime(2025, 1, 2, 0, 0, 0) + dt.timedelta(minutes=17 * i, microseconds=123 * i)
        dropoff = pickup + dt.timedelta(minutes=12, seconds=i % 60)
        rows.append(row(
            VendorID=2 if i % 4 == 0 else 1,
            tpep_pickup_datetime=pickup,
            tpep_dropoff_datetime=dropoff,
            passenger_count=None if i % 3 == 0 else (i % 6) + 1,
            trip_distance=round((i % 23) * 0.37 + 0.1, 2) if i % 11 else None,
            RatecodeID=None if i % 7 == 0 else 1,
            store_and_fwd_flag=None if i % 5 == 0 else ("Y" if i % 2 else "N"),
            PULocationID=(i % 265) + 1,
            DOLocationID=((i * 7) % 265) + 1,
            payment_type=(i % 4) + 1,
            fare_amount=None if i % 13 == 0 else round((i % 97) * 0.85 + 2.5, 2),
            extra=3.5 if i % 2 else 0.5,
            mta_tax=0.5,
            tip_amount=0.0 if i % 3 == 0 else round((i % 17) * 0.25, 2),
            tolls_amount=0.0,
            improvement_surcharge=1.0,
            total_amount=None if i % 13 == 0 else round((i % 97) * 0.85 + 8.5, 2),
            congestion_surcharge=None if i % 3 == 0 else 2.5,
            Airport_fee=None if i % 3 == 0 else (1.25 if i % 19 == 0 else 0.0),
            cbd_congestion_fee=None if i % 3 == 0 else (0.75 if i % 2 else 0.0),
        ))
    return rows

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/opencode/mission002-poc/fixture_parquet_2025_synthetic.parquet")
    ap.add_argument("--rows-json", default="")
    ap.add_argument("--reference-parquet", default="", help="optionnel : vérifie l'égalité de schéma avec un vrai fichier 2025")
    args = ap.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = build_rows()
    table = pa.Table.from_pylist(rows, schema=SCHEMA)
    pq.write_table(table, out, compression="ZSTD", row_group_size=50)
    pf = pq.ParquetFile(out)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    meta = {
        "path": str(out),
        "rows": pf.metadata.num_rows,
        "row_groups": pf.metadata.num_row_groups,
        "bytes": out.stat().st_size,
        "sha256": digest,
        "compression": pf.metadata.row_group(0).column(0).compression,
        "schema": [str(f) for f in pf.schema_arrow],
    }
    if args.reference_parquet:
        ref = pq.ParquetFile(args.reference_parquet)
        meta["reference_parquet"] = args.reference_parquet
        meta["arrow_schema_equal_to_reference"] = ref.schema_arrow.equals(pf.schema_arrow, check_metadata=False)
        meta["parquet_schema_equal_to_reference"] = ref.schema.equals(pf.schema)
        if not (meta["arrow_schema_equal_to_reference"] and meta["parquet_schema_equal_to_reference"]):
            raise SystemExit("Le schéma synthétique diffère du schéma de référence")
    print(json.dumps(meta, indent=2))
    if args.rows_json:
        rows_path = Path(args.rows_json)
        rows_path.parent.mkdir(parents=True, exist_ok=True)
        rows_path.write_text(json.dumps(rows, default=str, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
