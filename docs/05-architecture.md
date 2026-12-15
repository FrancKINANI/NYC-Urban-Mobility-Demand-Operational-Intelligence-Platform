# Architecture cible

## 1. Principes

- Pipeline batch reproductible et versionné.
- Données brutes immuables dans HDFS.
- Contrats de données explicites entre étapes.
- Traitements idempotents autant que possible.
- Agrégats pré-calculés pour les lectures dashboard.
- **MongoDB** est la persistance analytique de service ; **HDFS** reste le stockage distribué du pipeline.
- **Redis** est un cache dérivable, jamais la source de vérité.
- Chaque technologie a une responsabilité démontrée ; les mesures de performance sont comparées sur le même workload.

## 2. Vue logique

1. Ingestion des fichiers TLC Parquet + Taxi Zone Lookup.
2. Dépôt dans HDFS `raw/`.
3. Profilage, harmonisation des schémas et validation qualité.
4. Production des couches `staging/`, `clean/`, `quarantine/` et de l'échange pour Streaming.
5. Traitements **Hadoop Streaming** : trois responsabilités logiques de mapping (Demand, Performance, OD) et réduction/agrégation.
6. Publication des agrégats vers MongoDB.
7. API backend : validation des paramètres, accès MongoDB/Redis.
8. Redis : cache-aside pour requêtes analytiques fréquentes et répétées.
9. Dashboard web : consommation de l'API.
10. Prévision : construction des séries, baseline, modèle candidat, évaluation, publication dans MongoDB.

Diagrammes Archify (proposés, validés automatiquement) :

- Architecture logique : [SVG](../diagrams/architecture.svg) · [HTML interactif](../.archify/architecture-system-20261215-185313/architecture.html) · [source JSON](../.archify/architecture-system-20261215-185313/candidate.json)
- Flux de données : [SVG](../diagrams/dataflow.svg) · [HTML interactif](../.archify/dataflow-pipeline-20261215-185313/dataflow.html) · [source JSON](../.archify/dataflow-pipeline-20261215-185313/candidate.json)

![Architecture logique cible](../diagrams/architecture.svg)

![Flux de données du pipeline](../diagrams/dataflow.svg)

Voir aussi [`diagrams/README.md`](../diagrams/README.md) pour les reçus de validation et les limites.

## 3. Responsabilités des composants

### 3.1 HDFS

- Stocke les fichiers bruts, intermédiaires, nettoyés, features, agrégats, quarantaine et métadonnées de run.
- Organisation logique proposée dans `04-data-plan-and-contracts.md` :
  `raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`.
- Les blocks, la réplication et le nombre de nœuds dépendent du cluster et du volume mesuré ; aucune valeur n'est figée (D-02, D-04). Le dimensionnement indicatif est dans `03-data-feasibility-report.md`.

### 3.2 Hadoop MapReduce / Hadoop Streaming

- Exécute des scripts mapper/reducer via `stdin`/`stdout` avec un format d'échange contractuel (JSON Lines ou TSV documenté — D-13).
- Trois responsabilités logiques de mapping :
  1. **Demand mapper** : émet des compteurs de pickups par zone et bucket horaire.
  2. **Performance mapper** : émet les statistiques additives par zone et période (count, sum durée, sum distance, compteurs de flags, compteurs qualité) ; la vitesse et la moyenne sont dérivées après réduction.
  3. **OD mapper** : émet des compteurs par couple origine-destination et période.
- Réduction : agrège par clé selon un contrat déterministe ; les sorties sont réconciliées avec les comptages.
- **Nuance d'exécution :** un job Hadoop Streaming classique configure un mapper et un reducer par job. Trois mappers logiques ne signifient pas trois machines physiques. Deux modes candidats :
  - **Option A — jobs chaînés** : trois jobs Streaming, chacun avec son mapper et son reducer (trois scripts mapper distincts, trois invocations de réduction).
  - **Option B — job composite unique** : un mapper enveloppe qui dispatche vers trois modules logiques et émet des clés préfixées (`D|`, `P|`, `O|`) ; un reducer unique dispatche selon le préfixe. Les trois modules restent testés séparément.
  - Le choix dépend du barème exact du professeur (D-03) et est consigné dans ADR-004. Ne pas prétendre qu'un seul job héberge trois mappers sans orchestration explicite.

### 3.3 MongoDB

- Collections d'agrégats conçues pour les requêtes du dashboard ; ne pas recopier toutes les lignes brutes si le besoin principal est analytique agrégé.
- Collections proposées : `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone`.
- Index définis à partir des requêtes réelles du dashboard ; proposition dans `06-data-schemas-and-api.md`.
- Publication idempotente par upsert et versionnée par `run_id`/`dataset_version`.

### 3.4 Redis

- Pattern **cache-aside** sur endpoints analytiques coûteux et fréquemment consultés.
- Clés versionnées par dataset et paramètres normalisés ; TTL configurable (valeur initiale `TBD`, D-10).
- Invalidation à la publication d'un nouveau `dataset_version` (ou contournement naturel par nouvelle version de clé).
- Fallback MongoDB si Redis est indisponible ; Redis ne doit jamais bloquer la lecture de la source de vérité.
- Mesure obligatoire : hit/miss rate et latence sur un workload répétable.

### 3.5 API / Dashboard

- L'API valide et borne les filtres, réalise les agrégations légères et lit Redis puis MongoDB.
- Le dashboard consomme l'API et n'accède pas directement aux bases.
- Pages cibles : Overview, Demand Intelligence, Operational Performance, Forecast & Decision Support.
- Framework API et dashboard : `TBD` (D-09). Le choix ne doit pas précéder la validation des contrats et du besoin.

## 4. Flux de données

```text
TLC Parquet + Zone Lookup
        │
        ▼
   HDFS raw/ (immuable)
        │  profilage / harmonisation / qualité
        ├──────────────► HDFS quarantine/ (rejets + motifs)
        ▼
   HDFS staging/ + clean/
        │  features + échange texte
        ▼
   Hadoop Streaming (Demand / Performance / OD) → réduction
        │
        ▼
   HDFS aggregates/ + runs/{run_id}/manifest
        │
        ├──────────────► MongoDB collections analytiques
        │                       │
        │                       ▼
        │                   API backend ◄──► Redis (cache-aside)
        │                       │
        │                       ▼
        │                   Dashboard web
        │
        └──────────────► Séries horaires → baseline/modèle → MongoDB forecast
```

## 5. Observabilité et reproductibilité

Chaque exécution enregistre dans `runs/{run_id}/manifest.json` et/ou `pipeline_runs` :
- `run_id`, `dataset_version`, version du code / commit ;
- fichiers source et période ;
- paramètres de qualité et hash de configuration ;
- lignes lues / valides / flaggées / rejetées par fichier et total ;
- temps par étape et ressources si disponibles ;
- sorties produites (chemins HDFS, comptages, collections MongoDB) ;
- statut et erreurs.

## 6. Sécurité

- Projet pédagogique local : pas de données personnelles directes attendues dans le périmètre analytique, mais respecter les conditions de réutilisation de la source.
- Ne pas exposer MongoDB/Redis publiquement ; utiliser variables d'environnement et secrets hors Git (`.env` ignoré).
- Valider et borner tous les filtres API (dates, zones, pagination).
- Les logs ne doivent pas contenir de secrets ni de données sensibles.

## 7. Alternatives et décisions non figées

| Sujet | Candidats | Décision |
|---|---|---|
| Environnement | cluster école, Docker pseudo-distribué, local | D-02 |
| Orchestration mappers | 3 jobs chaînés ou job composite | D-03 |
| Format d'échange Streaming | JSON Lines, TSV | D-13 |
| Block size / replication | 64/128/256 MiB, RF 2/3 | D-04 |
| Persistance | MongoDB agrégats vs lignes brutes | ADR-006 proposé (agrégats) |
| Cache | Redis cache-aside vs pas de cache | ADR-007 proposé (cache mesuré) |
| API / UI | FastAPI/Flask, React/Streamlit/etc. | D-09 (non choisi) |
| Prévision | baseline puis modèle candidat | ADR-008 proposé |

Aucune de ces options n'est présentée comme déjà implémentée ou validée.
