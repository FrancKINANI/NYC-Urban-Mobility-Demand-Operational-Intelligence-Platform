# ADR-004 — Conception des traitements Hadoop MapReduce Java natif Parquet

- **Status:** Accepted (2026-12-29, Mission 008-A — D-03 Option A Java MapReduce natif Parquet, Job A Demande+Performance et Job B OD, nombre de mappers/reducers non figé ; D-07 grains et `median_duration_min=null` ; D-13 lecture directe Parquet) — **condition académique résiduelle D-03 : vérifier les exigences effectives du professeur, ne jamais inventer de validation, escalader si contrainte incompatible**
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, job pilote WordCount Java ; révisé le 2026-12-25 : étude et PoC de lecture Parquet Mission 002 ; révisé le 2026-12-25 : architecture complète du pipeline Mission 003 ; révisé le 2026-12-25 : ingestion HDFS 2025 et WordCount Java T019a exécutés, Mission 004 ; révisé le 2026-12-29 : décisions D-03/D-07/D-13 retenues, Mission 008-A)
- **Décisions liées :** D-03 (architecture des jobs), D-07 (grain/médiane), D-13 (format d'échange)
- **Étude liée :** `docs/reviews/parquet-hadoop-ingestion-study.md` ; `docs/14-analytical-pipeline-architecture.md` ; preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt` ; code `poc/parquet-hadoop/`

## Contexte

Le projet doit produire des agrégats de demande observée, de performance des trajets et de flux origine-destination via Hadoop. La documentation initiale proposait « trois mappers et un reducer » comme architecture de fait. Cette formulation confondait responsabilités analytiques et objets d'exécution Hadoop et n'était pas justifiée par l'analyse des données.

Les sources sont au format **Parquet** : Hadoop Streaming standard lit des lignes texte, pas des colonnes Parquet. L'Option A Java MapReduce natif (`ParquetInputFormat`) lit directement Parquet sans conversion ; l'Option B imposerait une étape de conversion explicite préalable.

Le barème exact du professeur n'est pas connu à ce jour ; aucune contrainte pédagogique ne doit être inventée. **Condition académique résiduelle D-03 (2026-12-29)** : vérifier les exigences effectives du professeur avant/avec l'implémentation ; escalader et rouvrir D-03/D-13 par une décision documentée si une contrainte incompatible (Hadoop Streaming imposé) est confirmée.

Le porteur a acté le 2026-12-22 deux éléments : le périmètre de travail est **2025 uniquement** (D-01, 12 fichiers, 48 722 602 lignes, variante C) et un **job pilote WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) est prévu pour valider Java/YARN/HDFS. Ce job pilote est technique, non analytique, et distinct des agrégats Streaming ; **implémenté, compilé et exécuté avec succès sur YARN/HDFS le 2026-12-25 (Mission 004, T019a, `application_1798188482141_0008` `SUCCEEDED`, sortie conforme ; preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt` §7)**.

**Mise à jour Mission 003 (2026-12-25, aucune décision tranchée).** L'étude d'architecture complète `docs/14-analytical-pipeline-architecture.md` formalise les étapes A–F et recommande, sous réserve de validation humaine : préparation/qualité Python/PyArrow par lots séparée des jobs analytiques (`clean/` unique entrée de C) ; conservation de l'architecture candidate Job A Demande+Performance / Job B OD (ou composite à clés préfixées si contrainte) ; Option A Java MapReduce natif si Java est accepté, sinon Option B avec TSV après `clean/` ; aucun nombre de mappers/reducers figé avant mesures ; publication MongoDB validée/idempotente/versionnée et Redis non critique. Le présent ADR reste `Proposed`, D-03/D-13 restent ouvertes, aucune implémentation n'a été réalisée.

**Mise à jour Mission 002 (2026-12-25, aucune décision tranchée).** L'étude comparative et le PoC de lecture ont été réalisés : l'Option A (Java MapReduce natif `ParquetInputFormat`/`GroupReadSupport`, `parquet-hadoop 1.15.2`) a lu avec succès sur YARN/Hadoop 3.5.0 une fixture synthétique de 120 lignes et un échantillon réel limité de 100 000 lignes (NULL, timestamps micros et 400 000 doubles vérifiés bit à bit ; projection 11/20 colonnes = -9,4 % d'octets lus) ; l'Option B (conversion préalable) mesurée sur 100 000 lignes produit 6,03× (CSV), 6,10× (TSV) ou 23,31× (JSONL) le volume Parquet, avec round-trip exact sous conventions explicites. L'Option A est techniquement validée et recommandée si les traitements MapReduce passent en Java ; l'Option B reste nécessaire si Hadoop Streaming/Python est conservé (TSV recommandé parmi les formats mesurés). **D-03, D-13 et le présent ADR restent ouverts/`Proposed`** en attendant la validation humaine et la clarification de la contrainte pédagogique.

## Décision

**D-03, D-07 et D-13 retenues le 2026-12-29 (Mission 008-A).**

1. **Ne fixer aucun nombre de mappers, de reducers ou de jobs a priori.** La conception découle des transformations nécessaires, des clés de regroupement, des dépendances entre agrégations, de la cardinalité, du volume, des contraintes Hadoop/Docker et des exigences pédagogiques à vérifier (condition académique D-03).
2. **Distinguer strictement** fonction logique de mapping, classe `Mapper`, tâche mapper, job MapReduce, fonction logique de réduction et tâche reducer (voir `docs/13-processing-and-parquet-analysis.md`).
3. **D-13 : lecture directe des Parquet par Java MapReduce** via `ParquetInputFormat`/`parquet-hadoop` (Option A) ; **aucune conversion systématique des 48,7 M de lignes** en TSV/CSV/JSONL. Les sorties analytiques sont structurées et documentées, compatibles avec la validation/publication Python ; JSONL possible pour les agrégats intermédiaires si les contrats existants le prévoient. La conversion `features/exchange/` (Option B, TSV) reste une étude historique de repli.
4. **Prévoir un job pilote WordCount Java séparé** (validation Java/YARN/HDFS uniquement) : classe `org.nycmobility.WordCount`, jar `nyc-mobility-wordcount.jar`, entrée = corpus texte HDFS, soumission `hadoop jar nyc-mobility-wordcount.jar org.nycmobility.WordCount <input> <output>` ; aucune sortie publiée dans MongoDB, aucun rôle dans les KPI. Il ne compte pas dans le nombre de jobs analytiques.
5. **Retenir l'architecture suivante :**
   - **Hors Hadoop (Python/PyArrow par lots)** : profilage, harmonisation, qualité/quarantaine, features, provenance ; `clean/` Parquet est l'unique entrée de C ; aucune conversion texte de production ;
   - **Job A — Demande + Performance** : clé `(hour_start, pickup_location_id)`, opérations additives, combiner possible à tester ; moyennes = sommes/comptages ; `median_duration_min = null` dans le MVP (D-07) ;
   - **Job B — Flux OD** : clé `(period_grain, period_start, origin, destination)`, `period_grain=day` (D-07) ;
   - **Variante composite** : **non retenue** ; elle ne serait envisagée que si une contrainte académique confirmée l'imposait, via une nouvelle décision documentée.
6. **Dimensionnement par mesure** : jobs indépendants, combiners, partitionnement et skew à évaluer sur fixtures, 100k, 1 fichier puis 12 fichiers (protocole `docs/14` §4.C.4 et §10.3). Ne retenir aucune option uniquement parce qu'elle semble plus simple sur le papier.
7. **Ne pas imposer de nombre de tâches reducer** ; `mapreduce.job.reduces` est un paramètre d'exécution à choisir après mesure du volume et de la cardinalité ; block size ≠ input splits ≠ nombre de reducers.
8. **Médiane** : `median_duration_min = null` dans le MVP (D-07) ; ne jamais publier de médiane approximative non déclarée.
9. **Déterminisme numérique** : les sommes de flottants n'étant pas strictement associatives, documenter une tolérance de réconciliation ou une représentation déterministe avant de promettre un déterminisme à l'octet.
10. **Condition académique D-03** : vérifier les exigences effectives du professeur ; ne jamais inventer de validation ; escalader si une contrainte incompatible est confirmée (nouvelle décision sur D-03/D-13).

## Justification

- Le nombre de jobs doit refléter les clés et dépendances : Demande et Performance partagent la même clé et des opérations additives ; OD a une clé beaucoup plus cardinale et différente.
- Les jobs chaînés ne se justifient que pour une dépendance réelle (médiane exacte par exemple) ; les chaîner artificiellement ajoute des I/O.
- Le format Parquet impose soit une conversion explicite (Option B, Streaming), soit une lecture native Java (Option A, retenue) ; un mapper Streaming Python est inopérant sur les lignes Parquet.
- Le découpage en jobs reflète les clés ; une contrainte du professeur confirmée pourrait imposer un repli documenté (Option B ou job composite) sans réécrire la logique métier.
- La condition académique D-03 reste visible pour éviter toute validation inventée.

## Conséquences

- Les contrats de transformation logique (Demand, Performance, OD) sont documentés et testables indépendamment du nombre de jobs (voir `specs/001-core-analytics/contracts/mapper-reducer-contracts.md`).
- Le mode d'orchestration réellement exécuté devra être décrit sans ambiguïté dans le rapport final.
- **Aucune conversion de production** : les jobs Java lisent directement `clean/` Parquet ; la conversion `exchange/` n'est pas produite dans le MVP (D-13).
- La réconciliation doit distinguer les agrégats dont la portée diffère (ex. OD excluant certaines lignes valides).
- L'Option A (InputFormat Parquet Java) a été validée techniquement par le PoC Mission 002 (`docs/reviews/parquet-hadoop-ingestion-study.md`) et retenue par D-03/D-13 le 2026-12-29 ; **jobs analytiques implémentés et exécutés en Mission 009 (2026-12-29)** : `jobs/analytics-mapreduce/` (`JobA`, `JobB`), 48 720 153 lignes valides traitées, réconciliation complète (`docs/reviews/mission009-production-pipeline-report.md`).
- Le job pilote WordCount Java est tracé séparément (exécution, sortie observée) et ne doit pas être présenté comme un traitement analytique.
- La décision est **implémentée et exécutée (Mission 009)** ; la condition académique D-03 peut encore imposer une escalade.

## Alternatives

- **Trois jobs indépendants** : valide mais relit le flux trois fois ; à comparer par mesure.
- **Un seul mapper monolithique** : rejeté comme conception par défaut ; un mapper enveloppe reste une seule classe physique et doit être justifié par une contrainte réelle.
- **Traitement local pandas** : rejeté pour la démonstration Hadoop.
- **Lecture directe Parquet par le mapper Streaming** : rejetée (non conforme au contrat Streaming standard).
- **Option A — MapReduce Java natif Parquet** : **retenue (D-03/D-13)** — validée par PoC sur Hadoop 3.5.0 (lecture directe, types exacts, projection, aucun échange texte).
- **Option B — conversion préalable CSV/JSONL/TSV** : étude historique de repli ; mesurée sur 100 000 lignes ; TSV recommandé parmi les formats mesurés si Hadoop Streaming était imposé.
- **Option C — Spark/Hive/DuckDB** : non retenue ; Spark/Hive absents de l'image et non justifiés ; DuckDB reste un outil local de profilage.

## Questions ouvertes

**Aucune décision ouverte D-03/D-07/D-13** (closes le 2026-12-29). **Condition résiduelle bloquante académique D-03** : vérifier les exigences effectives du professeur (T008), ne jamais inventer de validation ; si Hadoop Streaming Python était imposé, escalader et rouvrir D-03/D-13 par une décision documentée. Conditions d'implémentation : dimensionnement mesuré des mappers/reducers (D-04), tests des Job A/B, `median_duration_min=null` publié.
