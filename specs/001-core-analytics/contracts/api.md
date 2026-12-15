# Contrat API

**Statut :** proposé ; framework à choisir (D-09). Détails et exemples dans `docs/06-data-schemas-and-api.md`.

## Endpoints

| Méthode | Endpoint | Paramètres | Cache |
|---|---|---|---|
| GET | `/health` | — | Non |
| GET | `/api/v1/meta/runs` | `limit` | Non |
| GET | `/api/v1/zones` | — | Possible |
| GET | `/api/v1/analytics/overview` | `from`, `to`, `borough` | Oui |
| GET | `/api/v1/analytics/demand` | `from`, `to`, `zone_id`, `borough`, `granularity` | Oui |
| GET | `/api/v1/analytics/performance` | `from`, `to`, `zone_id`, `borough`, `granularity` | Oui |
| GET | `/api/v1/analytics/od-flows` | `from`, `to`, `origin_zone_id`, `dest_zone_id`, `limit` | Oui |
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
- `zone_id`, `origin_zone_id`, `dest_zone_id` : entier 1..265 existant dans le référentiel.
- `granularity` : liste blanche (`hour`, `day`) ; sinon 400.
- `limit` : entier borné (ex. 1..1000) ; sinon 400.
- `borough` : valeur normalisée issue du référentiel ; sinon 400.
- Erreurs : JSON `{ "error": { "code": "...", "message": "...", "details": {} } }` avec HTTP 400/404/503.

## Règles

- Ne jamais exposer une réponse sans avertissement « demande observée ».
- Les agrégations de moyennes sur plusieurs heures utilisent sommes/counts, pas moyenne de moyennes.
- `meta.cached` reflète réellement l'origine de la réponse (Redis ou MongoDB).
- Les réponses doivent être déterministes pour les mêmes filtres et la même version de données.
- Aucun accès direct du dashboard à MongoDB/Redis : tout passe par l'API.
