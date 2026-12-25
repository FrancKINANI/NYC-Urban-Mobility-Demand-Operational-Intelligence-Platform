# Contrats des transformations logiques et de la réduction — Hadoop Streaming

**Statut :** proposé. Le format d'échange exact (JSON Lines, TSV ou hybride) reste à trancher (D-13) ; l'architecture des jobs (jobs séparés, composite à clés préfixées, etc.) et le langage des traitements (Hadoop Streaming Python vs Java MapReduce natif) restent à trancher (D-03). La Mission 002 (2026-12-25) a validé un PoC Java MapReduce natif lisant directement Parquet sur YARN/Hadoop 3.5.0 et mesuré la conversion sur 100 000 lignes (TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet ; TSV recommandé si Streaming) ; aucune décision n'est actée. **Aucun nombre de mappers, de classes mapper, de jobs ou de tâches reducer n'est imposé par ce contrat.** La Mission 003 (2026-12-25, `docs/14-analytical-pipeline-architecture.md`) propose l'architecture complète A–F, le format de sortie JSONL des agrégats (§4.C.3, §8.3) et la séparation B/C ; ces éléments restent des recommandations soumises à validation, sans modifier les contrats logiques ci-dessous.

## 0. Entrée : format d'échange texte, pas Parquet (si Hadoop Streaming est retenu)

Les sources sont Parquet ; Hadoop Streaming standard lit des lignes texte. Si Streaming est retenu, les mappers reçoivent le **flux d'échange** produit par conversion explicite (`features/exchange/`), jamais les fichiers Parquet directement. Chaque ligne représente un trajet canonique **valide** (`is_valid=true`) au format texte défini en Phase 1 (D-13). Si l'Option A Java MapReduce native est retenue, les mappers Java recevraient les trajets valides directement depuis Parquet via `ParquetInputFormat` (types exacts, projection, clé/valeur logiques inchangées) ; ce contrat devra être révisé en conséquence après validation humaine.

Champs minimaux requis :
- `pickup_datetime` (timestamp ISO, heure locale NYC sous réserve D-06)
- `dropoff_datetime`
- `pickup_location_id` (entier 1..265)
- `dropoff_location_id` (entier 1..265)
- `trip_distance_mi` (double >= 0)
- `duration_minutes` (double >= 0 après règles qualité ; > 0 pour la vitesse)
- `estimated_speed_mph` (double nullable)
- `quality_flags` (liste)
- `is_valid` (bool ; seules les lignes valides sont envoyées)

Les lignes invalides ne sont jamais envoyées aux mappers ; elles restent en quarantaine avec motif et provenance.

## 1. Conventions de clé et de valeur

- Séparateur clé/valeur Hadoop Streaming : tabulation (`\t`).
- Clé composée : champs séparés par `|`.
- Préfixe de namespace si un job composite est retenu : `D|` (Demande), `P|` (Performance), `O|` (OD). En jobs séparés, le préfixe peut être conservé pour la lisibilité ; le contrat logique reste le même.
- Valeur : objet JSON compact sur une ligne ou TSV documenté — choix D-13. Les exemples utilisent JSON.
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
- `hour_start_iso` = troncature du pickup à l'heure (fuseau/politique D-06).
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
- `median_duration_min` n'est **pas** émis par ce contrat additif : la médiane n'est pas reconstruisible à partir de sommes et effectifs. Une méthode exacte séparée ou une omission explicite est requise (D-07). Ne jamais émettre une médiane approximative sans la déclarer.
- La clé est identique à celle de la demande : les deux transformations peuvent être réalisées dans un même job ou séparément (D-03), sans changer leur contrat logique.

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
Exemple (grain `day` proposé, D-07) :
```text
O|day|2025-01-01T00:00:00|161|236	{"trip_count":1}
```

**Règles :**
- Période dérivée du pickup (ou du dropoff si décision explicite contraire — par défaut pickup).
- Une émission par trajet valide.
- Clé de cardinalité élevée et différente des clés horaires par zone : ne pas supposer qu'elle doit partager le même job sans analyse de partitionnement/skew (D-03).

**Sortie après réduction :**
```text
O|day|2025-01-01T00:00:00|161|236	{"trip_count":321}
```

## 5. Contrat de la réduction

- Reçoit les paires `clé\tvaleur` triées par clé (comportement Hadoop Streaming).
- Agrège toutes les valeurs d'une même clé : somme des compteurs et champs additifs ; calcul des moyennes après agrégation uniquement ; aucune moyenne de moyennes ; gestion des valeurs nulles et groupes vides.
- Émet une ligne par clé agrégée, au format du contrat de la collection cible.
- En mode composite (D-03), dispatch sur le préfixe de clé (`D|`, `P|`, `O|`) ; en jobs séparés, un reducer logique par job.
- Une tâche reducer n'est pas une fonction logique : le nombre de tâches (`mapreduce.job.reduces`) est un paramètre d'exécution.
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
- Test de conversion Parquet → échange : types, échappement, comptage `exchange_rows`, zéro ligne invalide dans le flux.
