"""Construction déterministe des clés Redis (contrat D-10)."""
from __future__ import annotations

from typing import Any
from urllib.parse import quote


def normalize_cache_value(value: Any) -> str:
    """Normalise une valeur de paramètre avant insertion dans une clé."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    text = str(value).strip().lower()
    if not text:
        raise ValueError("Une valeur de paramètre de clé cache ne peut pas être vide.")
    if text.isdigit():
        return str(int(text))
    # Aucun espace ni caractère non contrôlé dans la clé (ex. staten island).
    return quote(text, safe="")


def build_cache_key(
    prefix: str,
    dataset_version: str,
    run_id: str,
    endpoint: str,
    params: dict[str, Any],
) -> str:
    """Construit `prefix:dataset_version:run_id:endpoint:params_triés`."""
    if not prefix or not dataset_version or not run_id or not endpoint:
        raise ValueError("Préfixe, dataset_version, run_id et endpoint sont requis.")
    parts = [
        prefix.rstrip(":"),
        str(dataset_version),
        str(run_id),
        str(endpoint).strip().lower(),
    ]
    for name in sorted(params):
        value = params[name]
        if value is None:
            continue
        parts.append(f"{name}={normalize_cache_value(value)}")
    return ":".join(parts)
