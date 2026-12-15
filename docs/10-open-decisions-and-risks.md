# Registre des décisions, risques et journal des vérifications

**Dernière mise à jour :** 2026-12-15

Ce document est le **registre central des décisions** du projet. Chaque décision porte un identifiant unique, son contexte, les options, son impact, ses dépendances, son statut, le responsable de validation et la condition permettant de la trancher. Aucun identifiant n'est dupliqué.

Règles :
- Une décision `Ouvert` n'est pas acquise et ne doit pas être présentée comme tranchée dans le code ou la documentation.
- Une décision `Décidé` a été explicitement retenue par le porteur du projet ; les détails non vérifiés restent listés.
- Une décision `Proposed` dans une ADR n'est `Accepted` qu'après validation explicite.
- **D-02 est tranchée (Docker) ; D-10 est tranchée pour le rôle et le déploiement de Redis (obligatoire en démonstration, via Docker), ses paramètres opérationnels restant ouverts.**

## 1. Décisions de cadrage et périmètre

| ID | Sujet | Contexte | Options | Impact | Dépendances | Statut | Responsable de validation | Condition pour trancher |
|---|---|---|---|---|---|---|---|---|
| **D-01** | Période finale retenue | 2022–2025 (48 fichiers) vérifiée disponible mais volume/temps à évaluer | 2022–2025 complet ; sous-période (ex. 2024–2025) ; autre | Volume HDFS, durée des jobs, taille MongoDB, historique prévision | Profilage complet ; barème ; ressources Docker | Ouvert | Étudiant + professeur | Décision après profilage et estimation du temps d'exécution sur l'environnement retenu |
| **D-02** | Environnement d'exécution | Docker CLI/daemon présents ; images Hadoop et MongoDB inspectées ; aucune installation native Hadoop | Docker (retenu) ; autres options écartées | Déploiement, tests, captures, dimensionnement | Inventaire images (fait) ; ressources machine | **Décidé : Docker** — configuration de déploiement, dimensionnement et validation d'exécution restent en attente | Étudiant (validé pour le choix Docker) | Choix Docker tranché ; le compose, les volumes, healthchecks, ports et le démarrage réel restent à mettre en œuvre et vérifier (`12-docker-environment.md`) |
| **D-03** | Architecture MapReduce (jobs, mappers, reducers) | Trois familles d'agrégats (demande, performance, OD) partagent des entrées mais ont des clés différentes ; aucune exigence pédagogique chiffrée confirmée | Jobs indépendants ; jobs chaînés ; job composite à clés préfixées ; map-only pour transformations | Nombre de jobs, scripts mapper, tâches reducer, complexité, performance | Profilage (volumes/cardinalité) ; benchmark format (D-13) ; contrainte professeur ; ressources Docker | Ouvert (analyse dans `13-processing-and-parquet-analysis.md`, ADR-004) | Étudiant + professeur | Analyse des données et des dépendances réalisée ; trancher après clarification du professeur et profilage, sans nombre présupposé |
| **D-04** | Dimensionnement HDFS (block size, réplication, nœuds) | Image `tp-hadoop:3.5.0` configurée en RF=1, block 128 MiB, mono-nœud ; volume brut mesuré 2,77 GB compressés | Conserver la config image en dev ; ajuster block/réplication ; cluster multi-nœuds si disponible | Stockage, tolérance aux pannes, nombre de blocs | Inventaire ressources ; volume couches dérivées ; D-01 ; D-02 | Ouvert | Étudiant | Après démarrage Docker, inventaire CPU/RAM/disque et mesure des couches dérivées ; ne pas figer avant |
| **D-05** | Règles et seuils de qualité | Anomalies mesurées sur 3 fichiers : durées nulles/négatives, distances nulles, vitesses extrêmes, dates hors mois, `passenger_count` null ; zones 264/265 non quantifiées | Seuils de rejet/flag ; politique 264/265 ; timestamps hors période ; doublons | `valid_rows`/`rejected_rows`, quarantaine, KPI | Profilage complet des 48 fichiers | Ouvert | Étudiant (validation professeur si barème) | Après profilage complet et analyse des distributions ; les seuils doivent être mesurés/justifiés, pas inventés |
| **D-06** | Fuseau horaire et DST | Timestamps TLC `timestamp[us]` sans fuseau explicite ; hypothèse heure locale NYC à confirmer | Heure locale NYC conservée ; conversion UTC + dérivation locale | Buckets horaires, agrégats, prévision, affichage | Documentation TLC/user guide ; profilage des heures ambiguës | Ouvert | Étudiant | Confirmer dans le guide TLC et documenter la politique DST avant les features Phase 1 |

## 2. Décisions de conception des traitements et données

| ID | Sujet | Contexte | Options | Impact | Dépendances | Statut | Responsable de validation | Condition pour trancher |
|---|---|---|---|---|---|---|---|---|
| **D-07** | Grain analytique, médiane et OD | Demande/performance horaire par zone ; médiane non additive ; grain OD proposé journalier | Performance horaire avec sommes/counts ; médiane exacte en job séparé ou omise ; OD jour ou heure | Taille MongoDB, complexité reducer, exactitude | D-03 ; profilage ; besoins dashboard | Ouvert | Étudiant | Après analyse des séries/volumes et décision D-03 ; toute médiane publiée doit être exacte ou explicitement nulle |
| **D-08** | Schémas, clés et index MongoDB | Collections proposées (`pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone`) ; index candidats listés | Index candidats ; ajustements après requêtes réelles | Performance API, stockage, idempotence | D-07 ; contrats API ; implémentation Phase 3 | Ouvert | Étudiant | Validation par `explain` sur les requêtes réelles du dashboard |
| **D-09** | Framework API et dashboard | Contrats API définis mais aucun framework choisi ; l'utilisateur souhaite apprendre le développement frontend | FastAPI/Flask/etc. ; React/Vue/Svelte/Streamlit/etc. ; autre | Développement, démo, apprentissage | Contrats API validés ; besoins UI | Ouvert | Étudiant | Choix après validation des contrats et du besoin d'apprentissage ; ne pas verrouiller un framework de dashboard prématurément |
| **D-10** | Politique Redis (rôle, TTL, invalidation, benchmark, image) | **Exigence du professeur : Redis obligatoire pour la démonstration** ; aucune image Redis locale trouvée ; Redis n'est pas requis pour la disponibilité des données | Redis cache-aside via Docker (retenu) ; omission non autorisée | Latence, fraîcheur, infrastructure, démo | Docker (D-02) ; benchmark workload | **Décidé (partiel) : Redis obligatoire en démonstration, déployé via Docker ; TTL, invalidation, benchmark et tag d'image à définir** | Étudiant | Tirer l'image officielle Redis dans le compose, exécuter les tests et le benchmark, puis figer TTL/invalidation ; rapporter honnêtement le bénéfice mesuré même s'il est faible |
| **D-11** | Modèle et horizon de prévision | Baseline naïve obligatoire ; séries horaires par zone à examiner | Baseline (t-24h / moyenne zone×heure×jour) puis modèle candidat ; horizon 24 h/168 h/etc. ; couverture zones | Qualité des prévisions, complexité | Agrégats de demande validés ; D-06 | Ouvert | Étudiant | Après examen des séries et évaluation de la baseline ; ne choisir aucun modèle avant |
| **D-12** | Période de référence et seuil minimal de variation | Period-over-Period indéfini si référence nulle/très faible | Comparaison période précédente ou même période année précédente ; seuil minimal | Interprétation dashboard | D-01 ; données | Ouvert | Étudiant | Après profilage et choix des vues ; afficher le volume absolu en complément |
| **D-13** | Format d'échange Parquet → Hadoop Streaming | Parquet non lisible ligne par ligne par Streaming ; conversion préalable analysée | JSON Lines ; TSV ; hybride `clé\tvaleur_json` ; InputFormat Java rejeté sauf besoin | Performance, volume, lisibilité, tests | Benchmark échantillon ; D-03 ; conversion Phase 1 | Ouvert | Étudiant | Benchmark sur échantillon (taille, temps, parsing) après profilage ; aucun format imposé avant analyse |
| **D-14** | Identification et déduplication | TLC n'expose pas de clé unique garantie ; doublons non mesurés | `source_file + source_row_number` ; hash déterministe des champs ; autre | Traçabilité, idempotence, quarantaine | Profilage des doublons | Ouvert | Étudiant | Après mesure des doublons ; méthode documentée et testée |
| **D-15** | Authentification / accès API et dashboard | Projet pédagogique local | Sans auth avec ports loopback ; auth simple ; autre | Sécurité, temps de développement | D-02 Docker ; D-09 | Ouvert | Étudiant | Décider au moment de l'API (Phase 4) selon exposition réelle |
| **D-16** | Extension 2026 ou autres types de taxi | 2026 listé par TLC ; Green/FHV/HVFHV hors périmètre | Inclure 2026/autres ; rester sur 2022–2025 Yellow | Volume, périmètre | MVP Demand-Performance terminé | **Hors périmètre initial** (explicitement) | Étudiant + professeur | Réévaluer uniquement après MVP validé |

**Contrôle des identifiants :** D-01 à D-16 sont uniques ; aucun doublon. Les anciennes formulations « 3 mappers + 1 reducer » ne sont plus une décision mais une contrainte éventuelle de barème à clarifier dans D-03.

## 3. Risques

| Risque | Probabilité | Impact | Mitigation |
|---|---|---|---|
| Changements de schéma TLC | Élevée (déjà observé : 3 variantes) | Élevé | Schéma canonique versionné + tests de schéma + manifest de version |
| Anomalies de qualité (dates hors période, durées nulles, vitesses extrêmes) | Élevée (observé sur 3 échantillons) | Moyen/Élevé | Règles explicites, flags, quarantaine, profilage complet |
| Confusion demande observée / demande non satisfaite | Moyenne | Élevé (interprétation) | Nommage KPI, avertissements API/dashboard, charter/ADR-002 |
| Environnement Docker non testé ou ressources insuffisantes | Moyenne/Élevée | Élevé | Démarrer et tester la stack tôt ; volumes persistants ; documenter limites mono-nœud |
| Parquet mal pris en charge ou conversion coûteuse | Moyenne | Élevé | Conversion explicite, benchmark, format d'échange borné par D-13 |
| Barème mapper/reducer ambigu | Moyenne | Moyen | Clarifier D-03 avant Phase 2 ; architecture candidate documentée |
| Taille MongoDB / lenteur des requêtes | Moyenne | Moyen | Grain agrégé, index, sous-période si nécessaire, cache Redis mesuré |
| Médiane exacte coûteuse en MapReduce | Moyenne | Moyen | Optionnelle/différée (D-07), ne pas approximer silencieusement |
| Flottants non associatifs → écarts de réconciliation | Faible/Moyenne | Moyen | Tolérance de réconciliation ou représentation déterministe documentée |
| Fuite de données futures dans la prévision | Moyenne | Élevé | Split chronologique, tests anti-leakage, revue des features |
| Bénéfice Redis limité ou image à tirer indisponible | Moyenne | Moyen (exigence de démo) | Tirer l'image officielle dans Docker tôt, mesurer et documenter honnêtement ; ne pas simuler de gain ; Redis non critique pour la disponibilité des données |
| Dérive documentation / implémentation | Moyenne | Moyen | Docs comme source de vérité, mise à jour dans le même changement |
| Secrets ou ports exposés | Faible | Élevé | `.env` ignoré, secrets hors Git, ports liés à loopback, pas d'exposition publique |

## 4. Journal des vérifications effectuées

| Date | Vérification | Résultat observé |
|---|---|---|
| 2026-12-15 | Disponibilité 48 fichiers Yellow Taxi 2022–2025 (HTTP HEAD) | 48/48 HTTP 200 |
| 2026-12-15 | Métadonnées Parquet (lecture Range des footers) | 167 858 646 lignes ; 2 773 818 293 octets compressés ; 4 494 265 491 octets non compressés ; 3 variantes de schéma |
| 2026-12-15 | Taxi Zone Lookup CSV | 265 lignes, IDs 1..265 contigus, 4 colonnes ; cas 1/264/265 identifiés |
| 2026-12-15 | Qualité sur 3 fichiers complets (2022-01, 2024-01, 2025-01) | Anomalies mesurées (durées nulles/négatives, timestamps hors mois, distances nulles, vitesses > 100 mph, nulls `passenger_count`) |
| 2026-12-15 | Environnement hôte | Python 3.14.10 ; Hadoop/HDFS/Java/mongosh/redis-cli absents du PATH ; Docker CLI/daemon 29.10.1 répond ; 130 GB libres |
| 2026-12-15 | Images Docker locales | `tp-hadoop:3.5.0` (Hadoop 3.5.0, JDK 17, pseudo-distribué : HDFS localhost:9000, RF=1, block 128 MiB, YARN local, streaming jar présent), `apache/hadoop:3.5.0`, `mongo:8.0` et `tp04-mongodb:8.0` (MongoDB 8.0.38), `python:3.14-slim`, `ubuntu:24.04` ; **aucune image Redis** ; aucun conteneur projet démarré |
| 2026-12-15 | Spec Kit | CLI 1.1.0 ; `specify init --here --non-interactive --integration opencode` exécuté ; scripts `create-new-feature.sh`, `setup-plan.sh`, `setup-tasks.sh`, `check-prerequisites.sh` exécutés sur `001-core-analytics` ; analyse `speckit.analyze` consignée dans `specs/001-core-analytics/analysis.md` |
| 2026-12-15 | Archify | Archify 3.3.5 ; 4 diagrammes initialement finalisés (`finalize`, portes `validate`/`deliver`/`check`/`browser-check`) ; exports SVG dans `diagrams/` ; deux diagrammes supplémentaires (Hadoop, Docker) ajoutés en SVG éditable direct lors de la finalisation documentaire |
| 2026-12-15 | Dépôt distant | Dépôt GitHub initialisé, commit initial poussé sur `origin/main` ; visibilité des ADR vérifiée via API GitHub puis complétée par des liens directs dans le README |
| 2026-12-15 | Finalisation documentaire | Revue complète du dépôt ; incohérences corrigées et rapport dans `docs/reviews/documentation-finalization-2026-12-15.md` ; aucun commit/push effectué lors de cette revue (des commits ultérieurs existent, voir le rapport) |
| 2026-12-15 | Passe de cohérence documentaire | Redis requalifié en composant obligatoire de démonstration déployé via Docker ; sources Archify versionnées dans `diagrams/sources/` ; T019 restaurée ; rapport `docs/reviews/documentation-consistency-pass-2026-12-15.md` |

## 5. Ce qui n'a pas été fait

- Aucun code de pipeline (ingestion, qualité, mappers, reducers, API, dashboard, modèle) n'a été écrit ou exécuté.
- Aucun job Hadoop, HDFS, MongoDB ou Redis n'a été lancé ou vérifié en exécution. Aucune image Redis n'a été tirée ni testée.
- Aucun conteneur Docker de la stack projet n'a été démarré ; l'environnement Docker est documenté mais **non opérationnel vérifié**.
- Aucun profilage complet des 48 fichiers n'a été réalisé (seulement métadonnées + 3 fichiers complets).
- Aucun benchmark de format d'échange Parquet→Streaming n'a été exécuté.
- Le workflow Spec Kit autonome complet (`specify workflow run speckit`) n'a pas été lancé.
- Aucune revue visuelle perceptuelle des diagrammes Archify n'a été demandée (`visualReview: "not-requested"`).

## 6. Prochaines actions de décision

1. Démarrer et vérifier la stack Docker (Hadoop/HDFS/YARN, MongoDB et Redis, ce dernier étant obligatoire en démonstration) avec preuves réelles ; compléter D-04.
2. Clarifier auprès du professeur la contrainte exacte sur les jobs/mappers/reducers (D-03) sans en inventer.
3. Profiler complètement la période candidate et figer D-05/D-06/D-14 ; benchmarker le format d'échange (D-13).
4. Trancher ensuite D-01 (période), D-07 (grain/médiane), D-08 (index), puis D-09 avant API/cache et D-10 (TTL/invalidation/benchmark) avant la Phase 4.
