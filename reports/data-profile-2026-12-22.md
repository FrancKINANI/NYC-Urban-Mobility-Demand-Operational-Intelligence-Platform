# Profilage complet des données Yellow Taxi TLC — 2025

**Date d'exécution :** 2026-12-22  
**Portée :** 12 fichiers, 48,722,602 lignes, 829,973,299 octets  
**Méthode :** DuckDB 2.0.1 (3 threads, limite 10GB), lecture de tous les Parquet, aucun échantillonnage.  
**Durée observée :** 178.2 s  
**Preuves JSON :** `reports/evidence/data_profile_2026-12-22.json`

> Ce rapport mesure. Il ne fige aucun seuil métier : les décisions D-05, D-06 et D-14 restent à arbitrer.

## 1. Inventaire et schémas

| Variante | Fichiers | Lignes | Colonnes spécifiques |
|---|---:|---:|---|
| 1 | 12 | 48,722,602 | — |

Total mesuré : **48,722,602 lignes** ; total métadonnées : **48,722,602** (écart nul attendu).

### 1.1 Ressources hôte (T010)

| Ressource | Valeur observée |
|---|---|
| CPU | 4 vCPU |
| RAM | 15.5 GiB |
| Disque `/home` | 139.2 GB libres / 253.9 GB |
| Docker | 29.10.1 |
| Python / DuckDB | 3.12.14 / 2.0.1 |

## 2. Volumétrie et distributions

| Indicateur | Valeur |
|---|---:|
| Lignes | 48,722,602 |
| Pickup min / max | 2007-12-05 18:45:00 / 2025-12-31 23:59:59 |
| Dropoff min / max | 2007-12-05 19:02:00 / 2026-01-05 13:00:34 |
| Durée médiane / p90 / p99 / p99.9 (min) | 13.48 / 32.72 / 70.85 / 113.85 |
| Distance médiane / p90 / p99 / p99.9 (mi) | 1.85 / 8.66 / 19.55 / 29.93 |
| Vitesse médiane / p90 / p99 / p99.9 (mph) | 9.49 / 19.28 / 34.45 / 46.94 |
| Distance min / max (mi) | 0.0 / 397994.37 |
| Durée min / max (min) | -51472.316666666666 / 14880.766666666666 |

## 3. Nulls et anomalies de qualité

| Indicateur | Lignes | % |
|---|---:|---:|
| Pickup NULL | 0 | 0.0000 % |
| Dropoff NULL | 0 | 0.0000 % |
| Dropoff < pickup | 2,235 | 0.0046 % |
| Durée < 0 | 2,235 | 0.0046 % |
| Durée = 0 | 544,069 | 1.1167 % |
| Durée > 6 h | 14,916 | 0.0306 % |
| Durée > 24 h | 352 | 0.0007 % |
| Distance NULL | 0 | 0.0000 % |
| Distance < 0 | 0 | 0.0000 % |
| Distance = 0 | 1,402,958 | 2.8795 % |
| Distance > 100 mi | 2,870 | 0.0059 % |
| Distance > 500 mi | 2,064 | 0.0042 % |
| Vitesse > 60 mph | 16,918 | 0.0347 % |
| Vitesse > 100 mph | 12,242 | 0.0251 % |
| Vitesse > 200 mph | 9,021 | 0.0185 % |
| PU LocationID NULL | 0 | 0.0000 % |
| PU hors 1..265 | 0 | 0.0000 % |
| PU = 264 (Unknown) | 80,873 | 0.1660 % |
| PU = 265 (N/A) | 22,170 | 0.0455 % |
| DO LocationID NULL | 0 | 0.0000 % |
| DO hors 1..265 | 0 | 0.0000 % |
| DO = 264 (Unknown) | 105,193 | 0.2159 % |
| DO = 265 (N/A) | 219,073 | 0.4496 % |
| Passenger NULL | 11,611,894 | 23.8327 % |
| Passenger = 0 | 260,062 | 0.5338 % |
| Passenger < 0 | 0 | 0.0000 % |
| Passenger > 6 | 146 | 0.0003 % |
| Fare NULL | 0 | 0.0000 % |
| Fare < 0 | 2,848,620 | 5.8466 % |
| Fare = 0 | 21,614 | 0.0444 % |
| Total NULL | 0 | 0.0000 % |
| Total < 0 | 973,721 | 1.9985 % |
| Total = 0 | 6,801 | 0.0140 % |
| Tip < 0 | 1,693 | 0.0035 % |
| Airport_fee NULL | 11,611,894 | 23.8327 % |
| cbd_congestion_fee NULL | 0 | 0.0000 % |

### 3.1 Scénarios de règles (D-05) — comptages non additifs

Les lignes peuvent cumuler plusieurs anomalies ; ces scénarios ne s'additionnent pas.

| Scénario | Lignes | % |
|---|---:|---:|
| Rejet minimal (timestamps manquants, dropoff < pickup, durée < 0, distance < 0, LocationID hors 1..265) | 2,235 | 0.0046 % |
| Rejet minimal + durée = 0 ou distance = 0 | 1,933,711 | 3.9688 % |
| PU ou DO dans 264/265 | 371,657 | 0.7628 % |
| Durée > 6 h ou distance > 100 mi ou vitesse > 100 mph | 27,846 | 0.0572 % |
| Durée = 0 ET distance = 0 | 15,539 | 0.0319 % |
| Durée <= 0 ET distance <= 0 | 15,551 | 0.0319 % |
| Durée > 6 h ET vitesse > 100 mph | 1 | 0.0000 % |

### 3.2 Montants négatifs par type de paiement

Les montants négatifs ne sont pas répartis uniformément : ils se concentrent sur certains types de paiement (0 = flex, 4 = dispute, 6 = void). Ils ne doivent pas être interprétés comme des trajets invalides sans règle métier explicite.

| payment_type | Lignes | Fare < 0 | Total < 0 | Fare min | Fare max |
|---:|---:|---:|---:|---:|---:|
| 1 | 31,054,000 | 1,130 | 1,139 | -332.0 | 2200.3 |
| 0 | 11,611,894 | 2,047,089 | 167,218 | -471.6 | 747.6 |
| 2 | 4,654,345 | 186,208 | 191,003 | -1508.7 | 325478.05 |
| 4 | 1,094,213 | 514,027 | 514,156 | -1807.6 | 863372.12 |
| 3 | 308,147 | 100,166 | 100,205 | -1777.5 | 132531.36 |
| 5 | 3 | 0 | 0 | 0.0 | 51.8 |

- `payment_type=0` : 11,611,894 lignes, à comparer aux 11,611,894 lignes avec `passenger_count` NULL ; ces nulls ne sont donc pas aléatoires et ne doivent pas être interprétés comme des trajets invalides sans règle métier.

## 4. Anomalies temporelles et DST

- Pickup hors du mois du fichier : **214** lignes.
- Pickup hors 2025 : **29** lignes.
- Fenêtres locales DST (heure répétée en novembre, heure inexistante en mars) :

| Fenêtre | Type | Lignes pickup |
|---|---|---:|
| fallback_2025 | ambiguous_fall_back | 11,687 |
| springforward_2025 | nonexistent_spring_forward | 0 |

- Heure répétée du fall-back : 11,687 à 11,687 pickups par an ; heure inexistante du spring-forward : 0 pickup au total. Les timestamps étant locaux sans offset, l'heure répétée est ambiguë ; la politique D-06 doit préciser si les deux occurrences sont fusionnées dans le même bucket local et comment l'heure inexistante est traitée (aucune ligne synthétique).

## 5. Doublons

| Définition | Lignes dupliquées | Groupes | Lignes excédentaires | Multiplicité max |
|---|---:|---:|---:|---:|
| Toutes colonnes métier | 1 | 1 | 1 | 2 |
| Clé métier réduite | 2 | 2 | 2 | 2 |

- Fichiers contenant au moins un doublon strict : `yellow_tripdata_2025-07.parquet` (1).

## 6. Synthèse par année

| Année | Lignes | Durée = 0 | Durée > 6 h | Distance = 0 | Vitesse > 100 | PU 264/265 | DO 264/265 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2007 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2008 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2009 | 6 | 0 | 0 | 0 | 1 | 0 | 0 |
| 2024 | 21 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2025 | 48,722,573 | 544,069 | 14,916 | 1,402,958 | 12,241 | 103,043 | 324,266 |

- Durée = 0 : 0 lignes en 2007 contre 544,069 en 2025 ; les variations sont concentrées sur certains mois (voir annexe) et justifient un examen ciblé avant de fixer D-05.

## 7. Implications pour les décisions ouvertes

### D-05 — seuils et règles de qualité

Les scénarios du §3.1 montrent l'ordre de grandeur : un rejet minimal (incohérences dures) touche 2,235 lignes, tandis qu'ajouter durée = 0 ou distance = 0 en rejet bloquant en toucherait 1,933,711. Les zones 264/265 concernent 371,657 lignes (PU ou DO), et les valeurs extrêmes mesurées 27,846. Le choix bloquant/flag reste à arbitrer, ainsi que le traitement des montants négatifs (concentrés sur les types 0/4) et la vérification de `raw_rows = valid_rows + rejected_rows`.

### D-06 — fuseau et DST

Les fenêtres DST sont mesurées ; l'heure répétée contient des lignes réelles, l'heure inexistante n'en contient aucune. La politique (fusion de l'heure répétée, absence de l'heure inexistante, aucune ligne synthétique) reste à documenter et à confirmer dans le guide TLC.

### D-14 — doublons

Deux définitions sont mesurées : doublon strict sur toutes les colonnes métier (1 lignes) et doublon sur une clé réduite (2 lignes). La politique (flag sans suppression silencieuse, déduplication explicite) reste à trancher ; le `trip_id` déterministe `source_file + source_row_number` n'est pas affecté.

### D-04 — dimensionnement

Les ressources hôte sont consignées dans le JSON. Le dimensionnement HDFS (block size, réplication, volumes) reste à valider après démarrage Docker et mesure des couches dérivées.

## 8. Limites

- Aucun job Hadoop, HDFS, MongoDB ou Redis n'a été exécuté pour ce profilage.
- Les doublons utilisent un hash 64 bits ; les collisions sont négligeables mais non nulles.
- Les seuils « extrêmes » sont des bornes de mesure, pas des décisions métier.
- Les comptages de scénarios ne sont pas additifs : une ligne peut cumuler plusieurs anomalies.
- Le profilage porte sur 12 fichiers (2025) ; les seuils et politiques restent à valider.

## 9. Annexe — anomalies par fichier

| Fichier | Lignes | Hors mois | Durée = 0 | Distance = 0 | Vitesse > 100 | PU 264/265 | DO 264/265 | Doublons stricts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| yellow_tripdata_2025-01.parquet | 3,475,226 | 22 | 1,927 | 90,893 | 899 | 9,521 | 24,062 | 0 |
| yellow_tripdata_2025-02.parquet | 3,577,543 | 31 | 5,071 | 99,771 | 765 | 8,635 | 21,285 | 0 |
| yellow_tripdata_2025-03.parquet | 4,145,257 | 33 | 22,199 | 103,722 | 961 | 9,235 | 24,190 | 0 |
| yellow_tripdata_2025-04.parquet | 3,970,553 | 7 | 34,606 | 91,439 | 1,002 | 8,991 | 24,892 | 0 |
| yellow_tripdata_2025-05.parquet | 4,591,845 | 24 | 64,171 | 141,121 | 1,175 | 9,687 | 30,290 | 0 |
| yellow_tripdata_2025-06.parquet | 4,322,960 | 20 | 68,352 | 134,896 | 1,396 | 8,595 | 29,232 | 0 |
| yellow_tripdata_2025-07.parquet | 3,898,963 | 7 | 56,063 | 123,774 | 947 | 8,366 | 28,294 | 1 |
| yellow_tripdata_2025-08.parquet | 3,574,091 | 17 | 47,831 | 105,184 | 941 | 7,607 | 28,644 | 0 |
| yellow_tripdata_2025-09.parquet | 4,251,015 | 7 | 57,179 | 124,483 | 1,059 | 8,215 | 28,247 | 0 |
| yellow_tripdata_2025-10.parquet | 4,428,699 | 13 | 67,966 | 125,599 | 1,122 | 8,542 | 29,228 | 0 |
| yellow_tripdata_2025-11.parquet | 4,181,444 | 24 | 60,685 | 109,420 | 1,001 | 8,035 | 27,223 | 0 |
| yellow_tripdata_2025-12.parquet | 4,305,006 | 9 | 58,019 | 152,656 | 974 | 7,614 | 28,679 | 0 |

