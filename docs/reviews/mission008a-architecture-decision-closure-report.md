> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Rapport Mission 008-A — clôture documentaire des décisions D-01 à D-16

**Date :** 2026-12-29  
**Statut :** mission réalisée (documentation uniquement) ; aucun code, aucun conteneur, aucun benchmark, aucune modification HDFS, aucun commit/push  
**Dépôt :** `FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform`  
**Base de départ :** `HEAD abe749d6f3a4da01e3981bf1bf9fd313f2be1ae6` (= `origin/main` à l'inspection initiale), arbre initial propre

## 1. Objet et périmètre

Enregistrer dans le dépôt les décisions architecturales **D-01 à D-16** validées par le propriétaire, fermer les décisions correspondantes, corriger les contradictions documentaires et débloquer le plan d'implémentation. Mission strictement documentaire : modifier les documents de référence, le registre, les ADR, les contrats et les spécifications sans écrire de code applicatif ni exécuter d'outil d'infrastructure.

## 2. Tableau final D-01 à D-16

| ID | Sujet | Statut (2026-12-29) | Référence | Condition résiduelle |
|---|---|---|---|---|
| **D-01** | Période finale | **Décidée** : Yellow Taxi 2025 uniquement ; autres années/types hors MVP | `docs/10-open-decisions-and-risks.md` §1 ; ADR-001 ; `README.md` ; `docs/04`–`docs/14` ; contrats ; specs | — |
| **D-02** | Environnement d'exécution | **Décidée** : Docker Compose pour développement/exécution locale | `docs/10` §1 ; ADR-009 ; `docs/12` (inchangé, faits conservés) | Configuration de démonstration/API à créer |
| **D-03** | Architecture MapReduce | **Décidée** : Option A Java MapReduce natif avec lecture directe Parquet (`ParquetInputFormat`) ; Job A Demande+Performance clé `(hour_start, pickup_location_id)` ; Job B OD clé `(period_grain, period_start, origin, destination)` ; nombre de mappers/reducers non figé | `docs/10` §1 ; ADR-004 ; `docs/05`, `docs/13`, `docs/14` ; contrats mapper-reducer ; `specs/` | **Condition académique non vérifiée** : vérifier les exigences effectives du professeur, ne jamais inventer de validation, escalader et rouvrir D-03/D-13 par décision documentée si contrainte incompatible (ex. Streaming imposé). T008 reste ouverte. |
| **D-04** | Dimensionnement HDFS | **Décidée** : deux configurations explicites — métier/dev blocksize 128 MiB + RF adapté à l'environnement ; labo B blocksize 1 MiB + RF=2 pour petit corpus synthétique ; block size ≠ input splits ≠ nombre de reducers ; pas de prétention de tolérance aux pannes physiques sur un seul hôte | `docs/10` §1 ; ADR-003 ; `docs/04`, `docs/05`, `docs/12`, `docs/14` ; specs | Documenter la politique RF ; mesurer les couches dérivées |
| **D-05** | Règles et seuils de qualité | **Décidée** : rejet minimal (timestamps obligatoires invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période) ; anomalies suspectes conservées avec flags (durées très longues, distances/vitesses extrêmes, montants négatifs, valeurs nulles, zones inconnues) ; sous-ensembles valides propres à chaque métrique ; seuils configurables justifiés par profilage | `docs/10` §1 ; ADR-005 ; `docs/04`, `docs/06`, `docs/14` ; contrats ; specs | Implémenter/tester les règles ; fixer/justifier les seuils à l'implémentation, sans invention |
| **D-06** | Fuseau horaire et DST | **Décidée** : fuseau métier `America/New_York` ; timestamps naïfs conservés ; buckets horaires en heure locale ; deux occurrences de l'heure répétée d'hiver (fall-back) fusionnées dans le même bucket mural ; limite documentée, aucune reconstruction d'instant UTC exact | `docs/10` §1 ; ADR-005 ; `docs/04`, `docs/06`, `docs/14` ; specs | Implémenter/tester et documenter la limite (T027) |
| **D-07** | Grain analytique et médiane | **Décidée** : Demande+Performance heure × zone de pickup ; OD jour × origine × destination ; publication des sommes/comptages ; moyennes = sommes/comptages, jamais moyenne de moyennes ; `median_duration_min = null` dans le MVP | `docs/10` §2 ; ADR-004/ADR-006 ; `docs/04`–`docs/06`, `docs/14` ; contrats ; specs | Implémenter les jobs A/B |
| **D-08** | Schémas, clés et index MongoDB | **Décidée** : six collections `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone` ; clés/index alignés sur les contrats et le versionnement existants sans inventer de champs ; index ciblés puis `explain("executionStats")` | `docs/10` §2 ; ADR-006 ; `docs/06`, `docs/14` ; contrats MongoDB ; specs | Créer les index et exécuter `explain("executionStats")` |
| **D-09** | Framework API et dashboard | **Décidée** : FastAPI + React/TypeScript + Recharts ; Streamlit exclu | `docs/10` §2 ; ADR-006/ADR-009 ; `docs/05`, `docs/06`, `docs/14` ; contrats ; specs | Implémenter API et dashboard |
| **D-10** | Politique Redis | **Décidée** : cache-aside ; TTL initial 300 s ; clés versionnées `nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` avec `run_id` actif ; MongoDB source de vérité ; fallback MongoDB ; Redis dérivé/volatil/non critique ; benchmark plus tard avec API/requêtes réelles | `docs/10` §2 ; ADR-007 ; `docs/06`, `docs/14` ; contrats Redis/API ; specs | Implémenter le cache et le fallback ; benchmark différé avec l'API réelle |
| **D-11** | Prévision | **Décidée** : prévision horaire des pickups par zone à 24 h ; construire/inspecter les séries (trous, saisonnalités) ; comparer baseline naïve (même heure jour précédent, t-24 h) et baseline saisonnière (même heure semaine précédente, t-168 h) ; évaluation chronologique sans fuite ; modèle complexe seulement si justifié | `docs/10` §2 ; ADR-008 ; `docs/02`, `docs/14` ; contrats API ; specs | Construire les séries puis évaluer les baselines |
| **D-12** | Période de référence et variation | **Décidée** : période précédente de même durée ; référence nulle → variation `null` ; volume de référence < 20 pickups → pourcentage masqué, valeurs absolues conservées ; seuil 20 = règle initiale d'affichage | `docs/10` §2 ; `docs/02`, `docs/06`, `docs/14` ; contrats API ; specs | Appliquer dans l'API et le dashboard |
| **D-13** | Format d'échange Parquet → Hadoop | **Décidée** : lecture directe Parquet avec Java MapReduce ; aucune conversion systématique des 48,7 M lignes en TSV/CSV/JSONL ; sorties analytiques structurées/documentées compatibles validation/publication Python ; JSONL possible pour agrégats intermédiaires si contrats existants le prévoient | `docs/10` §2 ; ADR-003/ADR-004 ; `docs/04`, `docs/13`, `docs/14` ; contrats ; specs | Repli historique Streaming uniquement si contrainte académique incompatible |
| **D-14** | Identification et déduplication | **Décidée** : provenance `source_file + source_row_number` ; hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier ; ingestion et publication idempotentes | `docs/10` §2 ; ADR-005 ; `docs/04`, `docs/06`, `docs/14` ; specs | Implémenter/tester la provenance et l'idempotence |
| **D-15** | Authentification et accès | **Décidée** : MVP local sans auth ; API/frontend sur `127.0.0.1` ; MongoDB/Redis non exposés ; secrets hors Git ; CORS limité ; aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin ; à revoir avant déploiement partagé/public | `docs/10` §2 ; ADR-006/ADR-009 ; `docs/05`, `docs/06`, `docs/14` ; contrats ; specs | Revoir avant toute exposition partagée/publique |
| **D-16** | Extension 2026 / autres taxis | **Décidée** : conserver le périmètre Yellow Taxi 2025 ; ne pas rouvrir sans justification explicite | `docs/10` §1 ; ADR-001 ; `docs/04`, `docs/14` ; specs | — |

## 3. Décisions fermées et conditions résiduelles

**Décisions fermées le 2026-12-29 :** D-01 à D-16 (toutes). Aucune décision D-xx ne reste ouverte ni ne bloque le plan d'implémentation.

**Conditions résiduelles (implémentation/mesure, pas des décisions ouvertes) :**

1. **D-03 académique (T008)** : vérifier les exigences effectives du professeur ; ne jamais inventer de validation ; escalader et rouvrir D-03/D-13 si une contrainte incompatible est confirmée. C'est la seule condition externe bloquante potentielle pour la Phase 2.
2. **D-04** : documenter la politique RF et mesurer les couches dérivées ; ne pas confondre blocksize, splits et reducers ; aucune tolérance aux pannes physiques revendiquée sur un hôte unique.
3. **D-05/D-06/D-14** : implémenter et tester les règles de production (rejet minimal, flags, sous-ensembles valides, seuils justifiés par profilage, `America/New_York` avec fall-back fusionné, provenance/idempotence).
4. **D-07/D-08** : implémenter Job A/B, six collections, index ciblés puis `explain("executionStats")`.
5. **D-09/D-10/D-12/D-15** : implémenter FastAPI, dashboard React/TypeScript/Recharts, cache-aside Redis avec fallback, variation, sécurité locale ; benchmark avec l'API réelle différé.
6. **D-11** : construire/inspecter les séries puis évaluer les baselines naive t-24 h et saisonnière t-168 h à 24 h.

**Distinction maintenue :** une décision approuvée n'est pas une fonctionnalité implémentée. Les règles de production, jobs Java analytiques, collections/index, API, cache applicatif, prévision, dashboard et contrôles D-15 restent à coder/tester.

## 4. Contradictions corrigées

1. **Décisions présentées comme ouvertes** (« D-03 ouverte », « D-13 ouverte », « D-05/D-06/D-14 ouvertes », « à trancher », tableaux de décisions ouvertes) dans `README.md`, `docs/README.md`, `docs/01`–`docs/04`, `docs/05`–`docs/14`, `docs/cahier-des-charges.md`, ADR et `specs/001-core-analytics/` → remplacées par les statuts décidés, références et conditions résiduelles.
2. **Option A Java native « non adoptée » / recommandation en attente** → retenue par D-03/D-13 : Java MapReduce natif Parquet, Job A Demande+Performance, Job B OD, pas de conversion texte de production.
3. **Architecture Hadoop « Streaming » par défaut ou « candidat »** → lecture directe Parquet retenue ; conversion TSV et Streaming reclassés en repli historique uniquement si contrainte académique incompatible ; job pilote WordCount Java explicitement séparé des jobs analytiques.
4. **Médiane « optionnelle » / « exacte seulement »** → `median_duration_min = null` dans le MVP (D-07), moyennes dérivées de sommes/comptages.
5. **Grain OD « proposé »** → grain `day` × origine × destination retenu (D-07).
6. **Redis « paramètres ouverts » / TTL configurable sans valeur** → cache-aside TTL initial 300 s, clé avec `run_id` actif, fallback MongoDB, benchmark différé (D-10).
7. **Framework API/dashboard « ouvert » / Streamlit envisagé** → FastAPI + React/TypeScript + Recharts, Streamlit exclu (D-09).
8. **Prévision « horizon à décider », baseline naïve seule** → horizon 24 h, baselines naive t-24 h et saisonnière t-168 h, évaluation chronologique sans fuite (D-11).
9. **Variation « seuil à définir »** → période précédente de même durée, référence nulle → `null`, < 20 pickups → pourcentage masqué (D-12).
10. **Dimensionnement HDFS « à décider »** → deux configurations explicites 128 MiB/RF selon environnement (métier/dev) et 1 MiB/RF=2 (labo B), avec distinction blocksize/splits/reducers (D-04).
11. **Sécurité « à définir au moment de l'API »** → règles D-15 explicites pour le MVP local.
12. **ADR `Proposed` contredisant les décisions** → ADR-001, 003, 004, 005, 006, 007, 008, 009 passées `Accepted` avec révisions datées et conditions résiduelles ; `ADR-002` laissé `Proposed` (cadrage conceptuel non tranché par D-01..D-16).
13. **Specs/contrats incohérents** (statuts Draft, T019 en attente, T031–T038/T050–T055/T060–T070/T085 décrivant Streaming ou frameworks ouverts, FR-009/FR-013/FR-015/FR-017/FR-021 anciennes formulations) → alignés sur D-01..D-16 ; T019 close par D-13, T008 laissée ouverte (condition académique), aucune tâche d'implémentation cochée indûment.
14. **Cahier des charges (livrable professeur) resté en v1.4/v1.5** → Markdown mis à jour en **v1.6 (2026-12-29)** ; **le PDF `docs/cahier-des-charges.pdf` n'a pas pu être régénéré (outils absents de l'hôte) et reste en v1.5 — à régénérer depuis le Markdown**.

## 5. Fichiers modifiés et raisons

**Documentation de référence**
- `README.md` : état, stack, tableaux, limites et lien vers le présent rapport alignés sur D-01..D-16.
- `docs/README.md` : date 2026-12-29, tableau des statuts, ADR, ligne du rapport 008-A, journal de révision.
- `docs/01-project-charter.md` : statut, objectifs, périmètre, critères, risques et décisions closes.
- `docs/02-problem-and-metrics.md` : KPI médiane, provenance, seuils, variation, temporalité DST, prévision D-11.
- `docs/03-data-feasibility-report.md` : D-05/D-06/D-04, prochaines vérifications alignées, condition académique.
- `docs/04-data-plan-and-contracts.md`, `docs/05-architecture.md`, `docs/06-data-schemas-and-api.md`, `docs/07-implementation-plan.md`, `docs/08-roadmap.md`, `docs/09-testing-and-validation-criteria.md` : décisions, architecture Java native Parquet, grains, collections/index, API/React/Redis, prévision, sécurité, critères et conditions résiduelles.
- `docs/10-open-decisions-and-risks.md` : registre central D-01..D-16, statuts, références, risques, journal Mission 008-A (historique conservé).
- `docs/11-glossary.md`, `docs/12-docker-environment.md` : statuts D-02/D-03/D-04/D-09/D-10/D-13/D-15, Streamlit exclu, lecture directe Parquet, Redis TTL 300 s, condition académique, PDF non régénéré.
- `docs/13-processing-and-parquet-analysis.md` : §5 architecture retenue (Option A, Job A/B, médiane nulle, condition académique), statut historique aligné.
- `docs/14-analytical-pipeline-architecture.md` : en-tête, §1–§14, Mermaid corrigé (`Job A retenu`, `Job B retenu`, `OPTB`), tableau D-01..D-16, conditions résiduelles, journal.
- `docs/cahier-des-charges.md` : Markdown v1.6 aligné sur les décisions (sections 1 à 15, FR/NFR, roadmap, registre, ADR, risques, livrables, conclusion, glossaire) ; PDF non régénéré.

**ADR (`docs/adr/`)**
- `ADR-001` (D-16 confirmée), `ADR-003` (Accepted, D-04/D-13), `ADR-004` (Accepted, D-03/D-13, Job A/B, condition académique visible), `ADR-005` (Accepted, D-05/D-06/D-14), `ADR-006` (Accepted, D-07/D-08/D-09/D-15), `ADR-007` (Accepted, D-10 TTL 300 s/`run_id` actif/fallback/benchmark différé), `ADR-008` (Accepted, D-11 24 h/baselines t-24 h et t-168 h), `ADR-009` (Accepted, D-02/D-04/D-09/D-15), `README.md` (statuts et date). `ADR-002` non modifié.

**Contrats (`specs/001-core-analytics/contracts/`)**
- `README.md`, `mapper-reducer-contracts.md` (Java natif Parquet, Job A/B, médiane nulle, JSONL intermédiaire possible, invariants conservés), `mongodb-collections.md` (six collections, index, `explain("executionStats")`), `redis-cache.md` (clé avec `run_id`, TTL 300 s, fallback, benchmark différé), `api.md` (D-09/D-10/D-12/D-15, valeurs `TBD` bornées non inventées).

**Spécification Spec Kit (`specs/001-core-analytics/`)**
- `spec.md`, `plan.md`, `research.md`, `data-model.md`, `tasks.md`, `quickstart.md` : statuts, décisions closes, conditions résiduelles, FR/NFR/contrats/tâches alignés ; T019 close par D-13 ; T008 ouverte (condition académique) ; aucune tâche d'implémentation non exécutée cochée.

**Rapport**
- `docs/reviews/mission008a-architecture-decision-closure-report.md` : présent rapport.

**Fichiers historiques non modifiés** : `docs/reviews/mission00*`, `docs/reviews/mission008-cluster-b-report.md`, `docs/reviews/parquet-hadoop-ingestion-study.md`, `docs/reviews/audit-infrastructure-docker-2026-12-25.md`, `reports/`, ainsi que tout code et tout diagramme.

## 6. Constats d'exécution

- **Aucun code applicatif** écrit ou modifié.
- **Aucun conteneur** démarré/arrêté, **aucun benchmark**, **aucune modification de volume/données HDFS**, **aucun formatage NameNode**.
- **Aucun commit ni push** : modifications laissées dans l'arbre de travail pour revue du propriétaire.
- **Condition académique D-03** : ni vérifiée ni inventée ; visible dans le registre, les ADR, les specs, le cahier des charges et ce rapport.
- **PDF du cahier des charges** : non régénérable sur l'hôte (outils absents) ; seul le Markdown source est à jour (v1.6).

## 7. Proposition de prochaine mission (non démarrée)

**Mission 009 proposée — implémentation du socle B de production et préparation des entrées Java (documentation + code qualité).** Contenu indicatif :
1. Vérifier formellement la condition académique D-03 (T008) avec le professeur/encadrant et consigner la réponse ; si contrainte incompatible, escalader et rouvrir D-03/D-13 par décision documentée.
2. Implémenter les règles D-05/D-06/D-14 sur `src/quality/`/`src/features/` (rejet minimal, flags, sous-ensembles valides, seuils configurables justifiés par le profilage, heure locale `America/New_York` avec fall-back fusionné, provenance et idempotence) et produire `clean/`/`quarantine/` Parquet par lots bornés, avec réconciliation `raw_rows = valid_rows + rejected_rows` et tests dédiés.
3. Préparer le contrat de sortie des jobs Java MapReduce natifs Parquet (Job A Demande+Performance, Job B OD) sans figer le nombre de mappers/reducers, puis implémenter/tester un premier job Java sur échantillon `clean/` borné.
4. Ne pas démarrer tant que le propriétaire n'a pas validé ce périmètre ; aucune modification HDFS/production sans plan de run et preuves associées.

**Hors périmètre de la Mission 009 proposée :** dashboard, API, cache Redis applicatif, prévision et MongoDB applicatif (à planifier après validation des agrégats), sauf décision contraire du propriétaire.
