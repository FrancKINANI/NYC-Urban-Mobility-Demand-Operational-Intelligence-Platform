# Contrats Mapper / Reducer — Hadoop Streaming

**Statut :** proposé. Le format d'échange exact (JSON Lines vs TSV) reste à trancher (D-13) ; le mode d'orchestration (jobs chaînés vs job composite) reste à trancher (D-03).

## 1. Format d'entrée commun

Chaque ligne d'entrée représente un trajet canonique **valide** (`is_valid=true`) au format texte défini en Phase 1 (JSON Lines proposé, TSV en alternative). Champs minimaux requis :

- `pickup_datetime` (timestamp ISO, heure locale NYC sous réserve D-06)
- `dropoff_datetime`
- `pickup_location_id` (entier 1..265)
- `dropoff_location_id` (entier 1..265)
- `trip_distance_mi` (double >= 0)
- `duration_minutes` (double > 0 après règles qualité)
- `estimated_speed_mph` (double nullable)
- `quality_flags` (liste)
- `is_valid` (bool)

Les lignes invalides ne doivent jamais être envoyées aux mappers ; elles sont en quarantaine.

## 2. Conventions de clé et de valeur

- Séparateur clé/valeur Hadoop Streaming : tabulation (`\t`).
- Clé composée : champs séparés par `|`.
- Préfixe de namespace utilisé pour le mode composite : `D|` (Demand), `P|` (Performance), `O|` (OD). En mode jobs chaînés, le préfixe peut être conservé pour la lisibilité, mais le contrat logique reste le même.
- Valeur : JSON objet compact (une ligne, sans saut de ligne) ou TSV documenté — choix D-13. Les exemples ci-dessous utilisent JSON.
- Les nombres flottants sont sérialisés avec une précision fixe documentée pour garantir le déterminisme.

## 3. Mapper 1 — Demand

**Entrée :** un trajet valide.

**Sortie (proposée) :**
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
- Aucun filtrage métier supplémentaire dans le mapper (les flags sont déjà appliqués).

**Sortie reducer attendue :**
```text
D|2025-01-01T08:00:00|161	{"pickup_count":1234}
```

## 4. Mapper 2 — Performance

**Entrée :** un trajet valide.

**Sortie (proposée) :**
```json
{"trip_count":1,"sum_duration_min":15.0,"sum_distance_mi":3.0,"speed_valid_count":1,"sum_speed_mph":12.0,"flagged_count":0}
```
Clé :
```text
P|<hour_start_iso>|<pickup_location_id>
```

**Règles :**
- `speed_valid_count=1` et `sum_speed_mph=estimated_speed_mph` seulement si `estimated_speed_mph` est définie (durée > 0 et distance > 0) ; sinon `0` et `0.0`.
- `flagged_count=1` si `quality_flags` non vide, sinon `0`.
- `median_duration_min` n'est pas émis par ce contrat additif ; une stratégie exacte séparée ou une omission explicite est requise (D-07). Ne jamais émettre une médiane approximative sans la déclarer.

**Sortie reducer attendue :**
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
Si `speed_valid_count=0`, `mean_speed_mph` vaut `null` (pas de division par zéro). Si `trip_count=0`, aucune sortie n'est émise.

## 5. Mapper 3 — OD

**Entrée :** un trajet valide.

**Sortie (proposée) :**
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

**Sortie reducer attendue :**
```text
O|day|2025-01-01T00:00:00|161|236	{"trip_count":321}
```

## 6. Contrat du reducer

- Reçoit les paires `clé\tvaleur` triées par clé (comportement Hadoop Streaming).
- Agrège toutes les valeurs d'une même clé :
  - somme des compteurs et des champs additifs ;
  - calcul des moyennes uniquement après agrégation ;
  - aucun usage de moyenne de moyennes ;
  - gestion des valeurs nulles et des groupes vides.
- Émet une ligne par clé agrégée, au format contrat de la collection cible.
- En mode composite (D-03), dispatch sur le préfixe de clé (`D|`, `P|`, `O|`) vers le handler correspondant ; en mode jobs chaînés, un reducer par job.
- Sortie strictement déterministe : ordre stable, format numérique fixe, pas d'itération sur dictionnaire non ordonné.

## 7. Invariants de réconciliation

Pour un run donné sur les trajets valides :
- `sum(demand_hourly_zone.pickup_count)` = nombre de trajets valides ;
- `sum(performance_hourly_zone.trip_count)` = nombre de trajets valides ;
- `sum(od_flows.trip_count)` = nombre de trajets valides ;
- pour chaque clé `(hour_start, pickup_location_id)` : `demand.pickup_count == performance.trip_count` ;
- `sum(performance_hourly_zone.flagged_count)` <= nombre de trajets valides flaggés émis (égalité si un trajet flaggé est compté une fois par clé).

## 8. Tests obligatoires

- Fixtures minimales par mapper (1 ligne, plusieurs lignes même clé, zéro ligne).
- Cas limites : vitesse non calculable, flags vides/non vides, zone 264/265.
- Vérification de forme stricte des sorties (clé, JSON parseable, champs/types).
- Test de déterminisme : deux exécutions sur la même entrée produisent des sorties identiques à l'octet près (ou selon normalisation documentée).
