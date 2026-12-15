# Décisions ouvertes, risques et journal des vérifications

## 1. Décisions ouvertes

Aucune décision listée ici n'est acquise. Les propositions sont indicatives et doivent être validées avant les phases concernées.

| ID | Question | Options / proposition actuelle | Impact | À trancher avant | Statut |
|---|---|---|---|---|---|
| **D-01** | Période finale retenue | 2022–2025 complet (48 fichiers, 167,86 M lignes) ou sous-période (ex. 2024–2025) selon temps/cluster/barème | Volume, durée des jobs, MongoDB, prévision | Phase 1 | Ouvert |
| **D-02** | Environnement d'exécution Hadoop | Cluster école vs Docker pseudo-distribué vs local. Hadoop/HDFS absents du PATH de la machine inspectée ; Docker présent | Déploiement, tests, captures | Phase 1 | Ouvert |
| **D-03** | Exigence exacte « 3 mappers + 1 reducer » | 3 jobs chaînés (3 mappers, 3 invocations reducer) vs job composite avec dispatcher (3 modules logiques, 1 reducer) | Conception Hadoop, barème | Phase 2 | Ouvert — à valider avec le professeur |
| **D-04** | Block size, replication factor, nombre de nœuds | 64/128/256 MiB, RF 2/3, selon cluster | Stockage HDFS, tolérance aux pannes | Phase 1 (après inventaire) | Ouvert |
| **D-05** | Seuils qualité et traitement des cas limites | Flags/quarantaine ; seuils durée/vitesse/distance ; politique 264/265 ; timestamps hors période | Comptages, KPI, quarantaine | Avant Phase 2 | Ouvert |
| **D-06** | Fuseau horaire et DST | Interpréter les timestamps comme heure locale NYC ; conserver l'heure locale pour l'analyse horaire et éventuellement une colonne UTC ; politique DST à documenter | Agrégats horaires, prévision, dashboards | Avant Phase 2 features | Ouvert |
| **D-07** | Grain performance / médiane / OD | Performance horaire par zone avec sommes/counts ; médiane exacte optionnelle ou différée ; OD journalier proposé | Taille MongoDB, complexité reducer, exactitude | Avant Phase 2–3 | Ouvert |
| **D-08** | Schémas et index MongoDB | Collections proposées dans `06` ; index à valider avec `explain` et requêtes réelles | Performance API, stockage | Phase 3 | Ouvert |
| **D-09** | Framework API et dashboard | Candidats FastAPI/Flask, React/Streamlit/etc. ; aucun choix arrêté | Développement, démo | Phase 4 | Ouvert |
| **D-10** | TTL Redis, invalidation, workload de benchmark | Clés versionnées, TTL configurable (valeur de départ à définir), suppression/expiration à la publication | Latence, fraîcheur, coût | Phase 4 | Ouvert |
| **D-11** | Modèle de prévision, horizon, couverture des zones | Baseline naïve d'abord ; modèle candidat après analyse ; horizon ex. 24 h/168 h à décider ; zones à faible volume | Complexité, qualité des prévisions | Phase 5 | Ouvert |
| **D-12** | Période de référence du Period-over-Period et seuil minimal de volume | Comparer période précédente / même période année précédente ; seuil minimal à définir | Interprétation des variations | Phase 4/6 | Ouvert |
| **D-13** | Format d'échange Hadoop Streaming | JSON Lines (schéma extensible) vs TSV (volume moindre) ; clé/valeur séparées par tabulation | Performance, lisibilité, tests | Phase 2 | Ouvert |
| **D-14** | `trip_id` et déduplication | Hash déterministe des champs ou `source_file + source_row_number` ; politique doublons | Traçabilité, idempotence | Phase 1 | Ouvert |
| **D-15** | Authentification / accès API et dashboard | Projet local pédagogique sans auth vs auth simple ; ports non exposés | Sécurité, temps de développement | Phase 4 | Ouvert |
| **D-16** | Extension 2026 ou autres taxis | Hors périmètre initial ; 2026 disponible sur la page TLC ; Green/FHV hors scope | Volume, périmètre | Après MVP | Explicitement hors scope |

## 2. Risques

| Risque | Probabilité | Impact | Mitigation |
|---|---|---|---|
| Changements de schéma TLC | Élevée (déjà observé : 3 variantes) | Élevé | Schéma canonique + tests de schéma + manifest de version |
| Anomalies de qualité (dates hors période, durées nulles, vitesses extrêmes) | Élevée (observé sur 3 échantillons) | Moyen/Élevé | Règles explicites, flags, quarantaine, profilage complet |
| Confusion demande observée / demande non satisfaite | Moyenne | Élevé (interprétation) | Nommage KPI, avertissements API/dashboard, charter/ADR-002 |
| Environnement Hadoop indisponible ou cluster trop petit | Moyenne | Élevé | Décider D-02 tôt, tester un échantillon, prévoir Docker/local avec limites documentées |
| Barème mapper/reducer ambigu | Moyenne | Moyen | Clarifier D-03 avant Phase 2 |
| Taille MongoDB / lenteur des requêtes | Moyenne | Moyen | Grain agrégé, index, sous-période si nécessaire, cache Redis mesuré |
| Médiane exacte coûteuse en MapReduce | Moyenne | Moyen | Optionnelle/différée (D-07), ne pas approximer silencieusement |
| Fuite de données futures dans la prévision | Moyenne | Élevé | Split chronologique, tests anti-leakage, revue des features |
| Absence de bénéfice Redis | Faible/Moyenne | Faible/Moyen | Mesurer honnêtement, documenter le résultat, ne pas sur-vendre |
| Dérive documentation / implémentation | Moyenne | Moyen | Docs comme source de vérité, mise à jour dans le même changement |
| Secrets ou ports exposés | Faible | Élevé | `.env` ignoré, secrets hors Git, pas d'exposition publique |

## 3. Journal des vérifications effectuées

| Date | Vérification | Résultat observé |
|---|---|---|
| 2026-12-15 | Disponibilité 48 fichiers Yellow Taxi 2022–2025 (HTTP HEAD) | 48/48 HTTP 200 |
| 2026-12-15 | Métadonnées Parquet (lecture Range des footers) | 167 858 646 lignes ; 2 773 818 293 octets compressés ; 4 494 265 491 octets non compressés ; 3 variantes de schéma |
| 2026-12-15 | Taxi Zone Lookup CSV | 265 lignes, IDs 1..265 contigus, 4 colonnes ; cas 1/264/265 identifiés |
| 2026-12-15 | Qualité sur 3 fichiers complets (2022-01, 2024-01, 2025-01) | Anomalies mesurées (durées nulles/négatives, timestamps hors mois, distances nulles, vitesses > 100 mph, nulls passenger_count) |
| 2026-12-15 | Environnement hôte | Python 3.14.10 ; Hadoop/HDFS/Java/mongosh/redis-cli absents du PATH ; Docker CLI/daemon répond ; 130 GB libres |
| 2026-12-15 | Spec Kit | CLI 1.1.0 ; `specify init --here --non-interactive --integration opencode` exécuté ; scripts `create-new-feature.sh`, `setup-plan.sh`, `setup-tasks.sh`, `check-prerequisites.sh` exécutés sur `001-core-analytics` ; analyse `speckit.analyze` consignée dans `specs/001-core-analytics/analysis.md` |
| 2026-12-15 | Archify | Archify 3.3.5 ; 4 diagrammes finalisés (`finalize`, portes `validate`/`deliver`/`check`/`browser-check` pass) : architecture, dataflow, ERD MongoDB, séquence cache-aside ; exports SVG dans `diagrams/` |
| 2026-12-15 | Dépôt distant | Dépôt GitHub initialisé, commit initial poussé sur `origin/main` ; visibilité des ADR vérifiée via API GitHub puis complétée par des liens directs dans le README |

## 4. Ce qui n'a pas été fait

- Aucun code de pipeline (ingestion, qualité, mappers, reducers, API, dashboard, modèle) n'a été écrit ou exécuté.
- Aucun job Hadoop, HDFS, MongoDB ou Redis n'a été lancé ou vérifié en exécution.
- Aucun profilage complet des 48 fichiers n'a été réalisé (seulement métadonnées + 3 fichiers complets).
- Le workflow Spec Kit autonome complet (`specify workflow run speckit`) n'a pas été lancé (son étape `implement` écrirait du code pipeline hors périmètre).
- Aucune revue visuelle perceptuelle des diagrammes Archify n'a été demandée (`visualReview: "not-requested"`).

## 5. Prochaines actions de décision

1. Valider D-01, D-02, D-03 avec l'enseignant et l'environnement disponible.
2. Lancer le profilage complet sur la période retenue et figer D-05/D-06.
3. Confirmer les choix de schéma/index MongoDB et le format d'échange Streaming avant d'implémenter.
