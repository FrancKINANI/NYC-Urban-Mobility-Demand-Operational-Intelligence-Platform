#!/usr/bin/env python3
"""Mission 002: limited-sample (100k rows, 1 file) conversion benchmark Parquet -> CSV/JSONL/TSV."""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import hashlib
import json
import struct
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

COLS = [
    "VendorID", "tpep_pickup_datetime", "tpep_dropoff_datetime", "passenger_count",
    "trip_distance", "RatecodeID", "store_and_fwd_flag", "PULocationID", "DOLocationID",
    "payment_type", "fare_amount", "extra", "mta_tax", "tip_amount", "tolls_amount",
    "improvement_surcharge", "total_amount", "congestion_surcharge", "Airport_fee",
    "cbd_congestion_fee",
]
TS_COLS = {"tpep_pickup_datetime", "tpep_dropoff_datetime"}
INT_COLS = {"VendorID", "passenger_count", "RatecodeID", "PULocationID", "DOLocationID", "payment_type"}
STR_COLS = {"store_and_fwd_flag"}
EPOCH = dt.datetime(1970, 1, 1)


def fmt_ts(v):
    return None if v is None else v.strftime("%Y-%m-%dT%H:%M:%S.%f")


def parse_ts(s):
    if s is None or s == "" or s == r"\N":
        return None
    return (dt.datetime.fromisoformat(s) - EPOCH) // dt.timedelta(microseconds=1)


def bits(v):
    return None if v is None else format(struct.unpack(">Q", struct.pack(">d", v))[0], "x")


def canonical(rows):
    out = []
    for r in rows:
        rec = []
        for c in COLS:
            v = r[c]
            if c in TS_COLS:
                rec.append(None if v is None else (v - EPOCH) // dt.timedelta(microseconds=1))
            elif isinstance(v, float):
                rec.append(None if v is None else (bits(v), v))
            else:
                rec.append(v)
        out.append(tuple(rec))
    return out


def load_sample(src: str, group_sizes: dict[int, int]):
    pf = pq.ParquetFile(src)
    batches = []
    for rg, n in group_sizes.items():
        b = next(pf.iter_batches(batch_size=n, row_groups=[rg], columns=COLS))
        batches.append(pa.Table.from_batches([b]))
    return pa.concat_tables(batches)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source_parquet")
    ap.add_argument("out_dir")
    ap.add_argument("--group-sizes", default="0:75000,3:25000", help="rg:rows pairs")
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    group_sizes = {int(k): int(v) for k, v in (x.split(":") for x in args.group_sizes.split(","))}
    table = load_sample(args.source_parquet, group_sizes)
    read_s = time.perf_counter() - t0
    rows = table.to_pylist()
    sample_pq = out / "sample_100k.parquet"
    pq.write_table(table, sample_pq, compression="ZSTD", row_group_size=50000)
    results = {
        "source_file": args.source_parquet,
        "sample_rows": table.num_rows,
        "sample_ranges": "first %d rows of row group 0 (no NULLs) + first %d rows of row group 3 (NULLs on passenger_count, RatecodeID, store_and_fwd_flag, congestion_surcharge, Airport_fee)" % (group_sizes.get(0, 0), group_sizes.get(3, 0)),
        "parquet_sample_bytes": sample_pq.stat().st_size,
        "parquet_read_seconds": round(read_s, 4),
        "null_counts": {c: sum(1 for r in rows if r[c] is None) for c in COLS if any(r[c] is None for r in rows)},
        "formats": {},
    }
    expected = canonical(rows)

    def run_jsonl(path: Path):
        with path.open("w", encoding="utf-8") as fh:
            for r in rows:
                obj = {c: (fmt_ts(r[c]) if c in TS_COLS else r[c]) for c in COLS}
                fh.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")

    def check_jsonl(path: Path):
        back = []
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                o = json.loads(line)
                rec = {}
                for c in COLS:
                    v = o[c]
                    if c in TS_COLS:
                        rec[c] = None if v is None else dt.datetime.fromisoformat(v)
                    else:
                        rec[c] = v
                back.append(rec)
        return canonical(back) == expected

    def run_tsv(path: Path):
        with path.open("w", encoding="utf-8") as fh:
            fh.write("\t".join(COLS) + "\n")
            for r in rows:
                vals = []
                for c in COLS:
                    v = r[c]
                    if v is None:
                        vals.append(r"\N")
                    elif c in TS_COLS:
                        vals.append(fmt_ts(v))
                    elif isinstance(v, float):
                        vals.append(repr(v))
                    else:
                        vals.append(str(v))
                fh.write("\t".join(vals) + "\n")

    def check_tsv(path: Path):
        back = []
        with path.open(encoding="utf-8") as fh:
            header = fh.readline().rstrip("\n").split("\t")
            assert header == COLS
            for line in fh:
                vals = line.rstrip("\n").split("\t")
                rec = {}
                for c, s in zip(COLS, vals):
                    if s == r"\N":
                        rec[c] = None
                    elif c in TS_COLS:
                        rec[c] = dt.datetime.fromisoformat(s)
                    elif c in INT_COLS:
                        rec[c] = int(s)
                    elif c in STR_COLS:
                        rec[c] = s
                    else:
                        rec[c] = float(s)
                back.append(rec)
        return canonical(back) == expected

    def run_csv(path: Path):
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(COLS)
            for r in rows:
                vals = []
                for c in COLS:
                    v = r[c]
                    if v is None:
                        vals.append("")
                    elif c in TS_COLS:
                        vals.append(fmt_ts(v))
                    elif isinstance(v, float):
                        vals.append(repr(v))
                    else:
                        vals.append(str(v))
                w.writerow(vals)

    def check_csv(path: Path):
        back = []
        with path.open(encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            header = next(reader)
            assert header == COLS
            for vals in reader:
                rec = {}
                for c, s in zip(COLS, vals):
                    if s == "":
                        rec[c] = None
                    elif c in TS_COLS:
                        rec[c] = dt.datetime.fromisoformat(s)
                    elif c in INT_COLS:
                        rec[c] = int(s)
                    elif c in STR_COLS:
                        rec[c] = s
                    else:
                        rec[c] = float(s)
                back.append(rec)
        return canonical(back) == expected

    specs = [
        ("jsonl", "sample_100k.jsonl", run_jsonl, check_jsonl),
        ("tsv", "sample_100k.tsv", run_tsv, check_tsv),
        ("csv", "sample_100k.csv", run_csv, check_csv),
    ]
    for name, fname, writer, checker in specs:
        path = out / fname
        times = []
        for _ in range(args.runs):
            t = time.perf_counter()
            writer(path)
            times.append(time.perf_counter() - t)
        ok = checker(path)
        size = path.stat().st_size
        results["formats"][name] = {
            "bytes": size,
            "ratio_vs_parquet_sample": round(size / sample_pq.stat().st_size, 2),
            "seconds_runs": [round(x, 4) for x in times],
            "seconds_median": round(sorted(times)[len(times)//2], 4),
            "rows_per_second_median": round(len(rows) / sorted(times)[len(times)//2]),
            "roundtrip_exact_under_documented_conventions": ok,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    # Check minimal ambiguity: count rows having any empty string in source (CSV empty==NULL risk).
    results["csv_empty_string_rows_in_source"] = sum(
        1 for r in rows if any(isinstance(r[c], str) and r[c] == "" for c in COLS)
    )
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    main()
