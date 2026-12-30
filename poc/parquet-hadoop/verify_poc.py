#!/usr/bin/env python3
"""Verify ParquetReadPoC output against an independent pyarrow reading of the fixture."""
from __future__ import annotations
import argparse
import datetime as dt
import re
import struct
import sys
from collections import Counter

import pyarrow as pa
import pyarrow.parquet as pq

NULL = r"\N"
DOUBLE_RE = re.compile(r"^(.*)\[([0-9a-f]+)\]$")
EXPECTED_FIELDS = 13


def iso_micros(micros: int) -> str:
    epoch = dt.datetime(1970, 1, 1)
    ts = epoch + dt.timedelta(microseconds=int(micros))
    return ts.strftime("%Y-%m-%dT%H:%M:%S.%f")


def bits_hex(value: float) -> str:
    return format(struct.unpack(">Q", struct.pack(">d", value))[0], "x")


def parse_double(field: str):
    if field == NULL:
        return None
    m = DOUBLE_RE.match(field)
    if not m:
        raise ValueError(f"format double invalide: {field!r}")
    dec_text, hex_bits = m.groups()
    value = float(dec_text)
    bits = int(hex_bits, 16)
    return (value, bits)


def actual_record(line: str):
    f = line.rstrip("\n").split("\t")
    if len(f) != EXPECTED_FIELDS:
        raise ValueError(f"{len(f)} champs au lieu de {EXPECTED_FIELDS}: {line!r}")
    vendor = None if f[0] == NULL else int(f[0])
    pickup = None if f[1] == NULL else int(f[1])
    pickup_iso = None if f[2] == NULL else f[2]
    dropoff = None if f[3] == NULL else int(f[3])
    dropoff_iso = None if f[4] == NULL else f[4]
    passenger = None if f[5] == NULL else int(f[5])
    distance = parse_double(f[6])
    pu = None if f[7] == NULL else int(f[7])
    do = None if f[8] == NULL else int(f[8])
    flag = None if f[9] == NULL else f[9]
    fare = parse_double(f[10])
    total = parse_double(f[11])
    cbd = parse_double(f[12])
    # Vérifie la cohérence microsecondes -> ISO et texte décimal -> bits.
    if pickup is not None and pickup_iso != iso_micros(pickup):
        raise ValueError(f"ISO pickup incohérent: {pickup} / {pickup_iso}")
    if dropoff is not None and dropoff_iso != iso_micros(dropoff):
        raise ValueError(f"ISO dropoff incohérent: {dropoff} / {dropoff_iso}")
    for name, parsed in (("trip_distance", distance), ("fare_amount", fare),
                         ("total_amount", total), ("cbd_congestion_fee", cbd)):
        if parsed is not None:
            value, bits = parsed
            if struct.unpack(">Q", struct.pack(">d", value))[0] != bits:
                raise ValueError(f"{name}: texte {value!r} incohérent avec bits {bits:x}")
    return (vendor, pickup, dropoff, passenger, distance, pu, do, flag, fare, total, cbd)


def expected_records(path: str):
    table = pq.read_table(path)
    cols = {name: table[name].to_pylist() for name in (
        "VendorID", "tpep_pickup_datetime", "tpep_dropoff_datetime",
        "passenger_count", "trip_distance", "PULocationID", "DOLocationID",
        "store_and_fwd_flag", "fare_amount", "total_amount", "cbd_congestion_fee")}
    # Convertit les timestamps Arrow en microsecondes entières depuis l'époque.
    ts = {}
    for name in ("tpep_pickup_datetime", "tpep_dropoff_datetime"):
        arr = table[name].cast(pa.int64()).to_pylist()
        ts[name] = arr
    out = []
    for i in range(table.num_rows):
        def dbl(name):
            v = cols[name][i]
            return None if v is None else (v, int(bits_hex(v), 16))
        out.append((
            cols["VendorID"][i],
            ts["tpep_pickup_datetime"][i],
            ts["tpep_dropoff_datetime"][i],
            cols["passenger_count"][i],
            dbl("trip_distance"),
            cols["PULocationID"][i],
            cols["DOLocationID"][i],
            cols["store_and_fwd_flag"][i],
            dbl("fare_amount"),
            dbl("total_amount"),
            dbl("cbd_congestion_fee"),
        ))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("parquet")
    ap.add_argument("actual_tsv")
    args = ap.parse_args()
    exp = Counter(expected_records(args.parquet))
    with open(args.actual_tsv, encoding="utf-8") as handle:
        lines = [line for line in handle if line.strip()]
    act = Counter(actual_record(l) for l in lines)
    if exp != act:
        missing = list((exp - act).items())[:3]
        extra = list((act - exp).items())[:3]
        print(f"ECHEC: attendu {sum(exp.values())} lignes, lu {sum(act.values())}; manquants={missing}; extras={extra}")
        return 1
    # Compte les NULL observés par champ dans la sortie.
    fields = [l.rstrip("\n").split("\t") for l in lines]
    names = ["VendorID", "pickup_micros", "pickup_iso", "dropoff_micros", "dropoff_iso",
             "passenger_count", "trip_distance", "PULocationID", "DOLocationID",
             "store_and_fwd_flag", "fare_amount", "total_amount", "cbd_congestion_fee"]
    nulls = {n: sum(row[i] == NULL for row in fields) for i, n in enumerate(names)}
    print(f"OK: {len(lines)} lignes, {len(fields[0])} colonnes, valeurs et NULL conformes à la lecture pyarrow indépendante")
    print("NULL par colonne:", {k: v for k, v in nulls.items() if v})
    double_fields = ["trip_distance", "fare_amount", "total_amount", "cbd_congestion_fee"]
    idx = {n: names.index(n) for n in double_fields}
    non_null = sum(1 for row in fields for n in double_fields if row[idx[n]] != NULL)
    print(f"Doubles non nuls vérifiés bit à bit (IEEE 754): {non_null}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
