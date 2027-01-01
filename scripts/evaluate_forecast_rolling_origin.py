#!/usr/bin/env python3
"""Évaluation rolling-origin réelle du modèle figé `seasonal_blend_v1` (lecture seule).

Lit `demand_hourly_zone` du run actif dans MongoDB et écrit le rapport JSON
`reports/evidence/mission014-1/forecast-rolling-origin.json` par défaut.
Aucune écriture MongoDB, aucun changement de modèle.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.config import Settings  # noqa: E402
from src.forecasting.rolling_origin import evaluate_rolling_origin  # noqa: E402
from src.forecasting.series import load_demand_series  # noqa: E402

DEFAULT_OUTPUT = ROOT / "reports" / "evidence" / "mission014-1" / "forecast-rolling-origin.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    settings = Settings.from_env()
    client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=10_000)
    try:
        client.admin.command("ping")
        db = client[settings.mongodb_db]
        run = db.pipeline_runs.find_one(
            {"status": "SUCCEEDED", "dataset_version": settings.dataset_version},
            sort=[("started_at", -1)],
        )
        if not run:
            raise SystemExit("Aucun run SUCCEEDED pour le dataset demandé.")
        series = load_demand_series(
            db,
            dataset_version=str(run["dataset_version"]),
            run_id=str(run["run_id"]),
        )
        report = evaluate_rolling_origin(series)
        report["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        report["source_collection"] = "demand_hourly_zone"
        report["write_policy"] = "lecture seule (aucune écriture MongoDB)"
    finally:
        client.close()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    aggregate = report["aggregate_common_mask"]
    print(
        json.dumps(
            {
                "output": str(args.output),
                "windows": report["design"]["origin_count"],
                "n": aggregate["n"],
                "leakage_all_passed": report["leakage_checks"]["all_passed"],
                "metrics_common_mask": aggregate["metrics"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
