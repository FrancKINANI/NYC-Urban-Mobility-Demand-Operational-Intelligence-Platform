# Contrats des transformations logiques et de la réduction — Java MapReduce natif Parquet

**Statut :** **aligné sur les décisions D-03/D-07/D-13 (2026-12-29, Mission 008-A) et implémenté/exécuté en Mission 009 (2026-12-29)** : `jobs/analytics-mapreduce/` (`JobA`, `JobB`), sorties JSONL validées et publiées sans changement de contrat de champs. **D-03/D-13** : Option A Java MapReduce natif lisant directement les Parquet valides (`ParquetInputFormat`/`parquet-hadoop 1.15.2`), Job A **Demande + Performance** clé `(hour_start, pickup_location_id)` et Job B **OD** clé `(period_grain, period_start, origin, destination)`, sans conversion texte de production. **D-07** : grain OD `day` retenu, `median_duration_min = null` dans le MVP, sommes/comptages publiés, moyennes = sommes/comptages. **Aucun nombre de mappers, de classes mapper, de jobs ou de tâches reducer n'est imposé par ce contrat** ; le dimensionnement est mesuré. **Condition académique résiduelle D-03** : vérifier les exigences effectives du professeur, ne jamais inventer de validation, escalader si contrainte incompatible (Hadoop Streaming imposé rouvrirait D-03/D-13). L'Option B avec conversion TSV reste une étude historique de repli (Mission 002 : sur 100 000 lignes, TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet).

## 0. Entrée : Parquet valide lu directement (D-13)

**D-13** : les jobs Java lisent directement les Parquet de `clean/` via `ParquetInputFormat` (types exacts, projection, clé/valeur logiques inchangées) ; **aucune conversion systématique des 48,7 M de lignes en TSV/CSV/JSONL**. Un éventuel flux texte `features/exchange/` ne serait produit qu'en repli historique si Hadoop Streaming était imposé (escalade académique D-03) ; dans ce cas seulement, les mappers Streaming recevraient le format d'échange défini en Phase 1 et ce contrat serait révisé par décision documentée.

Champs minimaux requis :
- `pickup_datetime` (timestamp naïf conservé, heure locale NYC `America/New_York`, D-06)
- `dropoff_datetime`
- `pickup_location_id` (entier 1..265)
- `dropoff_location_id` (entier 1..265)
- `trip_distance_mi` (double >= 0)
- `duration_minutes` (double >= 0 après règles qualité ; > 0 pour la vitesse)
- `estimated_speed_mph` (double nullable)
- `quality_flags` (liste)
- `is_valid` (bool ; seules les lignes valides entrent dans C)

Les lignes invalides ne sont jamais lues par les jobs analytiques ; elles restent en quarantaine avec motif et provenance (`source_file + source_row_number`, D-14). Les règles D-05/D-06/D-14 sont appliquées en B (production) et non dupliquées dans les mappers, qui vérifient défensivement leur format d'entrée.

## 1. Conventions de clé et de valeur

- Les clés et valeurs logiques ci-dessous restent valables en Java MapReduce (types Hadoop `Text`/`Writable` ou sérialisation documentée) ; les exemples textuels `clé\tvaleur` illustrent le **contrat logique**, pas un format d'échange Streaming imposé.
- Clé composée : champs séparés par `|` dans la représentation logique.
- **D-03** : Job A Demande + Performance séparé, Job B OD séparé ; le préfixe `D|`/`P|`/`O|` peut être conservé pour la lisibilité logique. La variante composite n'est pas retenue (elle ne serait envisagée que si une contrainte académique confirmée l'imposait).
- **D-13** : les sorties analytiques sont structurées et documentées, compatibles avec la validation/publication Python ; JSONL possible pour les agrégats intermédiaires si les contrats existants le prévoient, un document par ligne.
- Les nombres flottants sont sérialisés avec une précision fixe documentée. Les sommes de flottants n'étant pas strictement associatives, une tolérance de réconciliation ou une représentation déterministe est à documenter avant de promettre un déterminisme à l'octet.

## 2. Transformation logique — Demande observée

**Entrée :** un trajet valide.

**Sortie :**
```text
D|<hour_start_iso>|<pickup_location_id>\t{"pickup_count":1}
```
Exemple :
```text
D|2025-01-01T08:00:00|161	{"pickup_count":1}
```

**Règles :**
- `hour_start_iso` = troncature du pickup à l'heure murale locale (`America/New_York`, D-06) ; les deux occurrences de l'heure répétée d'hiver sont fusionnées dans le même bucket mural (limite documentée, aucune reconstruction d'instant UTC exact).
- Une émission par trajet valide.
- Aucun filtrage métier supplémentaire (les flags sont déjà appliqués).
- Opération associative/commutative : combiner possible.

**Sortie après réduction :**
```text
D|2025-01-01T08:00:00|161	{"pickup_count":1234}
```

## 3. Transformation logique — Performance

**Entrée :** un trajet valide.

**Clé :** `P|<hour_start_iso>|<pickup_location_id>`.

**Valeur émise :**
```json
{"trip_count":1,"sum_duration_min":15.0,"sum_distance_mi":3.0,"speed_valid_count":1,"sum_speed_mph":12.0,"flagged_count":0}
```

**Règles :**
- `speed_valid_count=1` et `sum_speed_mph=estimated_speed_mph` seulement si `estimated_speed_mph` est définie (durée > 0 et distance > 0) ; sinon `0` et `0.0`.
- `flagged_count=1` si `quality_flags` non vide, sinon `0`.
- **D-07** : `median_duration_min = null` dans le MVP ; la médiane n'est pas reconstruisible à partir de sommes et effectifs et n'est pas émise par ce contrat additif. Aucune médiane approximative silencieuse.
- **D-03** : la clé est identique à celle de la demande ; les deux transformations sont réalisées dans le **Job A Demande + Performance**, sans changer leur contrat logique.

**Sortie après réduction :**
```json
{
  "trip_count": 1200,
  "sum_duration_min": 18000.0,
  "mean_duration_min": 15.0,
  "sum_distance_mi": 3600.0,
  "mean_distance_mi": 3.0,
  "speed_valid_count": 1150,
  "sum_speed_mph": 13800.0,
  "mean_speed_mph": 12.0,
  "flagged_count": 12
}
```
Si `speed_valid_count=0`, `mean_speed_mph` vaut `null` (pas de division par zéro). Si `trip_count=0`, aucune sortie n'est émise. `mean_*` sont calculées en divisant sommes par comptages, jamais en moyennant des moyennes.

## 4. Transformation logique — Flux OD

**Entrée :** un trajet valide.

**Sortie :**
```text
O|<period_grain>|<period_start_iso>|<origin_id>|<dest_id>\t{"trip_count":1}
```
Exemple (grain `day` retenu par D-07) :
```text
O|day|2025-01-01T00:00:00|161|236	{"trip_count":1}
```

**Règles :**
- **D-07** : période dérivée du pickup, grain `day`, clé `(period_grain, period_start, origin, destination)`.
- Une émission par trajet valide.
- **D-03** : Job B OD séparé du Job A ; clé de cardinalité élevée, partitionnement/skew à mesurer sans figer le nombre de reducers.

**Sortie après réduction :**
```text
O|day|2025-01-01T00:00:00|161|236	{"trip_count":321}
```

## 5. Contrat de la réduction

- Reçoit les paires clé/valeur regroupées par clé (Java MapReduce trie et groupe par clé avant le reducer).
- Agrège toutes les valeurs d'une même clé : somme des compteurs et champs additifs ; calcul des moyennes après agrégation uniquement ; aucune moyenne de moyennes ; gestion des valeurs nulles et groupes vides.
- Émet un document par clé agrégée, au format du contrat de la collection cible (sorties structurées/documentées, JSONL possible, D-13).
- **D-03** : un reducer logique par job (Job A et Job B) ; la variante composite n'est pas retenue.
- Une tâche reducer n'est pas une fonction logique : le nombre de tâches (`mapreduce.job.reduces`) est un paramètre d'exécution non figé a priori ; block size ≠ input splits ≠ nombre de reducers.
- Sortie déterministe : ordre stable, format numérique fixe, pas d'itération sur dictionnaire non ordonné ; tolérance numérique documentée pour les flottants.

## 6. Invariants de réconciliation

Pour un run donné sur les trajets valides, **si toutes les lignes valides sont émises dans chaque traitement sans filtrage supplémentaire** :
- `sum(demand_hourly_zone.pickup_count) = valid_rows` ;
- `sum(performance_hourly_zone.trip_count) = valid_rows` ;
- `sum(od_flows.trip_count) = valid_rows` ;
- pour chaque clé `(hour_start, pickup_location_id)` : `demand.pickup_count == performance.trip_count` ;
- `sum(performance_hourly_zone.flagged_count)` = nombre de trajets valides flaggés (chaque trajet flaggé étant compté une fois par clé).

Si une règle métier explicite conduit à exclure certaines lignes valides d'un traitement (cas exceptionnel, à décider et documenter), l'égalité correspondante n'est plus attendue : le motif et le compteur spécifique doivent être documentés dans le manifest, et la réconciliation adaptée. Les champs requis du schéma canonique (dont `dropoff_location_id`) étant bloquants, un dropoff manquant ne constitue pas une ligne valide.

`raw_rows = valid_rows + rejected_rows` est vérifié séparément au niveau de la qualité, sous les conditions de `docs/04-data-plan-and-contracts.md` §5.

## 7. Tests obligatoires

- Fixtures minimales par transformation (1 ligne, plusieurs lignes même clé, zéro ligne).
- Cas limites : vitesse non calculable, flags vides/non vides, zone 264/265, durée nulle, distance nulle.
- Vérification de forme stricte des sorties (clé, JSON parseable, champs/types).
- Test de déterminisme : deux exécutions sur la même entrée produisent des sorties identiques (ou dans la tolérance numérique documentée).
- Tests de lecture Parquet Java : projection, types exacts (timestamps microsecondes, doubles), zéro ligne invalide lue depuis `clean/`.
- Seulement en repli Streaming (non retenu par D-13) : test de conversion Parquet → échange (types, échappement, comptage `exchange_rows`, zéro ligne invalide dans le flux).
