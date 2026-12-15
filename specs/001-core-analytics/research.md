# Research — Core NYC Mobility Analytics

**Date:** 2026-12-15  
**Statut :** synthèse des vérifications et alternatives ; les choix marqués ouverts ne sont pas décidés.

## 1. Faisabilité des données TLC Yellow Taxi

**Mesuré :**
- 48/48 fichiers mensuels 2022–2025 accessibles (HTTP 200).
- 167 858 646 lignes ; 2 773 818 293 octets compressés ; 4 494 265 491 octets non compressés (chunks Parquet).
- Tailles mensuelles : 38,1–77,8 Mo ; 8 fichiers > 64 MiB.
- Trois variantes de schéma :
  - A : 2022-01 → 2023-01 (13 mois) ;
  - B : 2023-02 → 2024-12 (23 mois), `Airport_fee` majuscule + types modifiés ;
  - C : 2025 (12 mois), ajout `cbd_congestion_fee`.
- Taxi Zone Lookup : 265 lignes, IDs 1..265 contigus ; zones spéciales 1 (EWR), 264 (Unknown/N/A), 265 (Outside NYC).
- Échantillons complets 2022-01, 2024-01, 2025-01 : anomalies temporelles (dates 2002/2008, dates hors mois), durées nulles/négatives, distances nulles, vitesses > 100 mph, nulls `passenger_count` ; aucun LocationID hors 1..265 dans ces échantillons.

**Conséquences :** schéma canonique obligatoire ; flags/quarantaine obligatoires ; seuils à fixer après profilage complet ; ne pas confondre trajets observés et demande non satisfaite.

**Limites de la vérification :** seuls les footers Parquet de 48 fichiers et 3 fichiers complets ont été inspectés. Le profilage complet (doublons, nulls financiers, distributions, zones 264/265) reste à faire.

## 2. Orchestration des trois mappers et du reducer (D-03)

### Option A — Trois jobs Hadoop Streaming chaînés
- Avantages : conforme au modèle standard mapper/reducer par job ; scripts mapper séparés faciles à tester ; claire pour le jury.
- Inconvénients : trois jobs et trois invocations de reducer ; lecture des données / orchestration plus lourde ; peut être lu comme « trois reducers » si le barème exige littéralement un seul reducer.

### Option B — Job composite avec dispatcher
- Un mapper enveloppe appelle trois modules logiques selon le type d'enregistrement ou émet les trois types de clés (`D|`, `P|`, `O|`) ; un reducer unique dispatche selon le préfixe.
- Avantages : un seul job, un seul reducer ; satisfait littéralement « 3 mappers logiques + 1 reducer ».
- Inconvénients : un seul script mapper physique ; logique de dispatch à tester ; le mapper doit générer plusieurs émissions par trajet ; négociation possible avec le barème.

**Décision :** ouverte. À valider avec le professeur avant Phase 2. Dans tous les cas, les trois responsabilités logiques et leurs contrats sont conservés.

## 3. Format d'échange Hadoop Streaming (D-13)

| Critère | JSON Lines | TSV |
|---|---|---|
| Lisibilité / évolution | Élevée | Faible (schéma figé) |
| Volume / vitesse | Plus lourd | Plus léger |
| Typage | explicite dans le JSON | via parsing manuel |
| Risque d'erreur | séparateurs robustes | tabulations/échappement |

**Décision :** ouverte ; à benchmarker sur un échantillon. Proposition par défaut : lignes `clé\tvaleur_json` (hybride) à évaluer.

## 4. Modèle MongoDB (D-07, D-08)

- Grain agrégé préféré aux lignes brutes (167,86 M lignes).
- `demand_hourly_zone` et `performance_hourly_zone` au grain `(hour_start, pickup_location_id)`.
- Sommes et comptages permettent le rollup des moyennes ; la médiane exacte n'est pas additive et reste optionnelle/différée (D-07).
- `od_flows` : grain journalier proposé, à confirmer.
- Index candidats dans `docs/06-data-schemas-and-api.md` ; validation par `explain` requise.

## 5. Cache Redis (D-10)

- Pattern cache-aside, clés versionnées par `dataset_version`, TTL à fixer après benchmark.
- Fallback MongoDB obligatoire.
- Le benchmark doit comparer les mêmes requêtes avec et sans cache et rapporter hit/miss + latences. Aucun gain n'est affirmé avant mesure.

## 6. Prévision (D-11)

- Cible : pickups horaires observés par zone.
- Baseline naïve : même heure la veille ou moyenne historique zone × heure × jour de semaine.
- Split chronologique strict ; features passées uniquement.
- Métriques MAE/RMSE globales et par zone ; MAPE évitée/complétée si volumes nuls.
- Modèle candidat et horizon non choisis ; évaluer la baseline d'abord.

## 7. Fuseau horaire et DST (D-06)

Les timestamps TLC sont des timestamps sans fuseau explicite (`timestamp[us]`). L'hypothèse courante est l'heure locale de New York. Deux politiques possibles :
- conserver l'heure locale pour les analyses horaires et documenter les heures DST ambiguës/inexistantes ;
- convertir en UTC pour le stockage et dériver l'heure locale pour l'affichage/agrégation.
Le choix doit être fait avant les features et la prévision ; il n'est pas tranché ici.

## 8. Environnement d'exécution (D-02)

- Machine inspectée : Python 3.14.10 ; Hadoop/HDFS/Java/mongosh/redis-cli absents du PATH ; Docker CLI 29.10.1 et daemon répondant ; 130 GB libres.
- Options : cluster école (préféré si disponible) ou Docker Compose pseudo-distribué.
- Aucun déploiement Hadoop/MongoDB/Redis n'a été effectué ou vérifié.
