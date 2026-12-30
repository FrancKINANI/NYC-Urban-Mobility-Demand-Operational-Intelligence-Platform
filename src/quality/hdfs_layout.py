#!/usr/bin/env python3
"""Création idempotente de la structure HDFS dérivée (ADR-003 / T021).

Crée uniquement les répertoires manquants nécessaires aux étapes B/C :
`staging/yellow_taxi`, `clean/yellow_taxi`, `quarantine/yellow_taxi`,
`features/exchange`, `aggregates`. Aucun contenu existant n'est modifié ni supprimé.
Les répertoires `raw/`, `reference/`, `runs/` et `validation/` existants ne sont pas touchés.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ingestion.contracts import DEFAULT_HDFS_ROOT
from src.ingestion.hdfs_utils import HdfsClient, HdfsError
SUBDIRS = [
    "staging/yellow_taxi",
    "clean/yellow_taxi",
    "quarantine/yellow_taxi",
    "features/exchange",
    "aggregates",
]


def layout_paths(hdfs_root: str = DEFAULT_HDFS_ROOT) -> list[str]:
    root = hdfs_root.rstrip("/")
    return [f"{root}/{sub}" for sub in SUBDIRS]


def ensure_layout(
    client: HdfsClient | Any | None = None,
    *,
    hdfs_root: str = DEFAULT_HDFS_ROOT,
) -> dict[str, Any]:
    client = client or HdfsClient()
    paths = layout_paths(hdfs_root)
    # Une seule commande CLI pour borner le coût de démarrage JVM ; -mkdir -p est idempotent.
    client.hdfs(["-mkdir", "-p", *paths])
    verified: list[dict[str, str]] = []
    for path in paths:
        status = client.status(path)
        if status.get("type") != "DIRECTORY":
            raise HdfsError(f"{path} existe mais n'est pas un répertoire : type={status.get('type')!r}")
        verified.append({"path": path, "type": status["type"]})
    return {
        "status": "SUCCEEDED",
        "hdfs_root": hdfs_root,
        "directories": verified,
        "note": "Création idempotente (-mkdir -p), aucune donnée existante modifiée.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Crée/vérifie la structure HDFS dérivée ADR-003 (T021).")
    parser.add_argument("--hdfs-root", default=DEFAULT_HDFS_ROOT)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        result = ensure_layout(hdfs_root=args.hdfs_root)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1
    payload = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
