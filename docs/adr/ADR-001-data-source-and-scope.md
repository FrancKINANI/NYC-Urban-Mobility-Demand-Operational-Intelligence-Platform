# ADR-001 — Source, périmètre et période des données

- **Status:** Accepted (décision D-01 tranchée le 2026-12-22 : périmètre **2025 uniquement**, 2022–2024 différés)
- **Date:** 2026-12-15 (révisé le 2026-12-22)
- **Décision liée :** D-01

## Contexte

Le projet doit exploiter un dataset volumineux, public, documenté et pertinent pour l'analyse de mobilité urbaine. Le cours impose HDFS, Hadoop MapReduce, MongoDB et Redis, avec un périmètre Demand-Performance.

Les fichiers Yellow Taxi 2022–2025 ont été vérifiés disponibles le 2026-12-15 (48 fichiers, 167 858 646 lignes, 2,77 GB compressés, 3 variantes de schéma). Le profilage complet 2025 a été exécuté le 2026-12-22 (12 fichiers, 48 722 602 lignes, 0,83 GB compressés, variante C). Le porteur du projet a fixé le périmètre de travail actuel à **2025 uniquement** ; les années 2022–2024 pourront être traitées plus tard.

## Décision

Utiliser **NYC TLC Yellow Taxi Trip Records** comme source primaire, pour la seule ville de New York, et retenir le **périmètre 2025 uniquement** :

- **12 fichiers mensuels Parquet** `yellow_tripdata_2025-01.parquet` → `yellow_tripdata_2025-12.parquet` ;
- **48 722 602 lignes** mesurées, **829 973 299 octets compressés (0,83 GB)**, **1 292 228 587 octets non compressés** ;
- **une seule variante de schéma** sur 2025 : variante C (20 colonnes, avec `cbd_congestion_fee`) ;
- **2022–2024 (36 fichiers) : différés**, hors périmètre de travail actuel. Leur traitement éventuel ultérieur nécessitera l'harmonisation des variantes A/B (schéma canonique déjà défini, ADR-005) et une mise à jour du `dataset_version`.
- **2026 et autres types de taxi : hors périmètre** (D-16).

Le `dataset_version` initial est `yellow_2025_v001`.

## Justification

- Source publique officielle, schéma documenté, publication mensuelle en Parquet.
- Le périmètre 2025 seul reste suffisant pour un projet pédagogique Hadoop : 48,72 M de lignes, 0,83 GB compressés, 12 fichiers, présence réelle d'anomalies de qualité (durées/distances nulles, zones 264/265, timestamps hors période, DST).
- Un seul schéma sur 2025 simplifie l'ingestion immédiate, tout en conservant le schéma canonique et l'harmonisation pour préparer une extension future.
- Le périmètre mono-ville, mono-type de taxi et mono-année limite la complexité et le temps d'exécution.

## Conséquences

- Toutes les volumétries, exigences, diagrammes, journaux et critères de validation portent sur **2025 uniquement** (12 fichiers, 48 722 602 lignes, 0,83 GB) ; toute mention de 2022–2024 est explicitement marquée « différé ».
- Le schéma canonique versionné reste appliqué (harmonisation `Airport_fee` → `airport_fee`, casts, `cbd_congestion_fee`).
- Une éventuelle extension à 2022–2024 (ou 2026) nécessitera une révision de cette ADR et un nouveau `dataset_version`.
- Le périmètre ne représente pas tous les modes de mobilité (pas Green/FHV/HVFHV).
- Les trajets observés ne mesurent pas la demande non satisfaite (ADR-002).
- Les données TLC sont déclaratives et TLC ne garantit pas leur exactitude ; 29 pickups sortent de l'année 2025 et devront suivre la politique D-05.

## Alternatives

- **2022–2025 complet (48 fichiers)** : disponible et profilé, mais écarté pour le périmètre de travail actuel ; conservé comme extension différée.
- **Green Taxi / FHV / HVFHV** : plus large mais schémas et volumes hétérogènes ; hors MVP.
- **Plusieurs villes** : comparaison intéressante mais coûteuse en intégration ; hors périmètre.

## Questions ouvertes

D-16 (extension 2026 / autres taxis, hors périmètre initial). D-01 est tranchée. L'environnement est tranché séparément (D-02 : Docker, ADR-009).
