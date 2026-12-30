> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Rapport de finalisation documentaire — 2026-12-15

**Mission :** revue complète de la documentation du dépôt avant implémentation du pipeline NYC Urban Mobility Demand & Operational Intelligence Platform.
**Périmètre :** README, docs, ADR, specs Spec Kit, contrats, diagrammes, preuves, placeholders. Aucun code de pipeline implémenté.

> **Note sur l'état du dépôt (ajoutée le 2026-12-15, hors périmètre initial de la revue).** Lors de la revue de finalisation elle-même, aucun commit ni push n'a été effectué par l'agent. Le travail documentaire de cette revue a ensuite été **committé par le porteur du projet** dans `71912cf` (« docs: finalize project documentation and add cahier des charges », 2026-12-15 21:04:09 +0000), qui inclut notamment le présent rapport, le cahier des charges et sa version PDF. L'historique observé lors de la passe de cohérence ultérieure est : `b27926e`, `08f76ac`, `c055289`, `71912cf` ; `git status -sb` indiquait alors `## main...origin/main` sans divergence (branche locale alignée sur `origin/main`). Ces faits sont des observations Git, pas une affirmation de validation du pipeline ; aucun élément de validation technique supplémentaire n'est inventé.

## 1. Documents modifiés

| Document | Modifications principales |
|---|---|
| `README.md` | État actuel réécrit (Docker retenu et images inspectées, D-03 ouverte, conversion Parquet, Redis absent localement, stack non testée) ; tableau ADR et diagrammes mis à jour ; liens vers les nouveaux documents ; structure et technologies alignées. |
| `docs/README.md` | Carte mise à jour (nouveaux docs, statuts, décisions retenues, synthèse des incohérences corrigées). |
| `docs/01-project-charter.md` | Statut, périmètre Hadoop/Parquet, critères de succès sans « 3 mappers », risque environnement Docker, rôle du professeur sans nombre inventé. |
| `docs/03-data-feasibility-report.md` | Inventaire Docker réel ajouté ; conclusion et prochaines vérifications alignées sur Docker/Parquet ; limites de profilage maintenues. |
| `docs/04-data-plan-and-contracts.md` | Ajout des définitions brut/harmonisé/valide/rejeté/feature, conditions de vérification de `raw_rows = valid_rows + rejected_rows`, conversion Parquet→Streaming, `schema_version`, harmonisation et champs financiers précisés, traçabilité. |
| `docs/05-architecture.md` | Réécriture : Docker, conversion Parquet, architecture Hadoop issue de l'analyse, Redis optionnel ciblé, API/dashboard ouverts, flux actualisé. |
| `docs/06-data-schemas-and-api.md` | Redis requalifié en optionnel non indispensable ; disponibilité à confirmer. |
| `docs/07-implementation-plan.md` | Phase 0/1/2 révisées (Docker à exécuter/tester, conversion Parquet, jobs non figés, médiane, dépendances D-03/D-13). |
| `docs/08-roadmap.md` | Sprints et jalons incluant Docker, persistance et conversion Parquet ; Redis conditionnel ; critères de sortie avec preuves. |
| `docs/09-testing-and-validation-criteria.md` | Définitions de couches, conditions de réconciliation, tests conversion Parquet, tests environnement Docker, V-13 ajouté, V-06 reformulé. |
| `docs/10-open-decisions-and-risks.md` | Transformé en registre central structuré (ID, sujet, contexte, options, impact, dépendances, statut, responsable, condition) pour D-01 à D-16 ; risques et journal mis à jour. |
| `docs/11-glossary.md` | Distinctions mapper logique/classe/tâche/job/reducer, format d'échange, couches, Docker, healthcheck. |
| `docs/adr/README.md` | Index et statuts mis à jour (ADR-009 Accepted pour le choix Docker). |
| `docs/adr/ADR-001-...md` | Référence D-02 mise à jour. |
| `docs/adr/ADR-003-...md` | Chemins HDFS, persistance Docker, sauvegarde/reconstruction, dimensionnement laissé ouvert. |
| `docs/adr/ADR-004-...md` | Réécriture complète : aucun nombre de mappers/reducers figé, analyse des options, conversion Parquet, architecture candidate, médiane, déterminisme numérique. |
| `docs/adr/ADR-005-...md` | Schéma versionné, distinctions de couches, provenance, échange texte, évolution des variantes. |
| `docs/adr/ADR-006-...md` | Clés logiques, idempotence, versionnement des résultats, requêtes attendues, MongoDB 8.0. |
| `docs/adr/ADR-007-...md` | Redis optionnel ciblé, non indispensable, absence d'image locale, précondition de disponibilité. |
| `docs/adr/ADR-008-...md` | Examen préalable des séries, baseline d'abord, zones faible volume, fonctionnalité secondaire. |
| `docs/adr/ADR-009-...md` | Réécriture : D-02 Docker retenue (Accepted pour le choix), inventaire images, volumes, réseau, healthchecks, limites, vérifications restantes. |
| `diagrams/architecture.svg` et `.archify/.../candidate.json` | Libellés « 3 mappers » remplacés par « jobs MapReduce / Streaming » et « D-03 ouverte ». |
| `diagrams/dataflow.svg` et `.archify/.../candidate.json` | Libellé « 3 mappers + reducer » remplacé par « jobs selon analyse » et D-03 ouverte. |
| `diagrams/README.md` | Index des 6 diagrammes, sources/exports, limites et synchronisation. |
| `data/README.md`, `reports/README.md`, `scripts/README.md`, `src/README.md`, `tests/README.md` | Contenu réel local, limites de preuve, structure future alignée (conversion Parquet, pas de mappers figés, tests Docker). |
| `specs/README.md` | État Spec Kit et analyse mis à jour. |
| `specs/001-core-analytics/spec.md` | FR-009/FR-010 réécrits, FR-021 (conversion Parquet) et FR-022 (couches/réconciliation) ajoutés, NFR-009 (cohérence/Redis optionnel), scénarios et critères de succès ajustés, hypothèses Docker/Parquet. |
| `specs/001-core-analytics/plan.md` | Contexte technique Docker/Parquet, arborescence, décisions en attente, références croisées. |
| `specs/001-core-analytics/research.md` | Réécriture : niveaux de preuve, inventaire Docker, Parquet/Streaming, options Hadoop, format d'échange, Redis, prévision, fuseau. |
| `specs/001-core-analytics/data-model.md` | Couches, `schema_version`, `dataset_version`, provenance, réconciliation, médiane, nombre de jobs non figé. |
| `specs/001-core-analytics/quickstart.md` | État Docker/Data, décisions, prérequis, étapes futures révisées. |
| `specs/001-core-analytics/tasks.md` | T014/T015 (analyse docs) cochés ; T016–T018 et T039 ajoutés ; tâches d'implémentation reformulées (Docker, conversion Parquet, jobs non figés, Redis conditionnel, tests réels) et laissées non cochées. |
| `specs/001-core-analytics/analysis.md` | Mise à jour manuelle : FR-021/FR-022, SC-002, V-13, remédiations et constats de finalisation ; distinction explicite « speckit.analyze initial + revue manuelle ». |
| `specs/001-core-analytics/checklists/requirements.md` | Exigences mises à jour, D-02 tranchée, D-03/D-13 ouverts, notes Spec Kit. |
| `specs/001-core-analytics/contracts/README.md` | Contrat des transformations logiques sans nombre fixé, rappels Parquet/Redis/MongoDB. |
| `specs/001-core-analytics/contracts/mapper-reducer-contracts.md` | Réécriture : flux texte issu de Parquet, transformations logiques Demande/Performance/OD, invariants conditionnels, déterminisme numérique, tests conversion. |
| `specs/001-core-analytics/contracts/mongodb-collections.md` | Versionnement des résultats, `schema_version`, requêtes attendues. |
| `specs/001-core-analytics/contracts/redis-cache.md` | Redis optionnel, non indispensable, disponibilité à confirmer, honnêteté des mesures. |
| `specs/001-core-analytics/contracts/api.md` | Pagination, provenance, fallback Redis, framework ouvert. |
| `.specify/memory/constitution.md` | Contraintes Docker/Parquet/architecture Hadoop non figée mises à jour. |
| `diagrams/hadoop-processing.svg`, `diagrams/docker-deployment.svg` | Nouveaux diagrammes édités directement en SVG. |

## 2. Documents créés

| Document | Objet |
|---|---|
| `docs/12-docker-environment.md` | Inventaire réel des images locales, composants Hadoop nécessaires, architecture réseau/volumes/healthchecks envisagée, séparation dev/démo, vérifications restantes. |
| `docs/13-processing-and-parquet-analysis.md` | Terminologie mapper/tâche/job, options Parquet→Streaming, traitements analytiques candidats détaillés, évaluation des architectures Hadoop, architecture candidate, réconciliation. |
| `docs/reviews/documentation-finalization-2026-12-15.md` | Présent rapport. |
| `diagrams/hadoop-processing.svg` | Diagramme de l'architecture Hadoop candidate (D-03 ouverte, pas de « 3 mappers »). |
| `diagrams/docker-deployment.svg` | Diagramme du déploiement Docker envisagé (images présentes vs prévues/à confirmer, volumes, réseau, limites). |

## 3. Incohérences corrigées

1. **Architecture figée « 3 mappers + reducer »** présente dans README, charter, architecture, ADR-004, spec, plan, research, data-model, tasks, analysis, contrats, diagrammes → remplacée par une conception issue de l'analyse, sans nombre de mappers/reducers/jobs présupposé (D-03 ouverte).
2. **Hypothèse implicite que Hadoop Streaming lit directement le Parquet / des lignes JSON** → explicitement corrigée : conversion Parquet → format d'échange texte nécessaire, documentée et ajoutée aux exigences/tâches/tests.
3. **D-02 présentée comme ouverte (cluster école vs Docker)** dans README, charter, quickstart, spec, ADR-009, research, plan, tâches → mise à jour : **Docker retenu**, images réellement inspectées, détails de déploiement à vérifier, aucune affirmation d'opérationnalité.
4. **Absence de distinction des couches** brut/harmonisé/valide/rejeté/feature → définitions ajoutées et reprises dans les contrats/tests/modèle de données.
5. **Conditions de vérification de `raw_rows = valid_rows + rejected_rows` non explicitées** → ajoutées (périmètre identique, classification unique, hors période explicite, comptage des erreurs, `flagged_rows` inclus dans valid).
6. **Médiane potentiellement ambiguë** → rappel systématique de sa non-additivité, `null` explicite ou méthode exacte séparée, jamais d'approximation silencieuse.
7. **Redis présenté comme une composante systématique** → requalifié en cache-aside ciblé et non indispensable à la disponibilité des données ; absence d'image Redis locale consignée (D-10). *Mise à jour ultérieure (passe de cohérence du 2026-12-15) : sur exigence explicite du professeur, Redis est acté comme **obligatoire pour la démonstration**, déployé via Docker (image officielle à tirer) ; voir `documentation-consistency-pass-2026-12-15.md`.*
8. **Redis/MongoDB supposés disponibles** → MongoDB 8.0 présent localement mais non testé ; Redis absent ; D-04 non figé (config image RF=1/128 MiB présentée comme point de départ de développement, pas décision finale).
9. **Framework dashboard implicitement à verrouiller** → marqué ouvert (D-09), avec mention de l'objectif d'apprentissage frontend.
10. **README/data/README affirmaient « aucune donnée stockée ici »** alors que `data/raw/` contient des téléchargements locaux non versionnés → description réelle mise à jour, sans présenter ces fichiers comme corpus complet.
11. **Nom de collection performance** : `performance_hourly_zone` vérifié cohérent entre docs, ADR, contrats, specs, diagramme ERD ; mention de l'ancien `performance_period_zone` conservée uniquement comme correction historique.
12. **Diagrammes incomplets** (pas de diagramme Hadoop conforme à la nouvelle conception, pas de diagramme Docker) → deux diagrammes ajoutés, libellés des diagrammes existants corrigés.
13. **Tâches présentées comme termes techniques figés** → tâches reformulées avec dépendances réelles ; seules les tâches documentaires réellement réalisées restent cochées ; les tâches d'implémentation restent non cochées.
14. **Registre des décisions incomplet** (pas de contexte/options/impact/dépendances/responsable/condition) → structuré pour D-01 à D-16, sans doublon d'identifiant.

## 4. Décisions désormais retenues

- **D-02 : Docker** comme environnement de développement et d'exécution ; architecture décrite dans `docs/12-docker-environment.md` et ADR-009 ; détails (compose, volumes, healthchecks, tests) restent à mettre en œuvre et vérifier.
- **Parquet → Hadoop Streaming** : une conversion explicite est nécessaire ; le format d'échange (JSONL/TSV/hybride) reste ouvert (D-13) et sera choisi par benchmark.
- **Principe de conception Hadoop** : aucun nombre fixe de mappers, reducers ou jobs ; l'architecture découle de l'analyse (D-03 ouverte), avec une architecture candidate (Demande+Performance sur clé heure-zone, OD séparé, option composite à clés préfixées).
- **Règles d'honnêteté** : aucun outil/environnement présenté comme opérationnel sans test réel ; chiffres de faisabilité limités aux mesures (métadonnées 48 fichiers, 3 échantillons) ; pas de généralisation abusive.
- **Redis** : cache optionnel ciblé, jamais source de vérité ni indispensable à toutes les requêtes. *Décision ultérieure du porteur du projet (passe de cohérence du 2026-12-15) : Redis est obligatoire pour la démonstration exigée par le professeur et déployé via Docker ; il reste non critique pour la disponibilité des données.*

## 5. Décisions encore ouvertes

D-01 période finale ; D-03 architecture Hadoop finale (professeur + profilage + benchmark) ; D-04 dimensionnement HDFS (ressources Docker + couches dérivées) ; D-05 seuils qualité/zones 264-265 ; D-06 fuseau/DST ; D-07 grain/médiane/OD ; D-08 index/requêtes MongoDB ; D-09 frameworks API/dashboard ; D-10 rôle/TTL/invalidation/benchmark Redis et disponibilité image ; D-11 modèle/horizon/zones de prévision ; D-12 période de référence/seuil de variation ; D-13 format d'échange ; D-14 `trip_id`/déduplication ; D-15 auth/accès ; D-16 hors périmètre initial. Détails complets et conditions de résolution dans `docs/10-open-decisions-and-risks.md`.

## 6. Vérifications effectuées

- **Faits de données** : relecture des preuves JSON ; somme recalculée = 48 fichiers, 167 858 646 lignes, 2 773 818 293 octets compressés, 4 494 265 491 octets non compressés, 8 fichiers > 64 MiB ; cohérence des chiffres dans docs/README/specs.
- **Docker** : `docker images` et `docker image inspect` exécutés ; inspection de la configuration de `tp-hadoop:3.5.0` (entrypoint, `core-site.xml`, `hdfs-site.xml`, `mapred-site.xml`, `yarn-site.xml`, `hadoop version` = 3.5.0, présence du jar Streaming 3.5.0) ; constat d'absence d'image Redis.
- **Dépôt local** : état des fichiers et contenus de `data/raw/` et `data/reference/` inspectés ; aucun fichier brut versionné (`.gitignore`).
- **Validation technique des artefacts** : les 6 SVG se parsent en XML valide ; les 4 `candidate.json` Archify locaux restent du JSON valide (copies désormais versionnées dans `diagrams/sources/` lors de la passe de cohérence).
- **Recherches de cohérence** : recherche des occurrences résiduelles de « 3 mappers »/« performance_period_zone »/« D-02 ouvert » ; seules les mentions historiques de correction subsistent, jugées intentionnelles.
- **Registre** : contrôle des identifiants D-01 à D-16 (tous présents, aucun doublon).
- **Spec Kit** : version `1.1.0` confirmée localement (`.specify/init-options.json`, `.specify/integration.json`) ; aucun nouveau workflow lancé.

## 7. Éléments non vérifiés

- Aucun conteneur Docker de la stack projet n'a été démarré ; HDFS, YARN, Hadoop Streaming, MongoDB ne sont **pas vérifiés en exécution**.
- Aucune image Redis locale ; Redis non testé.
- Aucun profilage complet des 48 fichiers ; seul un sous-ensemble local est téléchargé.
- Aucun benchmark de format d'échange Parquet→Streaming.
- Aucun job Hadoop, aucune publication MongoDB, aucune API/dashboard, aucun modèle de prévision exécuté.
- Les commandes Spec Kit n'ont pas été relancées lors de cette passe ; le rapport `analysis.md` a été mis à jour manuellement, pas par une nouvelle exécution de `speckit.analyze`.
- Aucune revue visuelle perceptuelle des SVG n'a été demandée ; seuls XML valide et cohérence de libellés ont été vérifiés. Les SVG Archify ont été édités par remplacement de texte sans régénération Archify.
- Aucun commit ni push effectué par l'agent lors de cette revue (demande explicite). État ultérieur observé : les documents de cette revue ont été committés par le porteur dans `71912cf`, et `origin/main` pointait sur ce même commit lors de la passe de cohérence.

## 8. Recommandations avant le début de l'implémentation

1. **Tester réellement l'environnement Docker** : écrire le compose de développement (réseau, volumes, healthchecks), démarrer `tp-hadoop:3.5.0` et MongoDB, vérifier HDFS/YARN, la persistance au redémarrage et les ports ; consigner les sorties (D-04, V-13).
2. **Clarifier avec le professeur** la contrainte éventuelle sur les jobs/mappers/reducers et le barème avant de figer D-03 ; ne pas inventer de nombre.
3. **Exécuter le profilage complet** de la période candidate (D-01) : nulls, distributions, doublons, zones 264/265 ; figer D-05/D-06/D-14 sur données mesurées.
4. **Benchmarker la conversion Parquet → format d'échange** sur un échantillon (taille, temps, parsing, déterminisme) et trancher D-13.
5. **Confirmer la disponibilité de Redis** (image) et son intérêt réel (D-10) ; ne pas en faire un prérequis de la disponibilité de l'API. *Mise à jour ultérieure : Redis est devenu obligatoire pour la démonstration (exigence du professeur) ; cette recommandation est remplacée par la passe de cohérence du 2026-12-15.*
6. **Décider D-09 en connaissance de l'objectif d'apprentissage frontend** ; ne pas imposer un framework avant d'avoir validé les contrats API.
7. **Implémenter par incréments vérifiés** : Docker + ingestion/qualité/conversion sur échantillon, puis jobs Hadoop sur fixtures, MongoDB, API, prévision, dashboard ; chaque étape doit produire des preuves observées (commandes + sorties) et mettre à jour le registre et les ADR concernés.

## Conclusion

La documentation raconte désormais une **architecture cohérente** (Docker retenu, HDFS, conversion Parquet→échange, Hadoop MapReduce/Streaming sans nombre de mappers figé, MongoDB, Redis ciblé, API/dashboard ouvert) entre README, docs, ADR, specs, contrats, diagrammes et roadmap. *Le statut de Redis a ensuite été précisé par la passe de cohérence du 2026-12-15 : obligatoire en démonstration via Docker, non critique pour la disponibilité des données.* Elle ne prétend à aucun moment que l'architecture ou l'environnement a été validé par l'exécution : les points non vérifiés restent explicitement marqués et listés.
