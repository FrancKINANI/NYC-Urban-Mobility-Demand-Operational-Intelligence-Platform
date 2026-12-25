# Specification Quality Checklist — 001-core-analytics

**Purpose:** Vérifier la qualité de la spécification avant planification/implémentation.  
**Created:** 2026-12-15 (révisé le 2026-12-22)  
**Feature:** `specs/001-core-analytics/spec.md`

## Content Quality

- [x] No implementation details leaked into business requirements (les choix techniques sont dans plan/ADR/contracts).
- [x] Focused on user value and business needs (demande observée, performance, flux OD, prévision).
- [x] Written for non-technical stakeholders where possible (glossaire et définitions fournis).
- [x] All mandatory sections completed (User Scenarios, Requirements, Success Criteria).

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain in the spec body; open decisions are tracked explicitly in `docs/10-open-decisions-and-risks.md`.
- [x] Requirements are testable and unambiguous (FR-001..FR-023, NFR-001..NFR-009).
- [x] Success criteria are measurable (SC-001..SC-011).
- [x] Success criteria are technology-agnostic where appropriate (les technologies imposées par le cours restent dans les contraintes).
- [x] All acceptance scenarios are defined (US1–US4).
- [x] Edge cases are identified (variantes de schéma, timestamps hors période, durées nulles, zones 264/265, cache, prévision).
- [x] Scope is clearly bounded (in/out of scope, hors demande non satisfaite).
- [x] Parquet → Streaming nécessite une conversion explicite (FR-021) ; aucun nombre de mappers/reducers n'est présupposé (FR-009).
- [x] Le job pilote WordCount Java est spécifié séparément (FR-023, SC-011) et n'est pas confondu avec les agrégats analytiques.
- [x] Le rôle obligatoire de Redis en démonstration (via Docker, sans dépendance de disponibilité) et l'ouverture du framework dashboard sont explicites.
- [x] Dependencies and assumptions identified.

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria or reference contracts.
- [x] User scenarios cover primary flows (Demand, Performance, OD/cache, Forecast).
- [x] Feature meets measurable outcomes defined in Success Criteria.
- [x] Honest interpretation boundary documented (demande observée ≠ demande non satisfaite).

## Open Items (blocking before implementation)

- [x] D-01 : périmètre 2025 uniquement validé (2026-12-22) ; 2022–2024 différé.
- [x] D-02 : Docker retenu (détails de déploiement à vérifier par exécution réelle).
- [ ] D-03 architecture des jobs/mappers/reducers validée avec le professeur et le profilage (aucun nombre figé).
- [ ] D-13 format d'échange Parquet → Streaming choisi après benchmark.
- [ ] D-05/D-06 seuils qualité et politique temporelle validés.
- [ ] D-07/D-08 grain performance/médiane et index MongoDB validés.
- [ ] D-09 framework API/UI et paramètres D-10 (TTL/invalidation/benchmark Redis) décidés ; rôle et déploiement Docker de Redis actés (obligatoire en démonstration).
- [ ] D-11 modèle, horizon et zones de prévision décidés.
- [x] T011 profilage complet 2025 réalisé le 2026-12-22 (`reports/data-profile-2026-12-22.md`).

## Notes

- La faisabilité des données est vérifiée sur métadonnées + 3 fichiers complets ; **le périmètre actif est 2025 uniquement** et le profilage complet 2025 a été exécuté le 2026-12-22 (`reports/data-profile-2026-12-22.md`, 12 fichiers, 48 722 602 lignes) ; le profilage étendu 2022–2025 du 2026-12-20 est conservé pour les années différées ; les seuils D-05/D-06/D-14 restent ouverts. Mission 004 (2026-12-25) : 12 fichiers 2025 + lookup ingérés et vérifiés dans HDFS, job pilote WordCount Java compilé et exécuté sur YARN/HDFS (`SUCCEEDED`, `reports/evidence/mission004_hdfs_ingestion_2025.txt`).
- Redis est une exigence explicite du professeur pour la démonstration ; il doit être déployé via Docker, mesuré, et ne pas être confondu avec une dépendance de disponibilité du cœur applicatif.
- Les scripts Spec Kit (`create-new-feature.sh`, `setup-plan.sh`, `setup-tasks.sh`, `check-prerequisites.sh`) ont été exécutés le 2026-12-15 ; l'analyse `speckit.analyze` est consignée dans `analysis.md`, complétée par la revue manuelle de finalisation documentaire. Le workflow autonome complet `specify workflow run speckit` n'a pas été lancé (étape `implement` hors périmètre).
