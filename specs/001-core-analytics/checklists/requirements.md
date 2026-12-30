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
- [x] Requirements are testable and unambiguous (FR-001..FR-024, NFR-001..NFR-009).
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

## Décisions (closes définitivement — Mission 010, 2026-12-30)

- [x] D-01 : périmètre 2025 uniquement validé (2026-12-22) ; 2022–2024 différé.
- [x] D-02 : Docker retenu (stack validée par exécution réelle, Mission 001).
- [x] D-03 : Option A Java MapReduce natif Parquet retenue sur critères techniques, implémentée/exécutée (Mission 009), close définitivement (Mission 010) ; aucun nombre de mappers/reducers figé a priori (12 maps / 2 reduces mesurés). **T008 close techniquement, sans validation externe.**
- [x] D-13 : lecture directe des Parquet par les jobs Java, aucune conversion texte de production ; Option B Streaming = étude historique de repli non retenue.
- [x] D-05/D-06/D-14 : seuils qualité et politique temporelle arrêtés et implémentés/exécutés (`src/quality/policy.py`, 360 min / 100 mi / 100 mph / zones 1..265 / `America/New_York`).
- [x] D-07/D-08 : grain performance/médiane nulle et collections/index MongoDB arrêtés ; index créés et validés par 8 `explain("executionStats")` en `IXSCAN` (Missions 009 ; revalidation sur requêtes API réelles à faire).
- [x] D-09/D-10 : FastAPI + React/TypeScript/Recharts et cache Redis D-10 (TTL initial 300 s/invalidation par `run_id` actif/benchmark différé avec l'API réelle) décidés ; service Redis Docker déployé/vérifié, cache applicatif à implémenter.
- [x] D-11 : prévision horaire par zone à 24 h, baselines naïve t-24 h et saisonnière t-168 h décidées.
- [x] D-12/D-15 : règle de variation et sécurité locale `127.0.0.1` décidées.
- [x] T011 profilage complet 2025 réalisé le 2026-12-22 (`reports/data-profile-2026-12-22.md`).
- [ ] Restent des conditions d'implémentation (pas des décisions) : API/cache applicatif/prévision/dashboard, tests d'intégration et JUnit.

## Notes

- La faisabilité des données est vérifiée sur métadonnées + 3 fichiers complets ; **le périmètre actif est 2025 uniquement** et le profilage complet 2025 a été exécuté le 2026-12-22 (`reports/data-profile-2026-12-22.md`, 12 fichiers, 48 722 602 lignes) ; le profilage étendu 2022–2025 du 2026-12-20 est conservé pour les années différées. **Mission 009 (2026-12-29)** : préparation B de production, Job A/Job B Java MapReduce et publication MongoDB exécutés sur le Lab B ; **Mission 010 (2026-12-30)** : audit global, clôture technique définitive D-03/D-13/T008.
- Redis est une exigence explicite du professeur pour la démonstration ; il doit être déployé via Docker, mesuré, et ne pas être confondu avec une dépendance de disponibilité du cœur applicatif.
- Les scripts Spec Kit (`create-new-feature.sh`, `setup-plan.sh`, `setup-tasks.sh`, `check-prerequisites.sh`) ont été exécutés le 2026-12-15 ; l'analyse `speckit.analyze` est consignée dans `analysis.md`, complétée par la revue manuelle de finalisation documentaire. Le workflow autonome complet `specify workflow run speckit` n'a pas été lancé (étape `implement` hors périmètre).
