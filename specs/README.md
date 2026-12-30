# Specifications — workflow Spec Kit

## État réel de l'outil (2026-12-15)

- **Spec Kit CLI `1.1.0`** est installé sur la machine (`specify check` : « Specify CLI is ready to use! »).
- `specify init --here --non-interactive --integration opencode` a été **exécuté** dans le dossier du projet : templates et scripts `.specify/`, commandes `/speckit.*` dans `.opencode/commands/`, workflows dans `.specify/workflows/`.
- Sur la feature `001-core-analytics`, les scripts suivants ont été **réellement exécutés** :
  - `.specify/scripts/bash/create-new-feature.sh --json --allow-existing-branch --number 1 --short-name core-analytics "…"` → enregistrement de la feature et écriture de `.specify/feature.json` ;
  - `.specify/scripts/bash/setup-plan.sh --json` → résolution de `FEATURE_SPEC` / `IMPL_PLAN` ;
  - `.specify/scripts/bash/setup-tasks.sh --json` → résolution des chemins de tâches (tâches existantes conservées) ;
  - `.specify/scripts/bash/check-prerequisites.sh --json --require-spec --require-tasks --include-tasks` → prérequis complets.
- **Analyse `speckit.analyze`** : la passe de cohérence spécifiée par `.opencode/commands/speckit.analyze.md` a été appliquée initialement ; le rapport est dans [`001-core-analytics/analysis.md`](001-core-analytics/analysis.md), puis complété par une revue manuelle lors de la finalisation documentaire du 2026-12-15 (Docker, Parquet→Streaming, FR-021/FR-022).
- **Non exécuté** : `specify workflow run speckit` (le workflow « Full SDD Cycle » enchaîne specify → plan → tasks → **implement** ; l'étape `implement` écrirait du code pipeline, hors périmètre de cette livraison documentaire). Les commandes `/speckit.*` n'ont pas été lancées comme sessions interactives séparées ; leur contenu a guidé la rédaction et l'analyse. Ne pas présenter le contraire.

## État au 2026-12-30 (Mission 010)

- **D-01 à D-16 closes définitivement** (décisions techniques documentées dans `docs/10-open-decisions-and-risks.md` et les ADR) ; aucune décision n'attend de validation externe. T008 est close techniquement (sans objet décisionnel).
- **Implémenté et exécuté en Mission 009** : étape A ingestion HDFS 2025, étape B de production (`src/quality/`), étape C Java MapReduce natif Parquet (Job A/Job B), étape D validation/publication MongoDB. **Restent à implémenter** : étape E/F (API FastAPI, cache Redis applicatif, prévision, dashboard React/TypeScript/Recharts) et tests d'intégration/JUnit.
- `spec.md`, `plan.md`, `data-model.md`, `research.md`, `quickstart.md`, `analysis.md`, `checklists/requirements.md` et `contracts/` sont alignés sur cet état ; `tasks.md` reste la référence des tâches cochées/non cochées, avec des notes datées par mission.
- Le workflow Spec Kit n'est pas relancé mécaniquement : la cohérence est maintenue par revues datées et l'audit global Mission 010 (`docs/reviews/mission010-*.md`).
- Le tableau de bord documentaire pour le futur rapport académique est `docs/README.md` et `docs/reviews/README.md`.

## Structure

```text
specs/
├── README.md
└── 001-core-analytics/
    ├── spec.md
    ├── plan.md
    ├── research.md
    ├── data-model.md
    ├── quickstart.md
    ├── tasks.md
    ├── analysis.md
    ├── checklists/
    │   └── requirements.md
    └── contracts/
        ├── README.md
        ├── mapper-reducer-contracts.md
        ├── mongodb-collections.md
        ├── redis-cache.md
        └── api.md
```

## Artefacts liés

- Diagrammes Archify : [`../diagrams/README.md`](../diagrams/README.md)
- ADR : [`../docs/adr/README.md`](../docs/adr/README.md)
