# ADR-004 — Conception des traitements Hadoop MapReduce / Streaming

- **Status:** Proposed
- **Date:** 2026-12-15 (révisé le 2026-12-15)
- **Décisions liées :** D-03 (architecture des jobs), D-07 (grain/médiane), D-13 (format d'échange)

## Contexte

Le projet doit produire des agrégats de demande observée, de performance des trajets et de flux origine-destination via Hadoop. La documentation initiale proposait « trois mappers et un reducer » comme architecture de fait. Cette formulation confondait responsabilités analytiques et objets d'exécution Hadoop et n'était pas justifiée par l'analyse des données.

De plus, les sources sont au format **Parquet** : Hadoop Streaming standard lit des lignes texte, pas des colonnes Parquet. Le traitement nécessite donc une étape de conversion explicite préalable.

Le barème exact du professeur n'est pas connu à ce jour ; aucune contrainte pédagogique ne doit être inventée.

## Décision proposée

1. **Ne fixer aucun nombre de mappers, de reducers ou de jobs a priori.** La conception découle des transformations nécessaires, des clés de regroupement, des dépendances entre agrégations, de la cardinalité, du volume, des contraintes Hadoop/Docker et des exigences pédagogiques confirmées.
2. **Distinguer strictement** fonction logique de mapping, classe `Mapper`, tâche mapper, job MapReduce, fonction logique de réduction et tâche reducer (voir `docs/13-processing-and-parquet-analysis.md`).
3. **Convertir Parquet vers un format ligne par ligne** avant Hadoop Streaming (voir ADR-005 et `docs/13-processing-and-parquet-analysis.md`). Le format d'échange reste ouvert (D-13) ; un InputFormat Java Parquet n'est pas retenu sans besoin démontré.
4. **Retenir comme architecture candidate, non définitive :**
   - **Hors Hadoop** : profilage, harmonisation, qualité/quarantaine, features, conversion Parquet→échange ;
   - **Job candidat A** : agrégats Demande + Performance sur la clé commune `(hour_start, pickup_location_id)`, opérations additives, combiner possible ; moyennes dérivées après réduction ; médiane exacte omise ou traitée séparément (D-07) ;
   - **Job candidat B** : flux OD sur la clé `(period_grain, period_start, origin_id, dest_id)` (grain journalier proposé, D-07) ;
   - **Variante composite** : un job unique à clés préfixées (`D|`, `P|`, `O|`) si une contrainte pédagogique l'exige, sans changer les contrats logiques.
5. **Évaluer avant de figer D-03** : jobs indépendants, jobs chaînés, sorties intermédiaires, clés préfixées, combiners, map-only, partitionnement et skew. Ne retenir aucune option uniquement parce qu'elle semble plus simple sur le papier.
6. **Ne pas imposer de nombre de tâches reducer** ; `mapreduce.job.reduces` est un paramètre d'exécution à choisir après mesure du volume et de la cardinalité.
7. **Médiane** : ne jamais publier une médiane approximative non déclarée ; l'omettre explicitement ou l'obtenir par une méthode exacte dédiée.
8. **Déterminisme numérique** : les sommes de flottants n'étant pas strictement associatives, documenter une tolérance de réconciliation ou une représentation déterministe avant de promettre un déterminisme à l'octet.

## Justification

- Le nombre de jobs doit refléter les clés et dépendances : Demande et Performance partagent la même clé et des opérations additives ; OD a une clé beaucoup plus cardinale et différente.
- Les jobs chaînés ne se justifient que pour une dépendance réelle (médiane exacte par exemple) ; les chaîner artificiellement ajoute des I/O.
- Le format Parquet impose une conversion explicite sous peine de mapper Python inopérant sur des lignes JSON.
- Le maintien de D-03 ouvert permet d'intégrer une contrainte du professeur ou une contrainte de volume sans réécrire la logique métier.

## Conséquences

- Les contrats de transformation logique (Demand, Performance, OD) sont documentés et testables indépendamment du nombre de jobs (voir `specs/001-core-analytics/contracts/mapper-reducer-contracts.md`).
- Le mode d'orchestration réellement exécuté devra être décrit sans ambiguïté dans le rapport final.
- La conversion Parquet→échange doit produire des comptages vérifiables et respecter la quarantaine.
- La réconciliation doit distinguer les agrégats dont la portée diffère (ex. OD excluant certaines lignes valides).
- Un éventuel InputFormat Parquet Java ou un autre moteur nécessite une nouvelle ADR.

## Alternatives

- **Trois jobs indépendants** : valide mais relit le flux trois fois ; à comparer par mesure.
- **Un seul mapper monolithique** : rejeté comme conception par défaut ; un mapper enveloppe reste une seule classe physique et doit être justifié par une contrainte réelle.
- **Traitement local pandas** : rejeté pour la démonstration Hadoop.
- **Lecture directe Parquet par le mapper** : rejetée (non conforme au contrat Streaming standard).

## Questions ouvertes

D-03 (architecture finale après profilage/barème), D-07 (grain OD/médiane), D-13 (format d'échange), D-02/D-04 (ressources Docker/HDFS).
