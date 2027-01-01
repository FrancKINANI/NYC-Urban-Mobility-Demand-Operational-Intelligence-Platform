# Contrat API

**Statut :** **aligné sur les décisions D-09/D-10/D-11/D-12/D-15** : API **FastAPI** implémentée en lecture seule en **Mission 011 (2026-12-30)** pour 7 endpoints, **cache-aside Redis D-10 implémenté et testé en Mission 012 (2026-12-31)** (TTL 300 s, clé avec `run_id` actif, fallback MongoDB, `meta.cached` dynamique, `/health` `redis: "ok"|"unavailable"`), **endpoint `forecast` implémenté en Mission 014 (2026-12-31)** (`from`, `to`, `zone_id`, `model_version` optionnels, résolution de la dernière version publiée, 404 `FORECAST_NOT_FOUND`, avertissements 2025≠2026 + demande observée, cache Redis). Dashboard **React/TypeScript + Recharts** (Streamlit exclu) implémenté en Missions 013–014 (5 vues dont Forecast). Variation D-12, validation, pagination et erreurs structurées implémentées/testées ; MVP local sans authentification sur `127.0.0.1` avec CORS limité et aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin. Détails, valeurs `TBD` résolues et exemples : `docs/06-data-schemas-and-api.md` §3 et `src/api/README.md`.

## Endpoints

| Méthode | Endpoint | Paramètres | Cache |
|---|---|---|---|
| GET | `/health` | — | Non (`redis: "ok"|"unavailable"`, jamais `not_implemented`) |
| GET | `/api/v1/meta/runs` | `limit` | Non |
| GET | `/api/v1/zones` | — | Non (265 docs, `COLLSCAN` 0 ms ; non caché dans le MVP) |
| GET | `/api/v1/analytics/overview` | `from`, `to`, `borough` | Oui (cache-aside Redis, fallback MongoDB) |
| GET | `/api/v1/analytics/demand` | `from`, `to`, `zone_id`, `borough`, `granularity` | Oui (cache-aside Redis, fallback MongoDB) |
| GET | `/api/v1/analytics/performance` | `from`, `to`, `zone_id`, `borough`, `granularity` | Oui (cache-aside Redis, fallback MongoDB) |
| GET | `/api/v1/analytics/od-flows` | `from`, `to`, `origin_zone_id`, `dest_zone_id`, `limit`, `page` | Oui (cache-aside Redis, fallback MongoDB) |
| GET | `/api/v1/analytics/forecast` | `from`, `to`, `zone_id`, `model_version` | Oui (cache-aside Redis, fallback MongoDB) — implémenté Mission 014 |

## Enveloppe de réponse

```json
{
  "meta": {
    "dataset_version": "yellow_2025_v001",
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

- `from`, `to` : dates ISO strictes `YYYY-MM-DD`, `from <= to`, période inclusive de **31 jours maximum** (valeur `TBD` résolue en Mission 011 : 31 jours inclus ; au-delà → 400).
- `zone_id`, `origin_zone_id`, `dest_zone_id` : entier dans 1..265 ; format invalide ou hors plage → 400 ; identifiant au format valide absent du référentiel → 404 `ZONE_NOT_FOUND`.
- `granularity` : liste blanche (`hour`, `day`), défaut `hour` ; sinon 400. `day` agrège les heures par date locale avec sommes/counts.
- `limit` (bornes résolues en Mission 011) : `/api/v1/meta/runs` **1..100** (défaut 20) ; `/api/v1/analytics/od-flows` **1..500** (défaut 100) ; `page` **1..100** (défaut 1) ; sinon 400. Tri déterministe OD `(period_start, pickup_location_id, dropoff_location_id)` ; `meta.pagination` exposé.
- `borough` : valeur normalisée issue du référentiel (minuscules, insensible à la casse/espaces) ; sinon 400 ; résolue en `location_id` via `zones`.
- Erreurs : JSON `{ "error": { "code": "...", "message": "...", "details": {} } }` avec HTTP 400 `INVALID_PARAMETER` (validation), 404 `ZONE_NOT_FOUND`/`NO_ACTIVE_RUN`/`NOT_FOUND` (ressource, run ou route inexistante)/`FORECAST_NOT_FOUND` (aucune prévision publiée pour le dataset/run ou le `model_version` demandé), 405 `METHOD_NOT_ALLOWED` (écriture HTTP), 503 `MONGODB_UNAVAILABLE` (backend MongoDB indisponible) ou `FORECAST_UNAVAILABLE` (service de prévision non configuré), 500 générique sans trace/credentials. Une indisponibilité de Redis seule déclenche le fallback MongoDB avec `cached=false` sans 503 (**implémenté et testé en Mission 012** ; aucune erreur Redis exposée ; Redis désactivé via `NYC_REDIS_URL=""` → `cached=false`, `/health` `redis="unavailable"`).

## Règles

- Ne jamais exposer une réponse sans avertissement « demande observée ».
- **D-07** : les agrégations de moyennes sur plusieurs heures utilisent sommes/counts, pas moyenne de moyennes ; `median_duration_min = null` dans le MVP.
- **D-10** : `meta.cached` reflète réellement l'origine de la réponse (Redis ou MongoDB) ; en cas d'échec ou d'indisponibilité de Redis, la réponse provient de MongoDB avec `cached=false` (Redis est obligatoire en démonstration, mais pas pour la disponibilité des données).
- **D-12** : les variations comparent la période à la période précédente de même durée ; référence nulle → variation `null` ; volume de référence < 20 pickups → pourcentage masqué, valeurs absolues conservées (seuil 20 = règle initiale d'affichage). **Implémenté/testé côté API en Mission 011** (comparaison pickups dans `overview`, convention de bornes documentée dans `docs/06` §3.4) et affiché dans le dashboard (Missions 013–014).
- `forecast` (Mission 014) : `zone_id` optionnel (1..265, 404 `ZONE_NOT_FOUND` si absent du référentiel) ; `model_version` optionnel (regex `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`, 400 si invalide) ; sans `model_version`, résolution de la dernière version publiée pour `(dataset_version, run_id)` ; période sans cible → `200 data: []` ; `filters` = `{from, to, model_version[, zone_id]}` ; `meta.warnings` contient toujours l'avertissement historique 2025≠2026 et l'avertissement demande observée ; lignes : `target_hour`, `pickup_location_id`, `predicted_pickups`, `horizon_hour` (1..24), `forecast_origin`, `forecast_timestamp`, `model_version`, `model_type`, `dataset_version`, `run_id`, `generated_at`.
- **Heures non observées (R-022, Mission 014.2) :** une cellule absente de `demand_hourly_zone` n'est jamais transformée en observation zéro ; l'API `demand` omet les heures absentes (`data` sans ligne, pas de `pickup_count=0` inventé) ; l'API `forecast` retourne `predicted_pickups` (prédiction séparée de l'observation) pour les cellules cibles publiées ; le frontend jointe la demande observée avec `observed=null` / « Aucune observation » (`connectNulls=false`) et affiche la couverture via `observedHours`/`missingObservedHours`. Le contrat de réponse API n'est pas modifié par cette clarification.
- `meta` porte aussi la provenance : `dataset_version`, `run_id`, `timezone`, `data_period`, `warnings`.
- Les réponses doivent être déterministes pour les mêmes filtres et la même version de données.
- La pagination est bornée ; les erreurs sont structurées (400/404/503).
- Aucun accès direct du dashboard à MongoDB/Redis : tout passe par l'API.
- **D-15** : MVP local sans authentification ; API/frontend sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité ; aucun endpoint navigateur de lancement arbitraire de jobs Hadoop ou de commandes admin ; revoir avant tout déploiement partagé/public.
