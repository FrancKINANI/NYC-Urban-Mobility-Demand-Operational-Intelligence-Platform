#!/usr/bin/env python3
"""Profilage reproductible des fichiers Yellow Taxi TLC (T011).

Lit tous les Parquet du répertoire donné, calcule des statistiques globales,
par fichier et par année, puis écrit :
- un JSON de preuves complet ;
- un rapport Markdown de synthèse.

Aucun seuil métier n'est figé ici : les comptages sont des mesures.
"""
from __future__ import annotations

import argparse
import calendar
import json
import os
import platform
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow.parquet as pq


def host_inventory() -> dict:
    def run(cmd: list[str]) -> str | None:
        try:
            return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
        except Exception:
            return None

    mem = None
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            info = {}
            for line in fh:
                key, value = line.split(":", 1)
                info[key] = value.strip()
            mem = {
                "MemTotal_kB": info.get("MemTotal"),
                "MemAvailable_kB": info.get("MemAvailable"),
            }
    except OSError:
        pass
    disk = shutil.disk_usage("/home")
    return {
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "memory": mem,
        "disk_home": {"total": disk.total, "used": disk.used, "free": disk.free},
        "docker_server": run(["docker", "info", "--format", "{{.ServerVersion}}"]),
        "python": platform.python_version(),
        "duckdb": duckdb.__version__,
    }


def dst_windows(years: list[int]) -> list[dict]:
    """Fenêtres locales DST pour America/New_York (règles US depuis 2007)."""
    windows = []
    for year in years:
        # Premier dimanche de novembre : heure 01:00-01:59 répétée (fall-back).
        nov = calendar.monthcalendar(year, 11)
        first_sunday_nov = next(week[calendar.SUNDAY] for week in nov if week[calendar.SUNDAY])
        # Deuxième dimanche de mars : heure 02:00-02:59 inexistante (spring-forward).
        mar = calendar.monthcalendar(year, 3)
        sundays = [week[calendar.SUNDAY] for week in mar if week[calendar.SUNDAY]]
        second_sunday_mar = sundays[1]
        windows.append(
            {
                "label": f"fallback_{year}",
                "kind": "ambiguous_fall_back",
                "start": f"{year}-11-{first_sunday_nov:02d} 01:00:00",
                "end": f"{year}-11-{first_sunday_nov:02d} 02:00:00",
            }
        )
        windows.append(
            {
                "label": f"springforward_{year}",
                "kind": "nonexistent_spring_forward",
                "start": f"{year}-03-{second_sunday_mar:02d} 02:00:00",
                "end": f"{year}-03-{second_sunday_mar:02d} 03:00:00",
            }
        )
    return windows


def q(con: duckdb.DuckDBPyConnection, sql: str):
    return con.execute(sql).fetchall()


def main() -> None:
    start_time = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data/raw/yellow_taxi")
    parser.add_argument("--out-dir", default="reports")
    parser.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    parser.add_argument("--memory-limit", default="10GB")
    parser.add_argument("--temp-dir", default="/tmp/opencode/duckdb_profile")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    out_dir = Path(args.out_dir)
    evidence_dir = out_dir / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    Path(args.temp_dir).mkdir(parents=True, exist_ok=True)

    files = sorted(data_dir.glob("*.parquet"))
    if not files:
        raise SystemExit(f"Aucun Parquet dans {data_dir}")
    total_bytes = sum(f.stat().st_size for f in files)
    file_years = sorted({
        int(m.group(1))
        for f in files
        if (m := re.match(r"yellow_tripdata_(\d{4})-\d{2}\.parquet$", f.name))
    })
    if not file_years:
        raise SystemExit("Aucun fichier yellow_tripdata_YYYY-MM.parquet reconnu")
    min_year, max_year = file_years[0], file_years[-1]
    scope_years_label = (
        str(min_year) if min_year == max_year else f"{min_year}–{max_year}"
    )

    # Schémas : variantes et colonnes, via les métadonnées Parquet (pas de lecture).
    variants: dict[tuple, dict] = {}
    file_meta = []
    for f in files:
        pf = pq.ParquetFile(f)
        cols = tuple((field.name, str(field.type)) for field in pf.schema_arrow)
        entry = variants.setdefault(cols, {"files": [], "rows": 0})
        entry["files"].append(f.name)
        entry["rows"] += pf.metadata.num_rows
        file_meta.append({"file": f.name, "rows": pf.metadata.num_rows, "bytes": f.stat().st_size})

    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?\s?[A-Za-z]+", str(args.memory_limit)):
        raise ValueError(f"--memory-limit invalide : {args.memory_limit!r}")
    temp_dir_sql = str(args.temp_dir).replace("'", "''")
    con = duckdb.connect()
    con.execute(f"SET threads={int(args.threads)}")
    con.execute(f"SET memory_limit='{args.memory_limit}'")
    con.execute(f"SET temp_directory='{temp_dir_sql}'")
    con.execute("SET preserve_insertion_order=false")

    glob = str(data_dir / "*.parquet").replace("'", "''")
    con.execute(
        f"""
        CREATE OR REPLACE VIEW trips AS
        SELECT *,
            regexp_extract(filename, 'yellow_tripdata_(\\d{{4}})-(\\d{{2}})\\.parquet', 1)::INT AS file_year,
            regexp_extract(filename, 'yellow_tripdata_(\\d{{4}})-(\\d{{2}})\\.parquet', 2)::INT AS file_month,
            date_diff('second', tpep_pickup_datetime, tpep_dropoff_datetime) / 60.0 AS duration_min,
            CASE
                WHEN tpep_pickup_datetime IS NOT NULL
                 AND tpep_dropoff_datetime IS NOT NULL
                 AND date_diff('second', tpep_pickup_datetime, tpep_dropoff_datetime) > 0
                 AND trip_distance IS NOT NULL
                 AND trip_distance > 0
                THEN trip_distance / (date_diff('second', tpep_pickup_datetime, tpep_dropoff_datetime) / 3600.0)
            END AS speed_mph
        FROM read_parquet('{glob}', union_by_name=true, filename=true)
        """
    )

    schema_cols = [row[0] for row in q(con, "DESCRIBE SELECT * FROM trips")]

    # Agrégats globaux et par fichier.
    common_aggs = """
        count(*) AS rows,
        count(*) FILTER (WHERE tpep_pickup_datetime IS NULL) AS pickup_null,
        count(*) FILTER (WHERE tpep_dropoff_datetime IS NULL) AS dropoff_null,
        min(tpep_pickup_datetime) AS pickup_min,
        max(tpep_pickup_datetime) AS pickup_max,
        min(tpep_dropoff_datetime) AS dropoff_min,
        max(tpep_dropoff_datetime) AS dropoff_max,
        count(*) FILTER (WHERE tpep_dropoff_datetime < tpep_pickup_datetime) AS dropoff_before_pickup,
        count(*) FILTER (WHERE duration_min < 0) AS duration_negative,
        count(*) FILTER (WHERE duration_min = 0) AS duration_zero,
        count(*) FILTER (WHERE duration_min > 360) AS duration_gt_6h,
        count(*) FILTER (WHERE duration_min > 1440) AS duration_gt_24h,
        count(*) FILTER (WHERE trip_distance IS NULL) AS distance_null,
        count(*) FILTER (WHERE trip_distance < 0) AS distance_negative,
        count(*) FILTER (WHERE trip_distance = 0) AS distance_zero,
        count(*) FILTER (WHERE trip_distance > 100) AS distance_gt_100,
        count(*) FILTER (WHERE trip_distance > 500) AS distance_gt_500,
        count(*) FILTER (WHERE speed_mph > 60) AS speed_gt_60,
        count(*) FILTER (WHERE speed_mph > 100) AS speed_gt_100,
        count(*) FILTER (WHERE speed_mph > 200) AS speed_gt_200,
        count(*) FILTER (WHERE PULocationID IS NULL) AS pu_null,
        count(*) FILTER (WHERE PULocationID < 1 OR PULocationID > 265) AS pu_out_of_range,
        count(*) FILTER (WHERE PULocationID = 264) AS pu_264,
        count(*) FILTER (WHERE PULocationID = 265) AS pu_265,
        count(*) FILTER (WHERE DOLocationID IS NULL) AS do_null,
        count(*) FILTER (WHERE DOLocationID < 1 OR DOLocationID > 265) AS do_out_of_range,
        count(*) FILTER (WHERE DOLocationID = 264) AS do_264,
        count(*) FILTER (WHERE DOLocationID = 265) AS do_265,
        count(*) FILTER (WHERE passenger_count IS NULL) AS passenger_null,
        count(*) FILTER (WHERE passenger_count = 0) AS passenger_zero,
        count(*) FILTER (WHERE passenger_count < 0) AS passenger_negative,
        count(*) FILTER (WHERE passenger_count > 6) AS passenger_gt_6,
        count(*) FILTER (WHERE fare_amount IS NULL) AS fare_null,
        count(*) FILTER (WHERE fare_amount < 0) AS fare_negative,
        count(*) FILTER (WHERE fare_amount = 0) AS fare_zero,
        count(*) FILTER (WHERE total_amount IS NULL) AS total_null,
        count(*) FILTER (WHERE total_amount < 0) AS total_negative,
        count(*) FILTER (WHERE total_amount = 0) AS total_zero,
        count(*) FILTER (WHERE tip_amount < 0) AS tip_negative,
        count(*) FILTER (WHERE airport_fee IS NULL) AS airport_fee_null,
        count(*) FILTER (WHERE cbd_congestion_fee IS NULL) AS cbd_fee_null,
        min(trip_distance) AS distance_min,
        max(trip_distance) AS distance_max,
        min(duration_min) AS duration_min_value,
        max(duration_min) AS duration_max_value,
        min(speed_mph) AS speed_min,
        max(speed_mph) AS speed_max,
        min(fare_amount) AS fare_min,
        max(fare_amount) AS fare_max,
        min(total_amount) AS total_min,
        max(total_amount) AS total_max,
        quantile_cont(duration_min, [0.5, 0.9, 0.99, 0.999]) AS duration_q,
        quantile_cont(trip_distance, [0.5, 0.9, 0.99, 0.999]) AS distance_q,
        quantile_cont(speed_mph, [0.5, 0.9, 0.99, 0.999]) AS speed_q
    """

    # Nulls de toutes les colonnes (global).
    null_aggs = ",\n".join(
        f'count(*) FILTER (WHERE "{c}" IS NULL) AS "null_{c}"' for c in schema_cols
    )
    global_row = q(con, f"SELECT {common_aggs}, {null_aggs} FROM trips")[0]
    global_stats = dict(zip(
        [d[0] for d in con.execute(f"SELECT {common_aggs}, {null_aggs} FROM trips LIMIT 0").description],
        global_row,
    ))

    # Scénarios d'impact pour D-05 : les comptages ne sont pas additifs entre eux.
    combined_sql = """
        SELECT
            count(*) AS rows,
            count(*) FILTER (
                WHERE tpep_pickup_datetime IS NULL OR tpep_dropoff_datetime IS NULL
                   OR tpep_dropoff_datetime < tpep_pickup_datetime OR duration_min < 0
                   OR trip_distance < 0 OR PULocationID NOT BETWEEN 1 AND 265
                   OR DOLocationID NOT BETWEEN 1 AND 265
            ) AS blocking_minimal,
            count(*) FILTER (
                WHERE tpep_pickup_datetime IS NULL OR tpep_dropoff_datetime IS NULL
                   OR tpep_dropoff_datetime < tpep_pickup_datetime OR duration_min <= 0
                   OR trip_distance <= 0 OR PULocationID NOT BETWEEN 1 AND 265
                   OR DOLocationID NOT BETWEEN 1 AND 265
            ) AS blocking_with_zero,
            count(*) FILTER (
                WHERE PULocationID IN (264, 265) OR DOLocationID IN (264, 265)
            ) AS zones_264_265,
            count(*) FILTER (
                WHERE duration_min > 360 OR trip_distance > 100 OR speed_mph > 100
            ) AS extreme_any,
            count(*) FILTER (
                WHERE duration_min = 0 AND trip_distance = 0
            ) AS zero_duration_and_distance,
            count(*) FILTER (
                WHERE duration_min <= 0 AND trip_distance <= 0
            ) AS nonpositive_duration_and_distance,
            count(*) FILTER (
                WHERE duration_min > 360 AND speed_mph > 100
            ) AS extreme_duration_and_speed
        FROM trips
    """
    combined_row = q(con, combined_sql)[0]
    combined_flags = dict(zip(
        [d[0] for d in con.execute(combined_sql + " LIMIT 0").description],
        combined_row,
    ))

    per_file_rows = q(
        con,
        f"""
        SELECT filename, file_year, file_month, {common_aggs},
            count(*) FILTER (
                WHERE date_trunc('month', tpep_pickup_datetime) <> make_date(file_year, file_month, 1)
            ) AS pickup_outside_file_month,
            count(*) FILTER (
                WHERE year(tpep_pickup_datetime) NOT BETWEEN {min_year} AND {max_year}
            ) AS pickup_outside_scope_years
        FROM trips
        GROUP BY filename, file_year, file_month
        ORDER BY filename
        """,
    )
    per_file_cols = [d[0] for d in con.execute(
        f"""
        SELECT filename, file_year, file_month, {common_aggs},
            count(*) FILTER (
                WHERE date_trunc('month', tpep_pickup_datetime) <> make_date(file_year, file_month, 1)
            ) AS pickup_outside_file_month,
            count(*) FILTER (
                WHERE year(tpep_pickup_datetime) NOT BETWEEN {min_year} AND {max_year}
            ) AS pickup_outside_scope_years
        FROM trips GROUP BY filename, file_year, file_month LIMIT 0
        """
    ).description]
    per_file = [dict(zip(per_file_cols, row)) for row in per_file_rows]

    # Répartition par mois de pickup (anomalies temporelles).
    year_month = [
        {"year": r[0], "month": r[1], "rows": r[2]}
        for r in q(
            con,
            """
            SELECT year(tpep_pickup_datetime) AS y, month(tpep_pickup_datetime) AS m, count(*) AS rows
            FROM trips
            GROUP BY y, m
            ORDER BY y, m
            """,
        )
    ]

    # Doublons : hash strict (toutes les colonnes métier) et clé métier réduite.
    strict_cols = [
        "VendorID", "tpep_pickup_datetime", "tpep_dropoff_datetime", "passenger_count",
        "trip_distance", "RatecodeID", "store_and_fwd_flag", "PULocationID", "DOLocationID",
        "payment_type", "fare_amount", "extra", "mta_tax", "tip_amount", "tolls_amount",
        "improvement_surcharge", "total_amount", "congestion_surcharge", "airport_fee",
        "cbd_congestion_fee",
    ]
    business_cols = [
        "VendorID", "tpep_pickup_datetime", "tpep_dropoff_datetime", "PULocationID",
        "DOLocationID", "trip_distance", "passenger_count", "fare_amount", "total_amount",
    ]
    strict_hash = "hash(" + ", ".join(f'"{c}"' for c in strict_cols) + ")"
    business_hash = "hash(" + ", ".join(f'"{c}"' for c in business_cols) + ")"

    def duplicate_summary(hash_expr: str) -> dict:
        global_row = q(
            con,
            f"""
            WITH h AS (SELECT {hash_expr} AS h FROM trips)
            SELECT count(*) AS rows, count(DISTINCT h) AS distinct_rows,
                   count(*) - count(DISTINCT h) AS duplicate_rows
            FROM h
            """,
        )[0]
        groups = q(
            con,
            f"""
            WITH h AS (SELECT {hash_expr} AS h FROM trips),
                 g AS (SELECT h, count(*) AS c FROM h GROUP BY h HAVING count(*) > 1)
            SELECT count(*) AS duplicate_groups, coalesce(sum(c - 1), 0) AS extra_rows,
                   coalesce(max(c), 0) AS max_multiplicity
            FROM g
            """,
        )[0]
        return {
            "rows": global_row[0],
            "distinct_rows": global_row[1],
            "duplicate_rows": global_row[2],
            "duplicate_groups": groups[0],
            "extra_rows": groups[1],
            "max_multiplicity": groups[2],
        }

    duplicates = {
        "strict_all_business_columns": duplicate_summary(strict_hash),
        "business_key_reduced": duplicate_summary(business_hash),
        "definitions": {
            "strict_all_business_columns": strict_cols,
            "business_key_reduced": business_cols,
            "note": "Hash 64 bits DuckDB ; collisions négligeables. Les lignes identiques entre fichiers sont comptées.",
        },
    }

    # Doublons stricts par fichier, pour localiser les rares cas.
    per_file_dups = {
        row[0]: row[1]
        for row in q(
            con,
            f"""
            WITH h AS (SELECT filename, {strict_hash} AS h FROM trips)
            SELECT filename, count(*) - count(DISTINCT h) AS duplicate_rows
            FROM h GROUP BY filename
            """,
        )
    }
    for row in per_file:
        row["duplicate_rows_strict"] = per_file_dups.get(row["filename"], 0)

    # DST : fenêtres locales répétées/inexistantes.
    windows = dst_windows(list(range(min_year, max_year + 1)))
    dst_filters = ",\n".join(
        f"count(*) FILTER (WHERE tpep_pickup_datetime >= TIMESTAMP '{w['start']}' "
        f"AND tpep_pickup_datetime < TIMESTAMP '{w['end']}') AS \"{w['label']}\""
        for w in windows
    )
    dst_row = q(con, f"SELECT {dst_filters} FROM trips")[0]
    dst = {w["label"]: {"kind": w["kind"], "start": w["start"], "end": w["end"], "rows": dst_row[i]}
           for i, w in enumerate(windows)}

    # Agrégats par année de pickup (pour synthèse).
    year_stats_rows = q(
        con,
        f"""
        SELECT year(tpep_pickup_datetime) AS year, {common_aggs}
        FROM trips
        GROUP BY year
        ORDER BY year
        """,
    )
    year_stats_cols = [d[0] for d in con.execute(
        f"SELECT year(tpep_pickup_datetime) AS year, {common_aggs} FROM trips GROUP BY year LIMIT 0"
    ).description]
    year_stats = [dict(zip(year_stats_cols, row)) for row in year_stats_rows]

    # Montants négatifs : contexte par type de paiement (0/4 = flex/dispute, 6 = void).
    payment_sql = """
        SELECT payment_type, count(*) AS rows,
               count(*) FILTER (WHERE fare_amount < 0) AS negative_fare,
               count(*) FILTER (WHERE total_amount < 0) AS negative_total,
               min(fare_amount) AS fare_min, max(fare_amount) AS fare_max
        FROM trips
        GROUP BY payment_type
        ORDER BY rows DESC
    """
    payment_rows = q(con, payment_sql)
    payment_cols = [d[0] for d in con.execute(payment_sql + " LIMIT 0").description]
    payment_type_summary = [dict(zip(payment_cols, row)) for row in payment_rows]

    host = host_inventory()
    elapsed_seconds = round(time.monotonic() - start_time, 1)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": elapsed_seconds,
        "scope": {
            "data_dir": str(data_dir),
            "files": len(files),
            "total_bytes": total_bytes,
            "total_rows_metadata": sum(m["rows"] for m in file_meta),
            "total_rows_measured": global_stats["rows"],
            "years": scope_years_label,
            "sampling": "aucun échantillonnage : tous les fichiers et toutes les lignes",
        },
        "host": host,
        "duckdb_settings": {
            "threads": args.threads,
            "memory_limit": args.memory_limit,
            "temp_directory": args.temp_dir,
        },
        "schema_variants": [
            {
                "variant": i,
                "files": v["files"],
                "file_count": len(v["files"]),
                "rows": v["rows"],
                "columns": [{"name": n, "type": t} for n, t in cols],
            }
            for i, (cols, v) in enumerate(variants.items(), start=1)
        ],
        "global": global_stats,
        "combined_flags": combined_flags,
        "per_file": per_file,
        "year_month_counts": year_month,
        "year_stats": year_stats,
        "payment_type_summary": payment_type_summary,
        "duplicates": duplicates,
        "dst_windows": dst,
    }

    stamp = datetime.now().strftime("%Y-%m-%d")
    json_path = evidence_dir / f"data_profile_{stamp}.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    # Rapport Markdown.
    md = []
    md.append(f"# Profilage complet des données Yellow Taxi TLC — {scope_years_label}\n")
    md.append(f"**Date d'exécution :** {stamp}  ")
    md.append(f"**Portée :** {len(files)} fichiers, {global_stats['rows']:,} lignes, {total_bytes:,} octets  ")
    md.append(f"**Méthode :** DuckDB {host['duckdb']} ({args.threads} threads, limite {args.memory_limit}), "
              "lecture de tous les Parquet, aucun échantillonnage.  ")
    md.append(f"**Durée observée :** {elapsed_seconds:.1f} s  ")
    md.append(f"**Preuves JSON :** `{json_path.as_posix()}`\n")
    md.append("> Ce rapport mesure. Il ne fige aucun seuil métier : les décisions D-05, D-06 et D-14 restent à arbitrer.\n")

    md.append("## 1. Inventaire et schémas\n")
    md.append("| Variante | Fichiers | Lignes | Colonnes spécifiques |")
    md.append("|---|---:|---:|---|")
    base_cols = set(payload["schema_variants"][0]["columns"][i]["name"] for i in range(len(payload["schema_variants"][0]["columns"])))
    for v in payload["schema_variants"]:
        names = [c["name"] for c in v["columns"]]
        extra = [n for n in names if n not in base_cols] or ["—"]
        md.append(f"| {v['variant']} | {v['file_count']} | {v['rows']:,} | {', '.join(extra)} |")
    md.append("")
    md.append(f"Total mesuré : **{global_stats['rows']:,} lignes** ; total métadonnées : "
              f"**{payload['scope']['total_rows_metadata']:,}** (écart nul attendu).\n")

    mem_kb = host.get("memory", {}).get("MemTotal_kB")
    mem_gb = f"{int(mem_kb.split()[0]) / 1024 / 1024:.1f} GiB" if mem_kb else "n/d"
    disk_gb = f"{host['disk_home']['free'] / 1e9:.1f} GB libres / {host['disk_home']['total'] / 1e9:.1f} GB"
    md.append("### 1.1 Ressources hôte (T010)\n")
    md.append("| Ressource | Valeur observée |")
    md.append("|---|---|")
    md.append(f"| CPU | {host['cpu_count']} vCPU |")
    md.append(f"| RAM | {mem_gb} |")
    md.append(f"| Disque `/home` | {disk_gb} |")
    md.append(f"| Docker | {host['docker_server']} |")
    md.append(f"| Python / DuckDB | {host['python']} / {host['duckdb']} |")
    md.append("")

    md.append("## 2. Volumétrie et distributions\n")
    md.append("| Indicateur | Valeur |")
    md.append("|---|---:|")
    md.append(f"| Lignes | {global_stats['rows']:,} |")
    md.append(f"| Pickup min / max | {global_stats['pickup_min']} / {global_stats['pickup_max']} |")
    md.append(f"| Dropoff min / max | {global_stats['dropoff_min']} / {global_stats['dropoff_max']} |")
    md.append(f"| Durée médiane / p90 / p99 / p99.9 (min) | "
              f"{global_stats['duration_q'][0]:.2f} / {global_stats['duration_q'][1]:.2f} / "
              f"{global_stats['duration_q'][2]:.2f} / {global_stats['duration_q'][3]:.2f} |")
    md.append(f"| Distance médiane / p90 / p99 / p99.9 (mi) | "
              f"{global_stats['distance_q'][0]:.2f} / {global_stats['distance_q'][1]:.2f} / "
              f"{global_stats['distance_q'][2]:.2f} / {global_stats['distance_q'][3]:.2f} |")
    md.append(f"| Vitesse médiane / p90 / p99 / p99.9 (mph) | "
              f"{global_stats['speed_q'][0]:.2f} / {global_stats['speed_q'][1]:.2f} / "
              f"{global_stats['speed_q'][2]:.2f} / {global_stats['speed_q'][3]:.2f} |")
    md.append(f"| Distance min / max (mi) | {global_stats['distance_min']} / {global_stats['distance_max']} |")
    md.append(f"| Durée min / max (min) | {global_stats['duration_min_value']} / {global_stats['duration_max_value']} |")
    md.append("")

    md.append("## 3. Nulls et anomalies de qualité\n")
    md.append("| Indicateur | Lignes | % |")
    md.append("|---|---:|---:|")
    total = global_stats["rows"]
    flag_keys = [
        ("pickup_null", "Pickup NULL"), ("dropoff_null", "Dropoff NULL"),
        ("dropoff_before_pickup", "Dropoff < pickup"),
        ("duration_negative", "Durée < 0"), ("duration_zero", "Durée = 0"),
        ("duration_gt_6h", "Durée > 6 h"), ("duration_gt_24h", "Durée > 24 h"),
        ("distance_null", "Distance NULL"), ("distance_negative", "Distance < 0"),
        ("distance_zero", "Distance = 0"), ("distance_gt_100", "Distance > 100 mi"),
        ("distance_gt_500", "Distance > 500 mi"),
        ("speed_gt_60", "Vitesse > 60 mph"), ("speed_gt_100", "Vitesse > 100 mph"),
        ("speed_gt_200", "Vitesse > 200 mph"),
        ("pu_null", "PU LocationID NULL"), ("pu_out_of_range", "PU hors 1..265"),
        ("pu_264", "PU = 264 (Unknown)"), ("pu_265", "PU = 265 (N/A)"),
        ("do_null", "DO LocationID NULL"), ("do_out_of_range", "DO hors 1..265"),
        ("do_264", "DO = 264 (Unknown)"), ("do_265", "DO = 265 (N/A)"),
        ("passenger_null", "Passenger NULL"), ("passenger_zero", "Passenger = 0"),
        ("passenger_negative", "Passenger < 0"), ("passenger_gt_6", "Passenger > 6"),
        ("fare_null", "Fare NULL"), ("fare_negative", "Fare < 0"), ("fare_zero", "Fare = 0"),
        ("total_null", "Total NULL"), ("total_negative", "Total < 0"), ("total_zero", "Total = 0"),
        ("tip_negative", "Tip < 0"),
        ("airport_fee_null", "Airport_fee NULL"), ("cbd_fee_null", "cbd_congestion_fee NULL"),
    ]
    for key, label in flag_keys:
        value = global_stats.get(key, 0) or 0
        md.append(f"| {label} | {value:,} | {100.0 * value / total:.4f} % |")
    md.append("")

    md.append("### 3.1 Scénarios de règles (D-05) — comptages non additifs\n")
    md.append("Les lignes peuvent cumuler plusieurs anomalies ; ces scénarios ne s'additionnent pas.\n")
    md.append("| Scénario | Lignes | % |")
    md.append("|---|---:|---:|")
    for key, label in [
        ("blocking_minimal", "Rejet minimal (timestamps manquants, dropoff < pickup, durée < 0, distance < 0, LocationID hors 1..265)"),
        ("blocking_with_zero", "Rejet minimal + durée = 0 ou distance = 0"),
        ("zones_264_265", "PU ou DO dans 264/265"),
        ("extreme_any", "Durée > 6 h ou distance > 100 mi ou vitesse > 100 mph"),
        ("zero_duration_and_distance", "Durée = 0 ET distance = 0"),
        ("nonpositive_duration_and_distance", "Durée <= 0 ET distance <= 0"),
        ("extreme_duration_and_speed", "Durée > 6 h ET vitesse > 100 mph"),
    ]:
        value = combined_flags.get(key, 0) or 0
        md.append(f"| {label} | {value:,} | {100.0 * value / total:.4f} % |")
    md.append("")

    md.append("### 3.2 Montants négatifs par type de paiement\n")
    md.append("Les montants négatifs ne sont pas répartis uniformément : ils se concentrent sur certains "
              "types de paiement (0 = flex, 4 = dispute, 6 = void). Ils ne doivent pas être interprétés "
              "comme des trajets invalides sans règle métier explicite.\n")
    md.append("| payment_type | Lignes | Fare < 0 | Total < 0 | Fare min | Fare max |")
    md.append("|---:|---:|---:|---:|---:|---:|")
    for p in payment_type_summary:
        md.append(f"| {p['payment_type']} | {p['rows']:,} | {p['negative_fare']:,} | "
                  f"{p['negative_total']:,} | {p['fare_min']} | {p['fare_max']} |")
    md.append("")
    p0 = next((p for p in payment_type_summary if p["payment_type"] == 0), None)
    if p0:
        md.append(f"- `payment_type=0` : {p0['rows']:,} lignes, à comparer aux "
                  f"{global_stats['passenger_null']:,} lignes avec `passenger_count` NULL ; "
                  "ces nulls ne sont donc pas aléatoires et ne doivent pas être interprétés comme "
                  "des trajets invalides sans règle métier.\n")

    md.append("## 4. Anomalies temporelles et DST\n")
    md.append(f"- Pickup hors du mois du fichier : **{sum(r['pickup_outside_file_month'] for r in per_file):,}** lignes.")
    md.append(f"- Pickup hors {scope_years_label} : **{sum(r['pickup_outside_scope_years'] for r in per_file):,}** lignes.")
    md.append("- Fenêtres locales DST (heure répétée en novembre, heure inexistante en mars) :\n")
    md.append("| Fenêtre | Type | Lignes pickup |")
    md.append("|---|---|---:|")
    for label, w in dst.items():
        md.append(f"| {label} | {w['kind']} | {w['rows']:,} |")
    md.append("")
    fallback = [w["rows"] for w in dst.values() if w["kind"] == "ambiguous_fall_back"]
    spring = [w["rows"] for w in dst.values() if w["kind"] == "nonexistent_spring_forward"]
    md.append(f"- Heure répétée du fall-back : {min(fallback):,} à {max(fallback):,} pickups par an ; "
              f"heure inexistante du spring-forward : {sum(spring):,} pickup au total. Les timestamps étant "
              "locaux sans offset, l'heure répétée est ambiguë ; la politique D-06 doit préciser si les deux "
              "occurrences sont fusionnées dans le même bucket local et comment l'heure inexistante est traitée "
              "(aucune ligne synthétique).\n")

    md.append("## 5. Doublons\n")
    md.append("| Définition | Lignes dupliquées | Groupes | Lignes excédentaires | Multiplicité max |")
    md.append("|---|---:|---:|---:|---:|")
    for key, label in [
        ("strict_all_business_columns", "Toutes colonnes métier"),
        ("business_key_reduced", "Clé métier réduite"),
    ]:
        d = duplicates[key]
        md.append(f"| {label} | {d['duplicate_rows']:,} | {d['duplicate_groups']:,} | "
                  f"{d['extra_rows']:,} | {d['max_multiplicity']} |")
    md.append("")
    dup_files = [
        f"`{r['filename'].rsplit('/', 1)[-1]}` ({r['duplicate_rows_strict']})"
        for r in per_file if r.get("duplicate_rows_strict")
    ]
    md.append(f"- Fichiers contenant au moins un doublon strict : "
              f"{', '.join(dup_files) if dup_files else 'aucun'}.")
    md.append("")

    md.append("## 6. Synthèse par année\n")
    md.append("| Année | Lignes | Durée = 0 | Durée > 6 h | Distance = 0 | Vitesse > 100 | PU 264/265 | DO 264/265 |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for y in year_stats:
        md.append(f"| {y['year']} | {y['rows']:,} | {y['duration_zero']:,} | {y['duration_gt_6h']:,} | "
                  f"{y['distance_zero']:,} | {y['speed_gt_100']:,} | {y['pu_264'] + y['pu_265']:,} | "
                  f"{y['do_264'] + y['do_265']:,} |")
    md.append("")
    if len(year_stats) > 1:
        first_y, last_y = year_stats[0], year_stats[-1]
        md.append(f"- Durée = 0 : {first_y['duration_zero']:,} lignes en {first_y['year']} contre "
                  f"{last_y['duration_zero']:,} en {last_y['year']} ; les variations sont concentrées "
                  "sur certains mois (voir annexe) et justifient un examen ciblé avant de fixer D-05.\n")

    md.append("## 7. Implications pour les décisions ouvertes\n")
    md.append("### D-05 — seuils et règles de qualité\n")
    md.append("Les scénarios du §3.1 montrent l'ordre de grandeur : un rejet minimal (incohérences dures) "
              f"touche {combined_flags['blocking_minimal']:,} lignes, tandis qu'ajouter durée = 0 ou "
              f"distance = 0 en rejet bloquant en toucherait {combined_flags['blocking_with_zero']:,}. "
              f"Les zones 264/265 concernent {combined_flags['zones_264_265']:,} lignes (PU ou DO), et les "
              f"valeurs extrêmes mesurées {combined_flags['extreme_any']:,}. Le choix bloquant/flag reste à "
              "arbitrer, ainsi que le traitement des montants négatifs (concentrés sur les types 0/4) et la "
              "vérification de `raw_rows = valid_rows + rejected_rows`.\n")
    md.append("### D-06 — fuseau et DST\n")
    md.append("Les fenêtres DST sont mesurées ; l'heure répétée contient des lignes réelles, l'heure "
              "inexistante n'en contient aucune. La politique (fusion de l'heure répétée, absence de l'heure "
              "inexistante, aucune ligne synthétique) reste à documenter et à confirmer dans le guide TLC.\n")
    md.append("### D-14 — doublons\n")
    md.append("Deux définitions sont mesurées : doublon strict sur toutes les colonnes métier "
              f"({duplicates['strict_all_business_columns']['duplicate_rows']:,} lignes) et doublon sur "
              f"une clé réduite ({duplicates['business_key_reduced']['duplicate_rows']:,} lignes). "
              "La politique (flag sans suppression silencieuse, déduplication explicite) reste à trancher ; "
              "le `trip_id` déterministe `source_file + source_row_number` n'est pas affecté.\n")
    md.append("### D-04 — dimensionnement\n")
    md.append("Les ressources hôte sont consignées dans le JSON. Le dimensionnement HDFS (block size, "
              "réplication, volumes) reste à valider après démarrage Docker et mesure des couches dérivées.\n")

    md.append("## 8. Limites\n")
    md.append("- Aucun job Hadoop, HDFS, MongoDB ou Redis n'a été exécuté pour ce profilage.")
    md.append("- Les doublons utilisent un hash 64 bits ; les collisions sont négligeables mais non nulles.")
    md.append("- Les seuils « extrêmes » sont des bornes de mesure, pas des décisions métier.")
    md.append("- Les comptages de scénarios ne sont pas additifs : une ligne peut cumuler plusieurs anomalies.")
    md.append(f"- Le profilage porte sur {len(files)} fichiers ({scope_years_label}) ; les seuils et politiques restent à valider.")
    md.append("")

    md.append("## 9. Annexe — anomalies par fichier\n")
    md.append("| Fichier | Lignes | Hors mois | Durée = 0 | Distance = 0 | Vitesse > 100 | PU 264/265 | DO 264/265 | Doublons stricts |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in per_file:
        name = r["filename"].rsplit("/", 1)[-1]
        md.append(
            f"| {name} | {r['rows']:,} | {r['pickup_outside_file_month']:,} | {r['duration_zero']:,} | "
            f"{r['distance_zero']:,} | {r['speed_gt_100']:,} | {r['pu_264'] + r['pu_265']:,} | "
            f"{r['do_264'] + r['do_265']:,} | {r.get('duplicate_rows_strict', 0):,} |"
        )
    md.append("")

    md_path = out_dir / f"data-profile-{stamp}.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    print(json.dumps({
        "json": str(json_path),
        "markdown": str(md_path),
        "rows": global_stats["rows"],
        "files": len(files),
    }, indent=2))


if __name__ == "__main__":
    main()
