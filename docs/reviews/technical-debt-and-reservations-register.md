# Registre consolidé des réserves techniques et de la dette

**Date d'audit :** 2026-12-31  
**Périmètre :** Missions 001 à 014, `specs/001-core-analytics/tasks.md`, ADR, `docs/10-open-decisions-and-risks.md`, CI, tests, scripts et rapports de revue.  
**Objet :** registre initial de la Mission 014.1 (Phase 0), sans modification technique du code.  
**Règle :** aucune réserve n'est inventée ; chaque entrée renvoie à une observation, un rapport, un test ou un élément vérifiable du dépôt.

## 1. Synthèse initiale

| Statut | Nombre |
|---|---:|
| OPEN | 24 |
| ACCEPTED | 5 |
| DEFERRED | 7 |
| BLOCKED | 0 |
| **Sous-total réserves courantes (R-001 à R-036)** | **36** |
| CLOSED (antérieures, traçabilité) | 4 |
| **Total avec traçabilité** | **40** |

**Types distingués :**

- **Défaut réel** : comportement ou couverture manquante dans le périmètre actuel.
- **Amélioration qualité** : fiabilité, performance, maintenabilité ou observabilité perfectible.
- **Limite structurelle** : hôte unique, architecture locale, périmètre MVP, absence de HA.
- **Limite données/périmètre** : Yellow Taxi 2025 uniquement, aucune donnée 2026, définition D-07.

**Priorités :** P0 bloquant la fiabilité immédiate ; P1 critère obligatoire de la Mission 014.1 ou réserve structurante ; P2 significatif mais non bloquant ; P3 amélioration ou limite documentée.

## 2. Registre initial

| ID | Type | Mission source | Problème | Catégorie | Priorité | Impact | Correction proposée | Critère de fermeture | Statut |
|---|---|---|---|---|---|---|---|---|---:|---|
| R-001 | Défaut réel | 013, 014, T076 | La vérification Playwright réelle 25/25 n'est pas exécutée par le workflow CI principal ; T076 reste non terminée. | Tests / CI | P1 | validation locale non reproduite à chaque modification ; régression possible non détectée | Ajouter un job CI E2E reproductible avec services contrôlés et données de test dédiées. | Job CI vert exécutant T076 ; un échec E2E fait échouer le job ; artefacts en échec. | OPEN |
| R-002 | Défaut réel | 013, 014 | `frontend/scripts/verify-real-backend.mjs` dépend de l'API, MongoDB et Redis locaux contenant `nyc_mobility` ; aucune fixture E2E déterministe n'existe. | Tests / Fiabilité | P1 | E2E non exécutable en CI et dépendant des données de production ; résultats non déterministes | Créer un jeu de données E2E minimal isolé (base éphémère, run dédié) et paramétrer les URLs/services. | E2E reproductible sans `nyc_mobility`, sans donnée de production, sans service externe. | OPEN |
| R-003 | Défaut réel | 013, 014 | La vérification E2E ne couvre pas explicitement les états d'erreur API, les états vides, les sélections zone/période et plusieurs cas de valeurs nulles (seule la médiane `Indisponible` est contrôlée). | Tests | P2 | parcours critiques demandés par T076 partiellement vérifiés | Ajouter des scénarios contrôlés : vue vide, erreur 503/réseau, sélection zone/période, valeurs `null` et absence d'observation Forecast. | Scénarios E2E nommés et PASS, exécutés en CI, avec preuves. | OPEN |
| R-004 | Amélioration qualité | 013 | Le chunk partagé de graphiques reste volumineux (dernier build : `chart` 421,95 kB / 121,41 kB gzip ; entrée 310,20 kB / 98,12 kB gzip) ; aucune analyse de composition ni seuil de budget n'est versionné. | Performance frontend | P2 | temps de chargement initial et coût de première vue | Analyser la composition, vérifier les imports Recharts, optimiser/splitter sans retirer de fonctionnalité, définir des seuils mesurés. | Rapport avant/après avec chunks, seuils justifiés, lint/tests/build/E2E PASS. | OPEN |
| R-005 | Amélioration qualité | 013 | Aucune mesure de performance frontend au-delà de la taille du build (pas de temps de rendu/chargement). | Performance frontend | P3 | gain réel difficile à démontrer au-delà du bundle | Mesurer chargement/rendu de façon légère et reproductible ou documenter la limite. | Mesure reproductible ou limite acceptée avec justification. | OPEN |
| R-006 | Défaut réel | 012, 013, 014 | Le benchmark Redis est séquentiel mono-client ; aucune mesure sous concurrence (p50/p95/p99, throughput, taux d'erreur) n'existe. | Performance backend | P1 | comportement multi-utilisateur inconnu | Établir une baseline concurrente bornée sur endpoints principaux, Redis actif/indisponible, puis décider d'optimiser. | Rapport reproductible avec configuration, concurrence, latences, throughput, erreurs, limites. | OPEN |
| R-007 | Amélioration qualité | 012 | Sur un hit Redis, `AnalyticsService` lit encore MongoDB (`pipeline_runs`, `zones`) ; gain limité sur les endpoints courts (~−21 à −23 %). | Performance backend | P2 | latence plancher des endpoints courts | Mesurer l'impact sous concurrence ; mettre en cache les métadonnées uniquement si le gain mesuré le justifie. | Décision documentée avec mesure avant/après ou justification de conservation. | OPEN |
| R-008 | Amélioration qualité | 011, 012 | `count_documents` OD sur une plage de 31 jours sans filtre peut examiner beaucoup de clés ; non mesuré. | Performance backend | P2 | requête OD large potentiellement coûteuse | Mesurer les requêtes OD larges, index et `explain` ; optimiser ou borner si nécessaire. | Mesure documentée et décision (optimisation ou limite acceptée). | OPEN |
| R-009 | Amélioration qualité | 012 | `CacheMetrics` est en mémoire par processus, sans export Prometheus ni endpoint d'administration (D-15). | Observabilité | P3 | pas de supervision externe des hits/fallbacks | Documenter la limite ou proposer une exportation compatible D-15 sans nouvel endpoint public. | Décision documentée (implémentation ou acceptation). | DEFERRED |
| R-010 | Défaut réel | 011, 012, 014 | Les intégrations MongoDB/API (11), Redis (6) et forecast (3) sont opt-in et hors CI. | Tests / CI | P1 | régressions d'intégration non détectées à chaque modification | Ajouter en CI des services éphémères Mongo/Redis et exécuter les intégrations isolées. | Job CI avec services éphémères, bases/préfixes isolés, aucune base partagée. | OPEN |
| R-011 | Défaut réel | 010, 010-C | Les scans CVE (`pip-audit`, Trivy) ne sont pas dans la CI. | Sécurité / CI | P2 | vulnérabilités `pip`/images non détectées automatiquement | Ajouter au minimum `pip-audit` en CI et documenter le périmètre Trivy (images lourdes). | Étape CI reproductible et preuve de résultat ; limites Trivy explicites. | OPEN |
| R-012 | Limite structurelle | 010, 010-C | Les 5 tests d'intégration HDFS nécessitent le Lab B réel (multi-conteneurs, ressources) et restent hors CI. | Tests / Infrastructure | P3 | non-régression HDFS non automatisée en CI standard | Maintenir la procédure opt-in ; envisager un runner dédié si disponible. | Procédure reproductible ou runner dédié documenté ; pas de faux PASS. | DEFERRED |
| R-013 | Limite structurelle | 010-C, correctif runtime | L'image de base `apache/hadoop:3.5.0` conserve des vulnérabilités OS/jars résiduelles (hors `snappy-java` corrigé). | Sécurité / Infrastructure | P2 | risque faible en local loopback, moyen/élevé si exposition | Maintenir loopback, requalifier les findings et planifier mise à jour image avec scan/non-régression. | Scan ciblé et plan de remédiation ou acceptation documentée. | DEFERRED |
| R-014 | Amélioration qualité | 010 | S-08 : images référencées par tags mutables ; digests non épinglés dans les fichiers d'exploitation. | Sécurité / Supply chain | P2 | reproductibilité et intégrité des images | Épingler les digests après validation ou documenter la politique de tags. | Digests versionnés ou décision de politique documentée. | DEFERRED |
| R-015 | Défaut réel | 001, 010-C | Sauvegarde tar du NameNode testée en lecture seule, mais aucune restauration réelle n'a été exécutée ; procédure `mongodump`/`mongorestore` non testée. | Fiabilité / Sauvegarde | P1 | capacité de restauration non prouvée | Exécuter une restauration contrôlée dans une cible temporaire isolée (sans toucher aux volumes/bases existants). | Restauration vérifiée (intégrité/comptage/hash) avec procédure et preuve. | OPEN |
| R-016 | Amélioration qualité | 001, 012 | Aucune politique de sauvegarde périodique définie (fréquence, rétention, cible). | Fiabilité / Exploitation | P2 | perte de données ou absence de point de restauration récent | Proposer une stratégie minimale adaptée au projet local (contenus, fréquence, rétention, test). | Stratégie documentée et testée au moins une fois. | OPEN |
| R-017 | Défaut réel | 011 | Le comportement MongoDB indisponible est couvert par tests unitaires avec URI injoignable, mais pas par une preuve d'exploitation réelle (API enfant, vraie panne contrôlée). | Fiabilité | P1 | risque de réponse vide présentée comme valide en cas de panne | Exécuter un scénario API réel avec MongoDB injoignable et vérifier 503 structuré; compléter les tests si gap. | Scénario reproductible avec résultat attendu/observé, preuve et verdict PASS/FAIL. | OPEN |
| R-018 | Défaut réel | 012 | Le fallback Redis est testé par URI injoignable, mais pas par un scénario réel de panne/redémarrage du service Redis avec l'API active. | Fiabilité | P2 | comportement de reprise non démontré en conditions réelles | Tester un scénario contrôlé de Redis indisponible puis rétabli avec API active, sans toucher aux données métier. | PASS avec latence/erreur, logs, réponse métier identique, reprise miss/hit. | OPEN |
| R-019 | Défaut réel | 012, 014 | L'isolation de cache par `model_version` de prévision n'a pas de test d'intégration réel dédié ; risque de confusion entre versions du modèle. | Fiabilité / Cache | P2 | prévision d'une version servie pour une autre | Ajouter un test d'intégration avec deux versions de modèle et vérifier clés/réponses distinctes. | Test réel PASS démontrant absence de fuite inter-versions. | OPEN |
| R-020 | Défaut réel | 014 | Évaluation sur un seul split chronologique ; variance temporelle non quantifiée. | ML / Validation | P1 | stabilité du modèle inconnue sur plusieurs fenêtres | Réaliser une évaluation rolling-origin sur plusieurs fenêtres 2025, paramètres figés, sans utiliser le test pour sélectionner. | Rapport rolling-origin reproductible, sans leakage, limites explicites. | OPEN |
| R-021 | Défaut réel | 014 | En décembre 2025, `seasonal_blend_v1` (MAE 12,499) est battu par la baseline naïve A (12,185). | ML / Performance | P1 | dégradation sur période atypique | Analyser la période par segment et formaliser la décision (limite acceptée ou amélioration justifiée). | Analyse par segment et décision documentée avec preuve. | OPEN |
| R-022 | Défaut réel | 014 | Zones à faible volume : MAE sur heures observées seulement, biais haussier possible, prédictions non nulles sur heures creuses. | ML / Fiabilité | P1 | interprétation trompeuse des prévisions zones creuses | Analyser par segment, quantifier couverture/biais et documenter l'usage ou ajouter garde-fou si justifié. | Analyse documentée et décision/précaution explicite dans rapport/API/UI si nécessaire. | OPEN |
| R-023 | Défaut réel | 014 | Pas d'analyse séparée pointe/creux, semaine/week-end, périodes atypiques ni zones forte/moyenne/faible demande au-delà des diagnostics mensuels/faible volume. | ML / Validation | P1 | performance hétérogène non mesurée | Produire l'analyse par segments imposée par la Phase 5.2. | Tableaux par segment avec échantillons et métriques, limites explicites. | OPEN |
| R-024 | Limite données/périmètre | 001, 014 | Prévisions rétrospectives 2025 uniquement ; aucune donnée 2026, aucune prévision 2026 valide. | ML / Périmètre | P2 | généralisation 2026 non démontrable | Conserver la mention obligatoire et ne jamais présenter 2025 comme prévision 2026. | Mention présente API/UI/rapports ; aucun claim 2026. | ACCEPTED |
| R-025 | Limite structurelle | 009 | `median_duration_min = null` par D-07 ; médiane exacte non calculée. | Données / Périmètre | P3 | KPI médiane indisponible | Maintenir l'affichage « Indisponible » et la décision D-07. | Décision et UI cohérentes ; aucune approximation silencieuse. | ACCEPTED |
| R-026 | Limite structurelle | 005, 008, 009 | Hôte physique unique et RF=2 logique sur deux conteneurs ; pas de HA ni tolérance aux pannes physique. | Infrastructure | P2 | pas de haute disponibilité réelle | Documenter comme limite structurelle du labo ; ne pas extrapoler les performances. | Limite explicite dans docs et rapports. | ACCEPTED |
| R-027 | Limite structurelle | 001, 010-C | Override systemd `TimeoutStopSec>=60s` non appliqué (configuration hôte hors dépôt). | Infrastructure / Exploitation | P2 | arrêt de l'hôte peut tuer dockerd avant fin d'arrêt Hadoop | Conserver la procédure proposée ; application soumise à décision humaine/sudo. | Décision humaine et test reboot contrôlé ou acceptation explicite. | DEFERRED |
| R-028 | Limite structurelle | 011, 012 | Pas d'authentification ni de rate limiting ; API/dashboard locaux loopback (D-15). | Sécurité | P2 | acceptable localement, inacceptable en exposition publique | Maintenir loopback et réévaluer D-15 avant toute exposition (Kiri incluse). | Revue D-15 documentée avant exposition ; aucun port public par défaut. | ACCEPTED |
| R-029 | Amélioration qualité | 010, 014 | Revue visuelle perceptuelle des 4 SVG Archify non réalisée (`visualReview: not-requested`). | Documentation | P3 | qualité visuelle non confirmée par humain | Demander revue visuelle utilisateur ou documenter la limite. | Revue effectuée ou limite acceptée. | DEFERRED |
| R-030 | Défaut réel | 010, 012, 013, 014 | Dérive documentaire : statuts de commit/CI/tâches obsolètes, ex. Mission 014 déjà corrigée mais Mission 012/013 mentionnent encore « non commité » sans contexte daté, et plusieurs tâches T029/T035/T080–T088 sont décochées malgré des preuves. | Gouvernance / Documentation | P2 | confusion entre état daté et état courant | Auditer chaque déclaration vérifiable, corriger les statuts courants, préserver les rapports datés sans réécrire leurs résultats. | Registre + documents cohérents, liens vérifiés, `git diff --check` ; tâches alignées sur preuves. | OPEN |
| R-031 | Amélioration qualité | 010, 010-C | Tests de contrat C complets et orchestration `run_analytics.py` avec faux YARN/WebHDFS absents. | Tests | P3 | orchestration non couverte unitairement | Ajouter des tests ciblés ou documenter la réserve. | Tests ajoutés ou réserve explicitement acceptée/différée avec condition. | OPEN |
| R-032 | Amélioration qualité | 011, 012 | Avertissement `StarletteDeprecationWarning` (`TestClient`/`httpx`) non traité. | Maintenabilité | P3 | bruit dans les tests, risque lors d'une future mise à jour | Identifier la migration compatible et planifier la correction. | Avertissement éliminé ou plan documenté. | OPEN |
| R-033 | Défaut réel | 014, T076 | Le script E2E écrit par défaut dans `reports/evidence/mission014/` et ne produit pas de rapport/trace dédiés en cas d'échec dans un répertoire d'artefacts CI. | Tests / CI | P2 | preuves écrasées, diagnostic CI insuffisant | Paramétrer le répertoire de sortie, séparer preuves locales/CI, capturer traces/erreurs en échec. | Répertoire d'artefacts configurable, upload CI en échec, preuves non écrasées. | OPEN |
| R-034 | Amélioration qualité | 011, 012, 014 | Le run actif est résolu par `dataset_version`/`run_id` ; un seul run actif est supposé, et la gestion d'un nouveau `dataset_version`/modèle n'est testée que partiellement. | Fiabilité / API | P3 | confusion possible lors d'une nouvelle publication | Vérifier/couvrir la sélection du dernier run `SUCCEEDED` et l'isolation par `dataset_version`. | Tests réels/unitaires PASS sur nouveau run et nouveau dataset. | OPEN |
| R-035 | Limite structurelle | 001, 012 | Redis est volatil sans persistance (D-10) et non sauvegardé ; `redis_data` non monté. | Fiabilité / Infrastructure | P3 | cache perdu au redémarrage, données métier intactes | Conserver la décision ; vérifier le comportement de reprise documenté. | Comportement vérifié et documenté ; MongoDB source de vérité. | ACCEPTED |
| R-036 | Limite structurelle | 001, 011 | Aucun service API/frontend dans `docker-compose.dev.yml` ni compose de démonstration ; démarrage local en deux processus. | Exploitation | P3 | démarrage moins intégré pour la démonstration | Documenter le démarrage actuel ; compose démo hors périmètre ou différé. | Limite documentée / décision explicite. | DEFERRED |

## 3. Réserves antérieures déjà fermées (traçabilité)

Ces réserves ne sont plus ouvertes ; elles sont conservées pour éviter leur disparition silencieuse.

| ID | Mission source | Problème initial | Correction / preuve | Statut |
|---|---|---|---|---:|
| H-001 | 001 | Repli applicatif Redis non testable (API absente) | Fallback implémenté et testé (Missions 012 et 014 ; tests unitaires + intégrations Redis réelles isolées). | CLOSED |
| H-002 | 010 | `snappy-java 1.1.10.4` dans les images runtime Hadoop | Images dev/Lab B reconstruites avec `1.1.10.9`, jar/WAR vérifiés, scan Trivy 0 vuln `snappy-java`, non-régression Snappy/Parquet (`docs/reviews/runtime-snappy-java-remediation-2026-12-30.md`). | CLOSED |
| H-003 | 011 | Prévision, collection `forecast_hourly_zone` et cache applicatif non implémentés | Missions 012 et 014 : cache-aside Redis, 6 288 documents de prévision publiés, endpoint et vue Forecast testés. | CLOSED |
| H-004 | 012 | Aucun benchmark Redis/API réel | `scripts/benchmark_redis_cache.py` et `reports/evidence/mission012-redis-benchmark.json` (5 catégories × 4 modes, validations PASS). | CLOSED |

## 4. Correspondance réserves → phases Mission 014.1

| Phase | Réserves principalement traitées |
|---|---|
| Phase 0 | Audit transversal et présent registre |
| Phase 1 — CI/E2E | R-001, R-002, R-003, R-010, R-033 |
| Phase 2 — Frontend | R-004, R-005 |
| Phase 3 — Charge backend | R-006, R-007, R-008 |
| Phase 4 — Fiabilité/pannes | R-015, R-016, R-017, R-018, R-019, R-034 |
| Phase 5 — Prévision | R-020, R-021, R-022, R-023 |
| Phase 6 — Gouvernance | R-030, R-031, R-032, R-011, R-012, R-013, R-014, R-009, R-027, R-029, R-036 |
| Hors correction / accepté | R-024, R-025, R-026, R-028, R-035 |

## 5. Preuves d'audit consultées

- `docs/reviews/mission001` (audit Docker), `mission009-production-pipeline-report.md`, `mission010-global-audit-report.md`, `mission010c-final-closure-report.md`, `mission011-api-foundation-report.md`, `mission012-redis-cache-report.md`, `mission013-dashboard-foundation-report.md`, `mission014-forecasting-report.md`, `runtime-snappy-java-remediation-2026-12-30.md`.
- `docs/10-open-decisions-and-risks.md`, `docs/12-docker-environment.md`, `docs/09-testing-and-validation-criteria.md`.
- `specs/001-core-analytics/tasks.md` (tâches non cochées et mentions partielles).
- `.github/workflows/ci.yml`, `frontend/scripts/verify-real-backend.mjs`, `frontend/package.json`, `frontend/src/app/App.tsx`, `scripts/benchmark_redis_cache.py`.
- Mesures de baseline du 2026-12-31 : `pytest -q` → **157 passed, 25 skipped, 1 warning** ; frontend lint OK ; `vitest` → **45 passed** ; build production OK (`chart` 421,95 kB / 121,41 kB gzip, entrée 310,20 kB / 98,12 kB gzip) ; services locaux observés : MongoDB et Redis healthy, Lab B healthy ; hôte 4 vCPU, ~2,8 GiB disponibles au moment de l'audit (charge modérée requise pour tout benchmark).

## 6. Règles de mise à jour

- Une réserve ne passe à `CLOSED` qu'avec une preuve mesurable (test, rapport, JSON, log archivé).
- Une réserve `ACCEPTED` ou `DEFERRED` conserve une justification technique, un impact et, pour `DEFERRED`, une condition de reprise.
- Les rapports de missions antérieurs restent datés : on corrige les déclarations courantes obsolètes, sans réécrire les résultats ni améliorer artificiellement un verdict.
- Ce registre est le document de référence pour le suivi de la Mission 014.1 ; le rapport final doit lister chaque changement de statut.
