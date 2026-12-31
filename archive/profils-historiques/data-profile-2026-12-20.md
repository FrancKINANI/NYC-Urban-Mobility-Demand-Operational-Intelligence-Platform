# Profilage complet des données Yellow Taxi TLC — 2022–2025

**Date d'exécution :** 2026-12-20  
**Portée :** 48 fichiers, 167,858,646 lignes, 2,773,818,293 octets  
**Méthode :** DuckDB 2.0.1 (3 threads, limite 10GB), lecture de tous les Parquet, aucun échantillonnage.  
**Durée observée :** 636.0 s  
**Preuves JSON :** `reports/evidence/data_profile_2026-12-20.json`

> Ce rapport mesure. Il ne fige aucun seuil métier : les décisions D-05, D-06 et D-14 restent à arbitrer.

## 1. Inventaire et schémas

| Variante | Fichiers | Lignes | Colonnes spécifiques |
|---|---:|---:|---|
| 1 | 13 | 42,722,864 | — |
| 2 | 23 | 76,413,180 | Airport_fee |
| 3 | 12 | 48,722,602 | Airport_fee, cbd_congestion_fee |

Total mesuré : **167,858,646 lignes** ; total métadonnées : **167,858,646** (écart nul attendu).

### 1.1 Ressources hôte (T010)

| Ressource | Valeur observée |
|---|---|
| CPU | 4 vCPU |
| RAM | 15.5 GiB |
| Disque `/home` | 136.6 GB libres / 253.9 GB |
| Docker | 29.10.1 |
| Python / DuckDB | 3.12.14 / 2.0.1 |

## 2. Volumétrie et distributions

| Indicateur | Valeur |
|---|---:|
| Lignes | 167,858,646 |
| Pickup min / max | 2001-01-01 00:03:14 / 2026-06-26 23:53:12 |
| Dropoff min / max | 1970-01-20 10:16:32 / 2026-06-27 20:59:10 |
| Durée médiane / p90 / p99 / p99.9 (min) | 12.88 / 32.37 / 69.22 / 125.57 |
| Distance médiane / p90 / p99 / p99.9 (mi) | 1.81 / 8.87 / 20.00 / 29.84 |
| Vitesse médiane / p90 / p99 / p99.9 (mph) | 9.68 / 19.70 / 35.60 / 49.84 |
| Distance min / max (mi) | 0.0 / 398608.62 |
| Durée min / max (min) | -28248298.466666665 / 10322055.183333334 |

## 3. Nulls et anomalies de qualité

| Indicateur | Lignes | % |
|---|---:|---:|
| Pickup NULL | 0 | 0.0000 % |
| Dropoff NULL | 0 | 0.0000 % |
| Dropoff < pickup | 19,898 | 0.0119 % |
| Durée < 0 | 19,898 | 0.0119 % |
| Durée = 0 | 587,520 | 0.3500 % |
| Durée > 6 h | 116,050 | 0.0691 % |
| Durée > 24 h | 1,140 | 0.0007 % |
| Distance NULL | 0 | 0.0000 % |
| Distance < 0 | 0 | 0.0000 % |
| Distance = 0 | 3,526,779 | 2.1010 % |
| Distance > 100 mi | 7,316 | 0.0044 % |
| Distance > 500 mi | 5,152 | 0.0031 % |
| Vitesse > 60 mph | 109,079 | 0.0650 % |
| Vitesse > 100 mph | 89,457 | 0.0533 % |
| Vitesse > 200 mph | 73,524 | 0.0438 % |
| PU LocationID NULL | 0 | 0.0000 % |
| PU hors 1..265 | 0 | 0.0000 % |
| PU = 264 (Unknown) | 1,038,915 | 0.6189 % |
| PU = 265 (N/A) | 161,804 | 0.0964 % |
| DO LocationID NULL | 0 | 0.0000 % |
| DO hors 1..265 | 0 | 0.0000 % |
| DO = 264 (Unknown) | 965,793 | 0.5754 % |
| DO = 265 (N/A) | 712,573 | 0.4245 % |
| Passenger NULL | 18,380,785 | 10.9502 % |
| Passenger = 0 | 2,007,765 | 1.1961 % |
| Passenger < 0 | 0 | 0.0000 % |
| Passenger > 6 | 1,251 | 0.0007 % |
| Fare NULL | 0 | 0.0000 % |
| Fare < 0 | 4,214,194 | 2.5106 % |
| Fare = 0 | 69,001 | 0.0411 % |
| Total NULL | 0 | 0.0000 % |
| Total < 0 | 2,215,654 | 1.3200 % |
| Total = 0 | 24,171 | 0.0144 % |
| Tip < 0 | 8,229 | 0.0049 % |
| Airport_fee NULL | 18,380,785 | 10.9502 % |
| cbd_congestion_fee NULL | 119,136,044 | 70.9740 % |

### 3.1 Scénarios de règles (D-05) — comptages non additifs

Les lignes peuvent cumuler plusieurs anomalies ; ces scénarios ne s'additionnent pas.

| Scénario | Lignes | % |
|---|---:|---:|
| Rejet minimal (timestamps manquants, dropoff < pickup, durée < 0, distance < 0, LocationID hors 1..265) | 19,898 | 0.0119 % |
| Rejet minimal + durée = 0 ou distance = 0 | 4,078,653 | 2.4298 % |
| PU ou DO dans 264/265 | 2,198,553 | 1.3098 % |
| Durée > 6 h ou distance > 100 mi ou vitesse > 100 mph | 207,317 | 0.1235 % |
| Durée = 0 ET distance = 0 | 55,435 | 0.0330 % |
| Durée <= 0 ET distance <= 0 | 55,544 | 0.0331 % |
| Durée > 6 h ET vitesse > 100 mph | 4 | 0.0000 % |

### 3.2 Montants négatifs par type de paiement

Les montants négatifs ne sont pas répartis uniformément : ils se concentrent sur certains types de paiement (0 = flex, 4 = dispute, 6 = void). Ils ne doivent pas être interprétés comme des trajets invalides sans règle métier explicite.

| payment_type | Lignes | Fare < 0 | Total < 0 | Fare min | Fare max |
|---:|---:|---:|---:|---:|---:|
| 1 | 121,448,854 | 1,858 | 1,902 | -332.0 | 12015.47 |
| 2 | 24,362,831 | 473,493 | 485,403 | -2164.6 | 386983.63 |
| 0 | 18,380,785 | 2,181,696 | 170,659 | -133391414.0 | 9792.0 |
| 4 | 2,631,086 | 1,250,557 | 1,250,956 | -1807.6 | 863372.12 |
| 3 | 1,035,075 | 306,590 | 306,734 | -2564.0 | 395844.94 |
| 5 | 15 | 0 | 0 | 0.0 | 62.0 |

- `payment_type=0` : 18,380,785 lignes, à comparer aux 18,380,785 lignes avec `passenger_count` NULL ; ces nulls ne sont donc pas aléatoires et ne doivent pas être interprétés comme des trajets invalides sans règle métier.

## 4. Anomalies temporelles et DST

- Pickup hors du mois du fichier : **2,828** lignes.
- Pickup hors 2022–2025 : **666** lignes.
- Fenêtres locales DST (heure répétée en novembre, heure inexistante en mars) :

| Fenêtre | Type | Lignes pickup |
|---|---|---:|
| fallback_2022 | ambiguous_fall_back | 8,463 |
| springforward_2022 | nonexistent_spring_forward | 0 |
| fallback_2023 | ambiguous_fall_back | 8,435 |
| springforward_2023 | nonexistent_spring_forward | 0 |
| fallback_2024 | ambiguous_fall_back | 9,869 |
| springforward_2024 | nonexistent_spring_forward | 0 |
| fallback_2025 | ambiguous_fall_back | 11,687 |
| springforward_2025 | nonexistent_spring_forward | 0 |

- Heure répétée du fall-back : 8,435 à 11,687 pickups par an ; heure inexistante du spring-forward : 0 pickup au total. Les timestamps étant locaux sans offset, l'heure répétée est ambiguë ; la politique D-06 doit préciser si les deux occurrences sont fusionnées dans le même bucket local et comment l'heure inexistante est traitée (aucune ligne synthétique).

## 5. Doublons

| Définition | Lignes dupliquées | Groupes | Lignes excédentaires | Multiplicité max |
|---|---:|---:|---:|---:|
| Toutes colonnes métier | 8 | 8 | 8 | 2 |
| Clé métier réduite | 9 | 9 | 9 | 2 |

- Fichiers contenant au moins un doublon strict : `yellow_tripdata_2022-10.parquet` (1), `yellow_tripdata_2023-11.parquet` (2), `yellow_tripdata_2024-02.parquet` (1), `yellow_tripdata_2024-07.parquet` (1), `yellow_tripdata_2024-10.parquet` (2), `yellow_tripdata_2025-07.parquet` (1).

## 6. Synthèse par année

| Année | Lignes | Durée = 0 | Durée > 6 h | Distance = 0 | Vitesse > 100 | PU 264/265 | DO 264/265 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2001 | 12 | 0 | 6 | 0 | 0 | 0 | 2 |
| 2002 | 463 | 0 | 149 | 76 | 1 | 20 | 15 |
| 2003 | 15 | 0 | 7 | 2 | 0 | 0 | 4 |
| 2007 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2008 | 68 | 0 | 48 | 2 | 0 | 0 | 2 |
| 2009 | 79 | 0 | 31 | 8 | 1 | 0 | 6 |
| 2012 | 1 | 0 | 1 | 1 | 0 | 0 | 0 |
| 2014 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| 2021 | 24 | 0 | 0 | 1 | 0 | 0 | 0 |
| 2022 | 39,655,573 | 18,422 | 46,786 | 573,980 | 46,911 | 564,241 | 431,703 |
| 2023 | 38,310,138 | 13,094 | 32,101 | 773,445 | 18,133 | 387,213 | 552,113 |
| 2024 | 41,169,691 | 11,935 | 22,001 | 776,306 | 12,170 | 146,202 | 370,254 |
| 2025 | 48,722,578 | 544,069 | 14,918 | 1,402,958 | 12,241 | 103,043 | 324,266 |
| 2026 | 2 | 0 | 1 | 0 | 0 | 0 | 1 |

- Durée = 0 : 18,422 lignes en 2022 contre 544,069 en 2025 ; la hausse 2025 est concentrée sur certains mois (voir annexe) et justifie un examen ciblé avant de fixer D-05.

## 7. Implications pour les décisions ouvertes

### D-05 — seuils et règles de qualité

Les scénarios du §3.1 montrent l'ordre de grandeur : un rejet minimal (incohérences dures) touche 19,898 lignes, tandis qu'ajouter durée = 0 ou distance = 0 en rejet bloquant en toucherait 4,078,653. Les zones 264/265 concernent 2,198,553 lignes (PU ou DO), et les valeurs extrêmes mesurées 207,317. Le choix bloquant/flag reste à arbitrer, ainsi que le traitement des montants négatifs (concentrés sur les types 0/4) et la vérification de `raw_rows = valid_rows + rejected_rows`.

### D-06 — fuseau et DST

Les fenêtres DST sont mesurées ; l'heure répétée contient des lignes réelles, l'heure inexistante n'en contient aucune. La politique (fusion de l'heure répétée, absence de l'heure inexistante, aucune ligne synthétique) reste à documenter et à confirmer dans le guide TLC.

### D-14 — doublons

Deux définitions sont mesurées : doublon strict sur toutes les colonnes métier (8 lignes) et doublon sur une clé réduite (9 lignes). La politique (flag sans suppression silencieuse, déduplication explicite) reste à trancher ; le `trip_id` déterministe `source_file + source_row_number` n'est pas affecté.

### D-04 — dimensionnement

Les ressources hôte sont consignées dans le JSON. Le dimensionnement HDFS (block size, réplication, volumes) reste à valider après démarrage Docker et mesure des couches dérivées.

## 8. Limites

- Aucun job Hadoop, HDFS, MongoDB ou Redis n'a été exécuté pour ce profilage.
- Les doublons utilisent un hash 64 bits ; les collisions sont négligeables mais non nulles.
- Les seuils « extrêmes » sont des bornes de mesure, pas des décisions métier.
- Les comptages de scénarios ne sont pas additifs : une ligne peut cumuler plusieurs anomalies.
- Le profilage porte sur les 48 fichiers 2022–2025 ; la période finale (D-01) reste à valider.

## 9. Annexe — anomalies par fichier

| Fichier | Lignes | Hors mois | Durée = 0 | Distance = 0 | Vitesse > 100 | PU 264/265 | DO 264/265 | Doublons stricts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| yellow_tripdata_2022-01.parquet | 2,463,931 | 52 | 1,096 | 29,373 | 3,183 | 29,788 | 26,042 | 0 |
| yellow_tripdata_2022-02.parquet | 2,979,431 | 64 | 1,227 | 32,515 | 3,388 | 35,324 | 30,739 | 0 |
| yellow_tripdata_2022-03.parquet | 3,627,882 | 89 | 1,404 | 41,368 | 4,263 | 47,156 | 39,794 | 0 |
| yellow_tripdata_2022-04.parquet | 3,599,920 | 158 | 1,568 | 40,817 | 4,685 | 48,257 | 37,867 | 0 |
| yellow_tripdata_2022-05.parquet | 3,588,295 | 143 | 1,762 | 46,438 | 4,701 | 48,433 | 37,666 | 0 |
| yellow_tripdata_2022-06.parquet | 3,558,124 | 512 | 1,656 | 52,481 | 7,234 | 45,912 | 37,099 | 0 |
| yellow_tripdata_2022-07.parquet | 3,174,394 | 82 | 1,690 | 45,679 | 3,900 | 48,065 | 36,676 | 0 |
| yellow_tripdata_2022-08.parquet | 3,152,677 | 53 | 1,570 | 48,906 | 3,313 | 49,777 | 35,772 | 0 |
| yellow_tripdata_2022-09.parquet | 3,183,767 | 77 | 1,598 | 52,049 | 2,464 | 47,927 | 35,738 | 0 |
| yellow_tripdata_2022-10.parquet | 3,675,411 | 91 | 1,899 | 62,198 | 3,958 | 56,735 | 38,067 | 1 |
| yellow_tripdata_2022-11.parquet | 3,252,717 | 97 | 1,389 | 59,618 | 3,155 | 53,651 | 35,264 | 0 |
| yellow_tripdata_2022-12.parquet | 3,399,549 | 46 | 1,563 | 62,617 | 2,666 | 53,233 | 40,990 | 0 |
| yellow_tripdata_2023-01.parquet | 3,066,766 | 48 | 1,118 | 45,862 | 1,510 | 41,763 | 33,549 | 0 |
| yellow_tripdata_2023-02.parquet | 2,913,955 | 55 | 989 | 41,098 | 1,563 | 37,554 | 36,363 | 0 |
| yellow_tripdata_2023-03.parquet | 3,403,766 | 189 | 1,096 | 48,528 | 2,121 | 34,473 | 48,120 | 0 |
| yellow_tripdata_2023-04.parquet | 3,288,250 | 95 | 1,081 | 40,234 | 1,717 | 36,145 | 51,612 | 0 |
| yellow_tripdata_2023-05.parquet | 3,513,649 | 50 | 1,102 | 46,895 | 1,677 | 38,493 | 55,325 | 0 |
| yellow_tripdata_2023-06.parquet | 3,307,234 | 41 | 1,064 | 47,472 | 1,680 | 35,345 | 53,079 | 0 |
| yellow_tripdata_2023-07.parquet | 2,907,108 | 59 | 1,233 | 49,790 | 1,453 | 31,111 | 49,155 | 0 |
| yellow_tripdata_2023-08.parquet | 2,824,209 | 34 | 1,280 | 57,429 | 1,282 | 28,339 | 46,699 | 0 |
| yellow_tripdata_2023-09.parquet | 2,846,722 | 32 | 920 | 98,547 | 1,207 | 29,029 | 45,840 | 0 |
| yellow_tripdata_2023-10.parquet | 3,522,285 | 53 | 1,170 | 121,686 | 1,319 | 31,878 | 51,957 | 0 |
| yellow_tripdata_2023-11.parquet | 3,339,715 | 31 | 1,033 | 102,583 | 1,239 | 27,354 | 45,938 | 2 |
| yellow_tripdata_2023-12.parquet | 3,376,567 | 43 | 1,008 | 73,333 | 1,366 | 15,733 | 34,491 | 0 |
| yellow_tripdata_2024-01.parquet | 2,964,624 | 18 | 814 | 60,371 | 1,024 | 12,018 | 28,083 | 0 |
| yellow_tripdata_2024-02.parquet | 3,007,526 | 15 | 796 | 68,225 | 883 | 11,094 | 25,911 | 1 |
| yellow_tripdata_2024-03.parquet | 3,582,628 | 23 | 1,011 | 87,168 | 1,178 | 13,648 | 30,885 | 0 |
| yellow_tripdata_2024-04.parquet | 3,514,289 | 9 | 1,019 | 45,813 | 1,062 | 12,848 | 30,774 | 0 |
| yellow_tripdata_2024-05.parquet | 3,723,833 | 33 | 1,105 | 49,791 | 1,071 | 13,863 | 33,261 | 0 |
| yellow_tripdata_2024-06.parquet | 3,539,193 | 51 | 1,132 | 52,954 | 1,048 | 13,514 | 33,249 | 0 |
| yellow_tripdata_2024-07.parquet | 3,076,903 | 47 | 1,063 | 48,045 | 996 | 11,729 | 31,346 | 1 |
| yellow_tripdata_2024-08.parquet | 2,979,183 | 51 | 1,009 | 57,413 | 956 | 10,398 | 30,034 | 0 |
| yellow_tripdata_2024-09.parquet | 3,633,030 | 49 | 1,116 | 81,121 | 1,081 | 11,728 | 30,562 | 0 |
| yellow_tripdata_2024-10.parquet | 3,833,771 | 40 | 963 | 81,639 | 1,006 | 12,453 | 37,280 | 2 |
| yellow_tripdata_2024-11.parquet | 3,646,369 | 50 | 783 | 68,315 | 910 | 11,175 | 28,318 | 0 |
| yellow_tripdata_2024-12.parquet | 3,668,371 | 34 | 1,124 | 75,450 | 956 | 11,733 | 30,555 | 0 |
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

