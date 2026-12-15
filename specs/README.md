# Specifications — workflow Spec Kit

## État réel de l'outil (2026-12-15)

- **Spec Kit CLI `1.1.0`** est installé sur la machine (`specify check` : « Specify CLI is ready to use! »).
- `specify init --here --non-interactive --integration opencode` a été **exécuté** dans le dossier du projet : templates et scripts `.specify/`, commandes `/speckit.*` dans `.opencode/commands/`, workflows dans `.specify/workflows/`.
- Sur la feature `001-core-analytics`, les scripts suivants ont été **réellement exécutés** :
  - `.specify/scripts/bash/create-new-feature.sh --json --allow-existing-branch --number 1 --short-name core-analytics "…"` → enregistrement de la feature et écriture de `.specify/feature.json` ;
  - `.specify/scripts/bash/setup-plan.sh --json` → résolution de `FEATURE_SPEC` / `IMPL_PLAN` ;
  - `.specify/scripts/bash/setup-tasks.sh --json` → résolution des chemins de tâches (tâches existantes conservées) ;
  - `.specify/scripts/bash/check-prerequisites.sh --json --require-spec --require-tasks --include-tasks` → prérequis complets.
- **Analyse `speckit.analyze`** : la passe de cohérence spécifiée par `.opencode/commands/speckit.analyze.md` a été appliquée ; le rapport est dans [`001-core-analytics/analysis.md`](001-core-analytics/analysis.md). Deux remédiations en sont issues : ajout de T087 (FR-020) et de `tests/contract/` au plan.
- **Non exécuté** : `specify workflow run speckit` (le workflow « Full SDD Cycle » enchaîne specify → plan → tasks → **implement** ; l'étape `implement` écrirait du code pipeline, hors périmètre de cette livraison documentaire). Les commandes `/speckit.*` n'ont pas été lancées comme sessions interactives séparées ; leur contenu a guidé la rédaction et l'analyse. Ne pas présenter le contraire.

## Workflow recommandé après validation

1. Relire `001-core-analytics/spec.md` et résoudre les points `NEEDS CLARIFICATION` / décisions ouvertes.
2. Utiliser `/speckit.clarify` (ou une revue manuelle) pour trancher les décisions D-01 à D-16 listées dans `docs/10-open-decisions-and-risks.md`.
3. Compléter `plan.md` avec les choix réellement arrêtés (environnement, orchestration mappers, schémas/index, framework API).
4. Utiliser `/speckit.tasks` pour affiner `tasks.md` si nécessaire, puis `/speckit.analyze` pour vérifier la cohérence.
5. Implémenter seulement après validation de la Phase 0 (faisabilité/profilage complet, exigences du professeur).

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
