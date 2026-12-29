# Problème métier, questions analytiques et KPIs

## 1. Axes analytiques

### A. Demand Intelligence (demande observée)

Question principale : où et quand observe-t-on le plus de départs de taxis enregistrés, et comment ces volumes évoluent-ils ?

Questions secondaires :
- Quels créneaux horaires concentrent le plus de départs enregistrés ?
- Comment les profils diffèrent-ils selon le jour de la semaine et le mois ?
- Quelles zones contribuent le plus au volume de départs ?
- Quels couples origine-destination sont les plus fréquents ?
- Quelles zones présentent une croissance notable par rapport à une période comparable ?

### B. Operational Performance

Question principale : comment varient les durées, distances et vitesses estimées des trajets enregistrés selon le temps et la géographie ?

Questions secondaires :
- Quelle est la distribution des durées de trajet ?
- Quelles zones/périodes présentent des durées médianes plus élevées ?
- Quels trajets sont suspects au regard de règles de qualité ?
- Comment évolue la vitesse estimée selon les segments ?

La vitesse calculée à partir de distance et durée est un indicateur descriptif. Elle ne prouve pas la congestion et ne permet pas d'en identifier la cause.

## 2. Demande observée vs demande réelle / non satisfaite

| Notion | Définition | Mesurable avec les données TLC Yellow Taxi ? |
|---|---|---|
| **Demande observée** | Courses effectivement enregistrées et terminées dans les fichiers TLC. C'est un **proxy** de l'activité de déplacement en taxi jaune. | Oui : comptage des trajets valides par zone/heure. |
| **Demande réelle / latente** | Ensemble des intentions de déplacement qui auraient choisi le taxi jaune à ce moment-là. | Non. Impossible à identifier sans données d'enquête, d'appels, d'applications ou de trafic. |
| **Demande non satisfaite** | Personnes cherchant un taxi sans en trouver, ou renonçant / reportant leur trajet. | Non. Aucun champ TLC ne mesure les tentatives non abouties. |
| **Offre / disponibilité** | Nombre et position des taxis disponibles/inoccupés. | Non. Les fichiers décrivent les trajets effectués, pas les véhicules en attente. |

Conséquences de conception :
- Les KPI de « demande » sont nommés explicitement **pickups observés / observed trips**, pas « demande totale ».
- Une baisse du volume observé peut refléter une baisse de demande, une baisse d'offre, une fermeture, un événement météo, une grève ou une lacune d'enregistrement : ces causes ne sont pas départageables avec la source seule.
- Les prévisions portent sur le **volume de pickups observés**, pas sur la demande non satisfaite.
- Le dashboard affiche une mention de limite d'interprétation.

## 3. Catalogue KPI

| KPI | Définition | Grain | Champs requis | Collection cible |
|---|---|---|---|---|
| Total Trips | Nombre d'enregistrements valides | période | trip record | API / agrégat |
| Pickup Volume (observed) | Nombre de trajets enregistrés valides par zone de départ | zone × heure | `PULocationID`, `tpep_pickup_datetime` | `demand_hourly_zone` |
| Dropoff Volume | Nombre de trajets par zone d'arrivée | zone × période | `DOLocationID`, timestamp de fin | `od_flows` / agrégat API |
| Hourly Demand (observed) | Départs enregistrés par heure | zone × heure | pickup datetime, `PULocationID` | `demand_hourly_zone` |
| Demand Share | Pickup volume zone / total pickup volume | zone × période | volumes agrégés | calcul API / dashboard |
| Period-over-Period Change | `(Vt - Vref) / Vref × 100` | zone × période | volumes agrégés | calcul API / dashboard |
| Mean Duration | Moyenne des durées valides | zone × heure | pickup/dropoff datetime | `performance_hourly_zone` |
| Median Duration | Médiane des durées valides | zone × période | durées | `performance_hourly_zone.median_duration_min = null` dans le MVP (D-07) |
| Mean Distance | Moyenne des distances valides | zone × heure | `trip_distance` | `performance_hourly_zone` |
| Estimated Speed | `trip_distance / (duration_minutes / 60)` en mph | trajet puis agrégation | distance, durée | `performance_hourly_zone` |
| Invalid Record Rate | enregistrements invalides / enregistrements inspectés | lot / run | règles de qualité | `pipeline_runs`, rapport qualité |
| Flagged Record Rate | enregistrements valides mais marqués atypiques / valides | lot / run | `quality_flags` | rapport qualité |
| OD Flow Volume | Nombre de trajets par origine-destination | OD × période | `PULocationID`, `DOLocationID` | `od_flows` |
| Forecasted Pickups | Volume prévu de départs observés | zone × heure future | historique agrégé | `forecast_hourly_zone` |
| MAE / RMSE | Erreur de prévision sur holdout temporel | zone ou global | prédiction, réel | rapport d'évaluation |

## 4. Définitions et précautions

- **`trip_id` (technique)** : identifiant créé à l'ingestion si aucune clé stable n'existe. Les fichiers TLC n'exposent pas de clé métier unique garantie ; ne pas supposer l'unicité d'une ligne. **D-14 (2026-12-29)** : provenance `source_file + source_row_number` ; le hash sert à **détecter des candidats doublons** seulement, sans suppression automatique sans règle métier ; ingestion et publication idempotentes.
- **Durée en minutes** : `(tpep_dropoff_datetime - tpep_pickup_datetime)` en minutes.
- **Vitesse en mph** : `trip_distance / (duration_minutes / 60)` lorsque durée > 0 et distance définie > 0. Une vitesse élevée peut signaler une erreur de distance, de timestamp ou de déclaration ; elle n'est pas interprétée comme preuve de comportement réel.
- **Seuils qualité** : configurables et justifiés par le profilage (**D-05**, 2026-12-29) ; valeurs extrêmes marquées avec `quality_flags` et conservées, rejet minimal uniquement (timestamps obligatoires invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période) ; chaque métrique a son propre sous-ensemble valide ; les seuils restent à fixer/justifier à l'implémentation, sans invention.
- **Croissance (D-12)** : période précédente de même durée ; référence nulle → variation `null` ; volume de référence < 20 pickups → pourcentage masqué, valeurs absolues conservées (seuil 20 = règle initiale d'affichage).
- **Temporalité (D-06)** : fuseau métier `America/New_York` ; timestamps naïfs conservés tels quels ; buckets horaires en heure locale ; les deux occurrences de l'heure répétée d'hiver (fall-back) sont fusionnées dans le même bucket mural ; limite documentée, aucune reconstruction d'instant UTC exact. Les heures affichées indiquent le fuseau.
- **Agrégats** : distinguer systématiquement les trajets bruts, valides, marqués (`flagged`) et exclus/quarantinés. Les moyennes d'une période longue se recalculent à partir des sommes et comptages, pas en moyennant des moyennes.

## 5. Prévision

### Cible

Nombre de pickups observés dans une zone `z` pendant une heure `t` :

`y(z,t) = count(trajets valides où PULocationID=z et pickup_hour=t)`

### Features candidates

- heure de la journée, jour de semaine, mois ;
- indicateur week-end ;
- lags 1 h, 24 h, 168 h si l'historique le permet ;
- moyennes mobiles calculées uniquement avec le passé ;
- variables calendaires documentées (jours fériés éventuels).

Aucune feature ne doit utiliser d'information future (pas de leakage).

### Évaluation

- **Baselines comparées (D-11)** : naïve (même heure le jour précédent, `t - 24 h`) et saisonnière (même heure la semaine précédente, `t - 168 h`) ; construire et inspecter les séries (trous, saisonnalités) avant tout modèle.
- **Modèle candidat** : à sélectionner après évaluation des baselines, **seulement s'il est justifié** (régression, arbre boosting ou série temporelle) ; ne pas figer avant les résultats.
- **Split chronologique** train/validation/test ; aucune séparation aléatoire.
- **Métriques** : MAE et RMSE globales et par zone ; MAPE à éviter ou compléter lorsque les volumes peuvent être nuls.
- **Horizon et couverture des zones (D-11)** : **prévision horaire des pickups par zone à 24 h** ; la couverture des zones à faible volume est traitée explicitement dans l'évaluation (zones à faible volume, MAPE évitée/complétée si volumes nuls).

## 6. Limites d'interprétation

- Les pickups sont une mesure de demande observée/proxy, pas de la demande totale.
- Les durées et distances sont déclaratives et peuvent contenir des erreurs.
- Les données TLC ne suffisent pas à attribuer les variations à la circulation, à la météo, aux événements ou à la disponibilité des véhicules.
- Les résultats doivent être présentés comme des associations descriptives, sauf preuve causale indépendante.
- Un « faible volume » ou une « vitesse faible » ne doit pas être présenté comme une preuve de pénurie de taxis ou de congestion.
