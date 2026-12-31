# ADR-006 — MongoDB pour les agrégats analytiques

- **Status:** Accepted (2026-12-29, Mission 008-A — D-07 grains et `median_duration_min=null`, D-08 six collections et index ciblés à valider par `explain("executionStats")`, D-09 API FastAPI/dashboard React-Recharts) ; Mission 009 (2026-12-29) : collections `pipeline_runs`/`zones`/`demand_hourly_zone`/`performance_hourly_zone`/`od_flows` peuplées, index créés, publication idempotente, `explain("executionStats")` exécuté sur 8 requêtes représentatives (toutes IXSCAN) ; conditions résiduelles : `forecast_hourly_zone` lors de la prévision et revalidation `explain` sur requêtes API réelles
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, nommage projet ; révisé le 2026-12-25 : conteneur validé, persistance vérifiée ; révisé le 2026-12-29 : D-07/D-08/D-09 retenues, Mission 008-A ; révisé le 2026-12-30 : audit global, Mission 010)
- **Décisions liées :** D-07 (grain/médiane), D-08 (index/requêtes), D-09 (API/UI), D-15 (sécurité locale)

## Contexte

Le dashboard doit filtrer et consulter des agrégats par période, zone, borough et dimensions opérationnelles. Les données brutes du périmètre actif 2025 représentent **48 722 602 lignes** (12 fichiers, 0,83 GB compressés) ; les recopier intégralement dans MongoDB n'est pas nécessaire pour le besoin analytique. Le contexte étendu 2022–2025 (167,86 M lignes) est différé. L'environnement retenu est Docker avec une base MongoDB 8.0 locale (`mongo:8.0`) et l'image projet `nyc-mobility-mongodb:8.0` (tag de `mongo:8.0`) ; le conteneur `nyc-mobility-mongodb` est déployé et sa persistance vérifiée les 2026-12-23 et 2026-12-25.

## Décision

Utiliser MongoDB comme **persistance analytique de service** pour les agrégats, pas comme copie de toutes les lignes brutes.

### Collections retenues (D-08)

- `pipeline_runs`
- `zones`
- `demand_hourly_zone`
- `performance_hourly_zone`
- `od_flows`
- `forecast_hourly_zone`

Le nom canonique **`performance_hourly_zone`** est retenu (et non `performance_period_zone` utilisé dans un brouillon initial). Une agrégation quotidienne/mensuelle pourra être ajoutée plus tard sous un autre nom si nécessaire, sans casser ce contrat.

### Schémas, clés logiques et idempotence

- Chaque document analytique porte `run_id` et `dataset_version`.
- Clé logique d'idempotence :
  - `demand_hourly_zone` : `(dataset_version, hour_start, pickup_location_id)` ;
  - `performance_hourly_zone` : `(dataset_version, hour_start, pickup_location_id)` ;
  - `od_flows` : `(dataset_version, period_grain, period_start, pickup_location_id, dropoff_location_id)` ;
  - `forecast_hourly_zone` : `(dataset_version, model_version, target_hour, pickup_location_id)` ;
  - `zones` : `location_id` ; `pipeline_runs` : `run_id`.
- Publication **idempotente par upsert** sur la clé logique ; ré-exécuter le même run/version ne crée pas de doublon.
- **Versionnement des résultats** : `dataset_version` identifie le jeu de données ; `run_id` identifie l'exécution ; un nouveau `dataset_version` ou `model_version` coexiste ou remplace selon une politique explicite (ne pas écraser silencieusement une version publiée). Le dashboard expose la version active.
- **D-08** : collections `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone` ; clés/index alignés sur les contrats et le versionnement existants, sans inventer de champs ; les index ciblés sont listés dans `docs/06-data-schemas-and-api.md` et ont été créés et validés par `explain("executionStats")` sur 8 requêtes représentatives (toutes IXSCAN, Mission 009) ; la revalidation sur les requêtes réelles de l'API reste à faire.
- Les requêtes nécessaires au dashboard sont : overview période/filtre borough, séries horaires/jour par zone et borough, performance par zone/période, top flux OD, prévisions par zone/modèle, dernier run réussi et métadonnées de run.

### Médiane et rollups

- **D-07** : grains retenus — Demande+Performance heure × zone de pickup ; flux OD jour × origine × destination ; sommes et comptages publiés ; moyennes = sommes/comptages, jamais moyenne de moyennes.
- La médiane multi-heures n'est pas dérivable de sommes : **`median_duration_min = null` dans le MVP** (D-07), aucune approximation silencieuse.

## Justification

- Documents adaptés aux vues analytiques et aux filtres du dashboard.
- Publication versionnée et reproductible.
- Évite de stocker et d'indexer 48,7 M de lignes brutes (2025) dans MongoDB.
- La base MongoDB 8.0 est disponible localement (`mongo:8.0`) ; l'image projet `nyc-mobility-mongodb:8.0` est taguée et le conteneur `nyc-mobility-mongodb` a été démarré et vérifié les 2026-12-23 et 2026-12-25 (`ping`, écriture/lecture/suppression, persistance après recréation complète ; volume `mongo_data`, cache WiredTiger plafonné à 1 Go ; `reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt`).

## Conséquences

- Les agrégats doivent être exacts et réconciliés avec la source.
- Les index ajoutent du coût d'écriture mais sont nécessaires aux lectures ; à mesurer.
- Le schéma documentaire doit rester stable pendant un `dataset_version`.
- **D-15** : MVP local sans authentification ; MongoDB/Redis non exposés (API/frontend sur `127.0.0.1`), secrets hors Git, CORS limité ; à revoir avant tout déploiement partagé/public.

## Alternatives

- Stocker toutes les lignes brutes dans MongoDB : volume et coût inutiles pour le besoin.
- Base relationnelle pour les agrégats : possible techniquement, mais le cours impose MongoDB et le modèle documentaire convient aux agrégats ; PostgreSQL local n'est pas retenu pour ce rôle.

## Questions ouvertes

**Aucune décision ouverte D-07/D-08/D-09/D-15** (closes le 2026-12-29). Conditions résiduelles satisfaites : collection/index `forecast_hourly_zone` créés/publiés/validés en Mission 014 (6 288 documents, 3 index, `explain` IXSCAN) et `explain("executionStats")` revalidé sur les requêtes réelles de l'API (Missions 011 et 014) ; la publication idempotente/versionnée et `explain` sur requêtes représentatives sont validés (Mission 009).
