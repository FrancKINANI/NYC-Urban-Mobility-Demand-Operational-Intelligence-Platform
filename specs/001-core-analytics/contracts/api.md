# Contrat API

**Statut :** proposé ; framework API et dashboard à choisir (D-09, ne pas verrouiller le frontend prématurément). Détails et exemples dans `docs/06-data-schemas-and-api.md`.

## Endpoints

| Méthode | Endpoint | Paramètres | Cache |
|---|---|---|---|
| GET | `/health` | — | Non |
| GET | `/api/v1/meta/runs` | `limit` | Non |
| GET | `/api/v1/zones` | — | Possible |
| GET | `/api/v1/analytics/overview` | `from`, `to`, `borough` | Oui |
| GET | `/api/v1/analytics/demand` | `from`, `to`, `zone_id`, `borough`, `granularity` | Oui |
| GET | `/api/v1/analytics/performance` | `from`, `to`, `zone_id`, `borough`, `granularity` | Oui |
| GET | `/api/v1/analytics/od-flows` | `from`, `to`, `origin_zone_id`, `dest_zone_id`, `limit`, `page` | Oui |
| GET | `/api/v1/analytics/forecast` | `from`, `to`, `zone_id`, `model_version` | Oui |

## Enveloppe de réponse

```json
{
  "meta": {
    "dataset_version": "yellow_2022_2025_v001",
    "run_id": "run_20261215_001",
    "generated_at": "2026-12-15T11:00:05Z",
    "cached": true,
    "timezone": "America/New_York",
    "data_period": {"from": "2025-01-01", "to": "2025-01-31"},
    "warnings": [
      "Les volumes représentent les courses enregistrées (demande observée), pas la demande non satisfaite."
    ]
  },
  "filters": {},
  "data": []
}
```

## Validation

- `from`, `to` : dates ISO valides, `from <= to`, plage maximale bornée (valeur `TBD`).
- `zone_id`, `origin_zone_id`, `dest_zone_id` : entier dans 1..265 ; format invalide ou hors plage → 400 ; identifiant au format valide absent du référentiel → 404.
- `granularity` : liste blanche (`hour`, `day`) ; sinon 400.
- `limit` : entier borné (valeurs par défaut et bornes exactes à fixer avant implémentation ; ex. 1..1000) ; `page` entier >= 1 ; sinon 400.
- `borough` : valeur normalisée issue du référentiel ; sinon 400.
- Erreurs : JSON `{ "error": { "code": "...", "message": "...", "details": {} } }` avec HTTP 400 (validation), 404 (ressource/zone inexistante), 503 (backend MongoDB indisponible). Une indisponibilité de Redis seule déclenche le fallback MongoDB ou une réponse `cached=false` sans 503.

## Règles

- Ne jamais exposer une réponse sans avertissement « demande observée ».
- Les agrégations de moyennes sur plusieurs heures utilisent sommes/counts, pas moyenne de moyennes.
- `meta.cached` reflète réellement l'origine de la réponse (Redis ou MongoDB) ; en cas d'échec ou d'indisponibilité de Redis, la réponse provient de MongoDB avec `cached=false` (Redis est obligatoire en démonstration, mais pas pour la disponibilité des données).
- `meta` porte aussi la provenance : `dataset_version`, `run_id`, `timezone`, `data_period`, `warnings`.
- Les réponses doivent être déterministes pour les mêmes filtres et la même version de données.
- La pagination est bornée ; les erreurs sont structurées (400/404/503).
- Aucun accès direct du dashboard à MongoDB/Redis : tout passe par l'API.
