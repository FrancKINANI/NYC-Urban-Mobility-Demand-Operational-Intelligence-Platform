# ADR-004 — Conception des traitements Hadoop MapReduce / Streaming

- **Status:** Proposed
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, job pilote WordCount Java ; révisé le 2026-12-25 : étude et PoC de lecture Parquet Mission 002 ; révisé le 2026-12-25 : architecture complète du pipeline Mission 003 ; révisé le 2026-12-25 : ingestion HDFS 2025 et WordCount Java T019a exécutés, Mission 004)
- **Décisions liées :** D-03 (architecture des jobs), D-07 (grain/médiane), D-13 (format d'échange)
- **Étude liée :** `docs/reviews/parquet-hadoop-ingestion-study.md` ; `docs/14-analytical-pipeline-architecture.md` ; preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt` ; code `poc/parquet-hadoop/`

## Contexte

Le projet doit produire des agrégats de demande observée, de performance des trajets et de flux origine-destination via Hadoop. La documentation initiale proposait « trois mappers et un reducer » comme architecture de fait. Cette formulation confondait responsabilités analytiques et objets d'exécution Hadoop et n'était pas justifiée par l'analyse des données.

De plus, les sources sont au format **Parquet** : Hadoop Streaming standard lit des lignes texte, pas des colonnes Parquet. Le traitement nécessite donc une étape de conversion explicite préalable.

Le barème exact du professeur n'est pas connu à ce jour ; aucune contrainte pédagogique ne doit être inventée.

Le porteur a acté le 2026-12-22 deux éléments : le périmètre de travail est **2025 uniquement** (D-01, 12 fichiers, 48 722 602 lignes, variante C) et un **job pilote WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) est prévu pour valider Java/YARN/HDFS. Ce job pilote est technique, non analytique, et distinct des agrégats Streaming ; **implémenté, compilé et exécuté avec succès sur YARN/HDFS le 2026-12-25 (Mission 004, T019a, `application_1798188482141_0008` `SUCCEEDED`, sortie conforme ; preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt` §7)**.

**Mise à jour Mission 003 (2026-12-25, aucune décision tranchée).** L'étude d'architecture complète `docs/14-analytical-pipeline-architecture.md` formalise les étapes A–F et recommande, sous réserve de validation humaine : préparation/qualité Python/PyArrow par lots séparée des jobs analytiques (`clean/` unique entrée de C) ; conservation de l'architecture candidate Job A Demande+Performance / Job B OD (ou composite à clés préfixées si contrainte) ; Option A Java MapReduce natif si Java est accepté, sinon Option B avec TSV après `clean/` ; aucun nombre de mappers/reducers figé avant mesures ; publication MongoDB validée/idempotente/versionnée et Redis non critique. Le présent ADR reste `Proposed`, D-03/D-13 restent ouvertes, aucune implémentation n'a été réalisée.

**Mise à jour Mission 002 (2026-12-25, aucune décision tranchée).** L'étude comparative et le PoC de lecture ont été réalisés : l'Option A (Java MapReduce natif `ParquetInputFormat`/`GroupReadSupport`, `parquet-hadoop 1.15.2`) a lu avec succès sur YARN/Hadoop 3.5.0 une fixture synthétique de 120 lignes et un échantillon réel limité de 100 000 lignes (NULL, timestamps micros et 400 000 doubles vérifiés bit à bit ; projection 11/20 colonnes = -9,4 % d'octets lus) ; l'Option B (conversion préalable) mesurée sur 100 000 lignes produit 6,03× (CSV), 6,10× (TSV) ou 23,31× (JSONL) le volume Parquet, avec round-trip exact sous conventions explicites. L'Option A est techniquement validée et recommandée si les traitements MapReduce passent en Java ; l'Option B reste nécessaire si Hadoop Streaming/Python est conservé (TSV recommandé parmi les formats mesurés). **D-03, D-13 et le présent ADR restent ouverts/`Proposed`** en attendant la validation humaine et la clarification de la contrainte pédagogique.

## Décision proposée

1. **Ne fixer aucun nombre de mappers, de reducers ou de jobs a priori.** La conception découle des transformations nécessaires, des clés de regroupement, des dépendances entre agrégations, de la cardinalité, du volume, des contraintes Hadoop/Docker et des exigences pédagogiques confirmées.
2. **Distinguer strictement** fonction logique de mapping, classe `Mapper`, tâche mapper, job MapReduce, fonction logique de réduction et tâche reducer (voir `docs/13-processing-and-parquet-analysis.md`).
3. **Convertir Parquet vers un format ligne par ligne si Hadoop Streaming est retenu** avant Hadoop Streaming (voir ADR-005 et `docs/13-processing-and-parquet-analysis.md`). Le format d'échange reste ouvert (D-13). L'InputFormat Java Parquet (Option A) est désormais **techniquement validé** par le PoC Mission 002 ; son adoption éventuelle à la place de la conversion dépend d'une validation humaine (D-03) et n'est pas actée ici.
4. **Prévoir un job pilote WordCount Java séparé** (validation Java/YARN/HDFS uniquement) : classe `org.nycmobility.WordCount`, jar `nyc-mobility-wordcount.jar`, entrée = corpus texte HDFS, soumission `hadoop jar nyc-mobility-wordcount.jar org.nycmobility.WordCount <input> <output>` ; aucune sortie publiée dans MongoDB, aucun rôle dans les KPI. Il ne compte pas dans le nombre de jobs analytiques et ne tranche pas D-03.
5. **Retenir comme architecture candidate, non définitive (agrégats analytiques via Hadoop Streaming) :**
   - **Hors Hadoop** : profilage, harmonisation, qualité/quarantaine, features, conversion Parquet→échange ;
   - **Job candidat A** : agrégats Demande + Performance sur la clé commune `(hour_start, pickup_location_id)`, opérations additives, combiner possible ; moyennes dérivées après réduction ; médiane exacte omise ou traitée séparément (D-07) ;
   - **Job candidat B** : flux OD sur la clé `(period_grain, period_start, origin_id, dest_id)` (grain journalier proposé, D-07) ;
   - **Variante composite** : un job unique à clés préfixées (`D|`, `P|`, `O|`) si une contrainte pédagogique l'exige, sans changer les contrats logiques.
6. **Évaluer avant de figer D-03** : jobs indépendants, jobs chaînés, sorties intermédiaires, clés préfixées, combiners, map-only, partitionnement et skew. Ne retenir aucune option uniquement parce qu'elle semble plus simple sur le papier.
7. **Ne pas imposer de nombre de tâches reducer** ; `mapreduce.job.reduces` est un paramètre d'exécution à choisir après mesure du volume et de la cardinalité.
8. **Médiane** : ne jamais publier une médiane approximative non déclarée ; l'omettre explicitement ou l'obtenir par une méthode exacte dédiée.
9. **Déterminisme numérique** : les sommes de flottants n'étant pas strictement associatives, documenter une tolérance de réconciliation ou une représentation déterministe avant de promettre un déterminisme à l'octet.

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
- L'Option A (InputFormat Parquet Java) a été validée techniquement par le PoC Mission 002 (`docs/reviews/parquet-hadoop-ingestion-study.md`) ; son adoption éventuelle nécessite une validation humaine et une révision/nouvelle ADR, car elle change la prémisse « conversion obligatoire » et sort du schéma Hadoop Streaming par stdin.
- Le job pilote WordCount Java est tracé séparément (exécution, sortie observée) et ne doit pas être présenté comme un traitement analytique ou comme la preuve que D-03 est tranchée.

## Alternatives

- **Trois jobs indépendants** : valide mais relit le flux trois fois ; à comparer par mesure.
- **Un seul mapper monolithique** : rejeté comme conception par défaut ; un mapper enveloppe reste une seule classe physique et doit être justifié par une contrainte réelle.
- **Traitement local pandas** : rejeté pour la démonstration Hadoop.
- **Lecture directe Parquet par le mapper Streaming** : rejetée (non conforme au contrat Streaming standard).
- **Option A — MapReduce Java natif Parquet** : validée par PoC sur Hadoop 3.5.0 (lecture directe, types exacts, projection, aucun échange texte) ; alternative crédible à la conversion si les jobs analytiques passent en Java.
- **Option B — conversion préalable CSV/JSONL/TSV** : mesurée sur 100 000 lignes ; obligatoire si Hadoop Streaming/Python est conservé ; TSV recommandé parmi les formats mesurés.
- **Option C — Spark/Hive/DuckDB** : non retenue ; Spark/Hive absents de l'image et non justifiés ; DuckDB reste un outil local de profilage.

## Questions ouvertes

D-03 (architecture finale après profilage/barème et clarification Streaming vs Java MapReduce ; recommandations RD-01 à RD-04 de `docs/14` §12 à valider), D-07 (grain OD/médiane), D-13 (format d'échange ; benchmark Mission 002 partiel réalisé, validation humaine requise), D-02/D-04 (ressources Docker/HDFS).
