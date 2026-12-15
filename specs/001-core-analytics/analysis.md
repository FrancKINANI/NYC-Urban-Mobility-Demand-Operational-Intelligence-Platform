# Analyse de cohérence — `001-core-analytics`

**Date :** 2026-12-15
**Méthode :** passe `speckit.analyze` appliquée aux artefacts `spec.md`, `plan.md`, `tasks.md` et `.specify/memory/constitution.md`, après exécution de `.specify/scripts/bash/check-prerequisites.sh --json --require-spec --require-tasks --include-tasks`.
**Portée :** lecture seule sur les artefacts analysés ; les deux remédiations proposées ont été appliquées ensuite explicitement (voir « Remédiations appliquées »).

## Résumé

| Sévérité | Nombre |
|---|---:|
| CRITICAL | 0 |
| HIGH | 0 |
| MEDIUM | 1 |
| LOW | 2 |

Aucun conflit avec les principes de la constitution. Les points ouverts (D-01 à D-16) sont des décisions de cadrage explicitement tracées, pas des dérives de spécification.

## Couverture des exigences fonctionnelles

| Exigence | Tâches principales | Statut |
|---|---|---|
| FR-001 | T021, T022 | Couvert |
| FR-002 | T025 | Couvert |
| FR-003 | T011, T024 | Couvert (profilage complet encore ouvert) |
| FR-004 | T026 | Couvert |
| FR-005 | T023 | Couvert |
| FR-006 | T031, T034 | Couvert |
| FR-007 | T032, T034 | Couvert |
| FR-008 | T033, T034 | Couvert |
| FR-009 | T034, T036 (D-03) | Couvert, dépend de D-03 |
| FR-010 | T030, T035, T037 | Couvert |
| FR-011 | T041 | Couvert |
| FR-012 | T050, T051 | Couvert |
| FR-013 | T052, T053 | Couvert |
| FR-014 | T055 | Couvert |
| FR-015 | T060–T063 | Couvert |
| FR-016 | T064 | Couvert |
| FR-017 | T070–T074 | Couvert |
| FR-018 | T071, T075 | Couvert |
| FR-019 | T012, T050, T052, T062 | Couvert (décisions explicites) |
| FR-020 | T023, T028, T043, T087 (ajoutée) | **Couvert après remédiation** |

## Couverture des critères de succès

| Critère | Tâches principales | Statut |
|---|---|---|
| SC-001 | T011, T024 | Couvert |
| SC-002 | T026, T037 ; checkpoint Phase 1 | Couvert |
| SC-003 | T026 | Couvert |
| SC-004 | T037 | Couvert |
| SC-005 | T043 | Couvert |
| SC-006 | T054, T055 | Couvert |
| SC-007 | T063 | Couvert |
| SC-008 | T070–T076 | Couvert |
| SC-009 | T035, T036 | Couvert |
| SC-010 | T008–T013, T085, T087 | Couvert |

## Constats

### MEDIUM-001 — Traçabilité de bout en bout FR-020 sans tâche dédiée
FR-020 exige la traçabilité source → clean → agrégats → MongoDB. Les tâches T023, T028 et T043 couvrent des fragments (manifest, identifiant/déduplication, cohérence des agrégats) mais aucune tâche ne validait la chaîne complète sur un échantillon.
**Remédiation appliquée :** ajout de **T087** en Phase 7.

### LOW-001 — `tests/contract/` absent de l'arborescence du plan
T030 référence `tests/contract/`, absent du bloc « Repository layout » de `plan.md`.
**Remédiation appliquée :** ajout de `tests/contract/` à l'arborescence de `plan.md`.

### LOW-002 — Traçabilité implicite exigence → tâche
`tasks.md` ne cite pas les identifiants `FR-###` / `SC-###` ; la correspondance est sémantique. Le tableau ci-dessus la rend explicite sans renommer les tâches.

## Vérifications de non-duplication / ambiguïté

- Pas de FR/SC dupliqués.
- Les termes vagues (« rapide », « scalable ») sont remplacés par des mesures à produire sur l'environnement retenu (latence, débit, temps/ressources) sans chiffre inventé.
- Aucun marqueur `[NEEDS CLARIFICATION]` dans la spec ; les inconnues sont des décisions nommées D-01 à D-16.
- Les chemins référencés par les tâches (`src/`, `tests/`, `reports/`, `docs/`, `specs/`) existent ou sont des placeholders documentés.
- La limite « demande observée ≠ demande non satisfaite » est cohérente dans la spec, l'ADR-002, le plan et les critères SC-008/SC-010.
