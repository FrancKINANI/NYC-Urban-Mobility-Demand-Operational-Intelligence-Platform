# Mission 014.1 — Plan d'exécution initial

**Date :** 2026-12-31  
**Statut :** Phase 0 terminée ; **aucune modification technique commencée** avant présentation et validation de ce plan.  
**Registre associé :** [`technical-debt-and-reservations-register.md`](technical-debt-and-reservations-register.md).  
**Décision de référence :** `0b340623` est le dernier commit contenant la Mission 014 ; le commit de documentation postérieur `3a5de90` est déjà présent sur `main`. Aucun commit/push ne sera effectué dans cette mission sans autorisation explicite.

## 1. Objectif et garde-fous

Priorité : **fermer ou statuer chaque réserve existante** sans ajouter de fonctionnalité métier, sans modifier les données historiques, sans supprimer de volumes/bases et sans masquer les échecs.

Garde-fous :

1. Aucun changement de modèle ou de résultats métier sans justification expérimentale ; la prévision publiée `seasonal_blend_v1` reste inchangée.
2. Aucune suppression de test, aucune assertion affaiblie, aucune erreur avalée pour obtenir un vert.
3. Toute opération sur les services reste non destructive : bases éphémères ou préfixes isolés, restauration dans une cible temporaire, jamais `down -v` ni suppression de volume.
4. L'hôte n'a que ~2,8 GiB disponibles et 4 vCPU : benchmarks bornés, pas de charge lourde, pas de démarrage Hadoop inutile.
5. Les preuves de la Mission 014 restent intactes ; les nouvelles preuves vont dans `reports/evidence/mission014-1/`.
6. Chaque réserve fermée reçoit une preuve ; les réserves non fermées restent dans le registre avec raison et condition de reprise.

## 2. État de départ vérifié (Phase 0)

| Élément | État observé |
|---|---|
| Git | branche `main`, dernier commit `3a5de90` ; arbre de travail propre au début de l'audit ; `0b340623` contient la Mission 014. |
| Backend | `pytest -q` → **157 passed, 25 skipped, 1 warning** (les 25 skips sont les intégrations HDFS/MongoDB/Redis opt-in). |
| Frontend | `npm run lint` OK ; `npm test` → **45 passed** ; `npm run build` OK. |
| Bundle | entrée 310,20 kB / 98,12 kB gzip ; chunk `chart` 421,95 kB / 121,41 kB gzip ; vues 6–10 kB. |
| Services | `nyc-mobility-mongodb` healthy, `nyc-mobility-redis` healthy, Lab B master/worker1/worker2 healthy ; Hadoop dev non démarré. |
| CI | `.github/workflows/ci.yml` : jobs `checks` (pytest unitaires, liens, compose, syntaxe), `frontend` (lint/test/build), `java` (Maven verify). Pas de job E2E, pas de services MongoDB/Redis, pas de CVE. |
| E2E actuel | `frontend/scripts/verify-real-backend.mjs` nécessite API + MongoDB `nyc_mobility` + Redis + Chromium local ; 25 vérifications, écrit dans `reports/evidence/mission014/`. |

## 3. Priorisation et dépendances

| Ordre | Lot | Réserves | Priorité | Dépendances | Risque |
|---:|---|---|---|---|---|
| 1 | Baseline & cadrage documentaire | R-030, traçabilité | P1 | Aucune | Faible |
| 2 | Évaluation temporelle et segments de prévision | R-020, R-021, R-022, R-023 | P1 | MongoDB local en lecture seule | Faible (lecture seule) |
| 3 | Fiabilité réelle et sauvegarde/restauration contrôlée | R-015, R-016, R-017, R-018, R-019 | P1 | Services locaux, bases éphémères | Moyen maîtrisé (isolation stricte) |
| 4 | Benchmark concurrent backend | R-006, R-007, R-008 | P1 | API/MongoDB/Redis locaux, charge bornée | Moyen maîtrisé (concurrence bornée) |
| 5 | E2E déterministe et CI | R-001, R-002, R-003, R-010, R-033 | P1 | MongoDB/Redis éphémères, build frontend, Chromium | Moyen (modification du workflow CI) |
| 6 | Bundle frontend et budgets | R-004, R-005 | P2 | Build/lint/tests/E2E du lot 5 | Faible |
| 7 | CI sécurité et réserves différées/acceptées | R-009, R-011 à R-014, R-027, R-029, R-031, R-032, R-034, R-036 | P2/P3 | CI, réseau, décisions humaines | Faible à moyen |
| 8 | Rapport final et clôture gouvernance | Toutes | P1 | Lots 1–7 | Faible |

**Chemin critique :** lot 1 → lot 4 (baseline avant optimisation) → lot 5 (CI E2E) → lot 6 → lot 8.

## 4. Description détaillée des interventions et critères d'acceptation

### Lot 1 — Baseline et gouvernance documentaire (Phase 6 préparatoire)

- Vérifier les déclarations de statut Git/CI/tâches dans les documents courants et rapports datés ; corriger les incohérences vérifiables sans réécrire les résultats passés.
- Auditer `tasks.md` pour distinguer les tâches réellement faites avec preuves de celles partielles/obsolètes.
- **Critères :** aucun statut courant faux sur le commit/CI ; tâches alignées sur preuves ; registre tenu à jour ; liens et `git diff --check` OK.

### Lot 2 — Validation temporelle du modèle de prévision (Phase 5)

- Utiliser `demand_hourly_zone` réel en lecture seule ; ne pas modifier la collection publiée ni `seasonal_blend_v1`.
- Évaluer rolling-origin sur plusieurs fenêtres 2025 avec **hyperparamètres figés** issus de la sélection validation Mission 014. Ne pas réutiliser le test final pour sélectionner de nouveaux hyperparamètres.
- Comparer baselines A (t-24 h), B (t-168 h), profil seul et blend sur les mêmes masques ; analyser par segments : volume zone, pointe/creuse, semaine/week-end, mois/périodes atypiques.
- Produire `reports/evidence/mission014-1/forecast-rolling-origin.json` et un rapport/extrait dans le rapport final ; expliciter les fenêtres, échantillons, couverture et limites.
- **Critères :** évaluation temporelle documentée, comparaison équitable, absence de leakage, segments complets, limites explicites, aucune modification du modèle sans justification expérimentale.

### Lot 3 — Fiabilité et sauvegarde/restauration (Phase 4)

Scénarios reproductibles, chacun avec procédure, attendu, observé, preuve et verdict PASS/FAIL :

1. **Redis indisponible avec API réelle** : API enfant avec Redis injoignable, MongoDB réel en lecture seule → `/health` `redis=unavailable`, réponses métier 200 `cached=false`, logs d'erreur sans secret ; puis Redis réel rétabli → miss puis hit.
2. **MongoDB indisponible** : API enfant avec URI MongoDB injoignable → `/health` et endpoints analytiques/forecast en `503 MONGODB_UNAVAILABLE` structuré, jamais de `data: []` ou résultat vide valide.
3. **Cache incohérent/TTL/versions** : entrée corrompue remplacée, expiration TTL, et test d'isolation de deux `model_version` forecast sur clés et réponses distinctes (R-019).
4. **Redémarrage** : vérifier la reprise Redis/API après indisponibilité ; ne pas redémarrer MongoDB sans nécessité ; si un redémarrage de service est envisagé, demander validation préalable.
5. **Sauvegarde/restauration contrôlée** : créer une sauvegarde temporaire (MongoDB `mongodump` et/ou export ciblé) puis restaurer uniquement dans une base/cible temporaire `*_restore_test_*`, vérifier comptages/clés/hash, supprimer la cible temporaire. Pour HDFS, ne jamais toucher aux volumes existants : utilisable uniquement via cible temporaire ; sinon documenter la lacune sans prétendre l'avoir testée.
6. **Politique de sauvegarde minimale** : documenter contenus critiques, fréquence, rétention, emplacement hors dépôt et test de restauration.

- **Critères :** preuve PASS/FAIL pour chaque scénario, aucune suppression de volume/base existante, procédure de restauration documentée, limites clairement tracées.

### Lot 4 — Performance backend et charge concurrente (Phase 3)

- Établir d'abord une **baseline avant toute optimisation** avec le benchmark existant et/ou un script concurrent borné.
- Mesurer : endpoints principaux (`overview`, `demand` zone/semaine et toutes zones/jour, `performance`, `od-flows`, `forecast`) ; modes cache hit, miss, accès direct MongoDB (cache désactivé), Redis indisponible/fallback ; concurrence modérée (ex. 1, 2, 4, 8 workers selon mémoire) ; période plus large (ex. 7 jours ou 31 jours borné par endpoint).
- Métriques : latence médiane, p95, p99 si échantillon suffisant, throughput, taux d'erreur, mémoire si mesurable ; nombre de requêtes et configuration complets.
- Analyser les goulots (métadonnées MongoDB sur hit, requête OD 31 jours, pool Redis) ; décider optimisation uniquement si justifiée par la mesure. Ne pas inventer de seuil : seuils proposés à partir du matériel 4 vCPU/~2,8 GiB disponibles et de la baseline.
- **Critères :** rapport reproductible (`reports/evidence/mission014-1/`), baseline avant/après si optimisation, limites de l'expérience, aucune saturation de l'hôte.

### Lot 5 — E2E déterministe et intégration CI (Phase 1)

**Conception cible :**

- Ajouter un script de seed de fixture E2E isolé (base MongoDB éphémère `nyc_mobility_e2e_<uuid>` ou service CI dédié ; préfixe Redis unique), sans lire ni modifier `nyc_mobility`.
- Le jeu de test doit fournir un run `SUCCEEDED`, des zones, les agrégats demand/performance/od et une prévision 24 h déterministes, avec des cas `null`/zone creuse et une période vide.
- Adapter `verify-real-backend.mjs` pour accepter `MONGODB_DB`/API/frontend URLs, un répertoire de preuves `EVIDENCE_DIR` séparé et des scénarios d'erreur/état vide. Conserver les vérifications existantes.
- Ajouter un job CI `e2e` avec services MongoDB 8 / Redis 8 éphémères (ports loopback du runner), démarrage API + frontend (build/preview ou dev), installation Chromium, exécution E2E ; en cas d'échec, uploader captures/JSON/traces dans des artefacts GitHub Actions.
- Les intégrations MongoDB/Redis/forecast existantes (R-010) peuvent être exécutées dans le même job de services éphémères, sans base de production.
- Ne pas dépendre de services externes non contrôlés ; ne pas ajouter de dépendance sans justification (Chromium/outillage Playwright à justifier).
- **Critères :** E2E reproductible localement et en CI ; un échec E2E échoue le job ; artefacts conservés en échec ; aucune donnée de production ; workflows existants inchangés/fonctionnels ; si une partie n'est pas réalisable, statuer `DEFERRED/BLOCKED` avec preuve et ne pas déclarer T076 terminée.

### Lot 6 — Frontend performance (Phase 2)

- Analyser la composition du build (sans ajouter de dépendance lourde si possible) : identifier la part React/Router/TanStack/Recharts et les chunks.
- Vérifier les imports Recharts (imports barrel vs ciblés), le lazy loading des routes et envisager un splitting plus fin des graphiques sans dégrader la navigation.
- Mesurer avant/après ; définir des budgets justifiés (ex. entrée, chunk graphique, total initial) dans la documentation/CI si stable.
- Ne pas supprimer de fonctionnalité pour réduire artificiellement le bundle.
- **Critères :** mesures avant/après, chunks documentés, seuils cohérents, lint/tests/build et E2E des routes PASS.

### Lot 7 — CI sécurité, réserves différées/acceptées

- Ajouter une étape CI `pip-audit` (et documenter la stratégie Trivy sans télécharger d'images lourdes en CI si non faisable) pour R-011 ; exécuter localement si possible.
- Reclasser explicitement dans le registre, avec justification : R-009, R-012, R-013, R-014, R-027, R-029, R-031, R-032, R-034, R-036 ; ne fermer que ce qui est prouvé.
- Aucune modification système/systemd, aucun changement d'image Hadoop ou de volume.
- **Critères :** chaque réserve a un statut final, une preuve ou une justification ; aucune réserve ne disparaît.

### Lot 8 — Rapport final et vérification

- Exécuter : `pytest -q`, tests d'intégration opt-in sur cibles isolées, `npm run lint`, `npm test`, `npm run build`, E2E Playwright, scénarios de fiabilité, benchmarks, vérification de cohérence documentaire et `git diff --check`.
- Rédiger `docs/reviews/mission014-1-final-report.md` au format imposé (10 sections) avec résultats exacts, échecs/ignorés, limites et verdict `GO` / `GO WITH RESERVATIONS` / `NO-GO`.
- Mettre à jour le registre et les documents concernés.
- **Critères :** tous les résultats reproductibles et preuves archivées ; aucun commit/push par défaut.

## 5. Décisions nécessaires avant certains lots

| Décision | Lot | Proposition par défaut | Condition |
|---|---|---|---|
| Ajout d'un outillage Chromium/Playwright piloté par CI | Lot 5 | Utiliser Playwright/Chromium avec installation CI dédiée ; justifier toute dépendance ajoutée | Aucune dépendance de production ajoutée ; uniquement dev/CI |
| Services MongoDB/Redis en CI | Lot 5 | Conteneurs de service éphémères, base/préfixe uniques | Aucun accès aux données locales/production |
| Restauration de test | Lot 3 | Sauvegarde et restauration uniquement vers une cible temporaire ; ne jamais toucher aux volumes existants | Si une opération nécessite d'arrêter un service partagé, demander validation |
| Redémarrage Redis/MongoDB réels | Lot 3/4 | Privilégier une API enfant avec URL injoignable ; ne pas arrêter un service existant sans validation | Toute interruption de service existant soumise à validation |
| Modification du modèle de prévision | Lot 2 | Aucune : évaluation du modèle figé uniquement | Toute modification devrait être justifiée expérimentalement et hors périmètre par défaut |
| Application de l'override systemd | Lot 7 | Non appliquée (hors dépôt, sudo) ; reste `DEFERRED` | Décision humaine |
| Revue visuelle des SVG | Lot 7 | Rester `DEFERRED` sauf demande utilisateur | Revue humaine explicite |

## 6. Résultats attendus et critères de sortie de mission

La mission est terminée lorsque :

1. Chaque réserve du registre est dans un état `CLOSED`, `ACCEPTED`, `DEFERRED` ou `BLOCKED` avec justification et preuve.
2. Les lots P1 sont exécutés ou explicitement bloqués/différés avec cause et condition de reprise.
3. Les validations backend/frontend/E2E/fiabilité/benchmarks/prévision sont exécutées et leurs résultats réels sont consignés, échecs et skips inclus.
4. Le rapport final respecte le format imposé et le verdict est justifié par les preuves.
5. Aucune régression, aucune donnée historique modifiée, aucun commit/push sans autorisation.

**Prochaine action après validation :** démarrer par le lot 1 puis le lot 2 (lecture seule), avant toute modification du code applicatif, du workflow CI ou des données.
