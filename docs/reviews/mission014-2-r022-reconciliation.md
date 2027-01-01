# Mission 014.2 — Lot C : réconciliation R-022 (heures non observées)

**Date :** 2027-01-01  
**Base de départ :** `main` HEAD `993985a`  
**Nature :** audit des contrats, du code, des données et des preuves existantes ; aucune modification de modèle, de données ni de contrat API.  
**Preuves consultées :** `reports/evidence/mission014/phase-a-audit.json`, `reports/evidence/mission014/forecast-evaluation.json`, `reports/evidence/mission014-1/forecast-rolling-origin.json`, code `src/forecasting/`, `src/services/`, `src/schemas/`, `frontend/src/`.

---

## 1. Audit de la sémantique

### 1.1 Construction de `demand_hourly_zone`

- Agrégation Java MapReduce Job A au grain heure × zone de pickup : seules les lignes valides produites par le pipeline sont comptées. Un groupe sans trajet n'émet **aucun document** (contrat mapper/reducer : `trip_count=0` ⇒ aucune sortie).
- La collection `demand_hourly_zone` ne contient donc que des heures **observées avec au moins un pickup**. Dans le run de production (`yellow_2025_v001`, `run_20261229T1842Z_m009_c`) : 1 430 167 documents observés, 0 cellule observée à zéro pickup, minimum observé = 1 ; 864 691 cellules attendues (2 294 858 − 1 430 167) sont **absentes** de la collection (couverture 62,32 %). Sur les cibles rolling-origin : 36,33 % de cellules non observées.
- Un document absent n'est **pas** un document à zéro : l'absence peut signifier « aucun pickup » ou « donnée absente » ; la source ne permet pas de les distinguer. C'est l'incertitude structurelle retenue.

### 1.2 Features et modèle (`src/forecasting/series.py`, `evaluation.py`)

- `build_series` initialise la matrice à `NaN` (`np.nan`) et ne remplit que les cellules documentées ; doublons, zones/heures invalides et comptages négatifs/non finis lèvent une erreur.
- `lagged_values` et `lag_source_indices` laissent `NaN` lorsque la source est absente.
- `partition_data` construit le masque commun cible observée + lags t-24 h/t-168 h observés ; les cellules non observées sont exclues des métriques.
- `fit_seasonal_profile` : les sommes utilisent un remplissage à 0 **uniquement pour les accumulateurs**, mais les dénominateurs comptent les cellules **observées** (`observed.sum()`) ; une cellule absente n'entre ni dans la somme ni dans le compteur, elle n'est donc jamais une observation zéro. `predict_candidate` produit une prédiction finie pour toutes les cellules cibles, ce qui est une **prédiction** (pas une observation) et documenté comme tel.
- La publication (`publish.py`) écrit `predicted_pickups` par zone × heure cible (≥ 0, 3 décimales), sans champ d'observation confondu.

### 1.3 API (`src/services/analytics_service.py`, `src/schemas/api.py`)

- `GET /demand` retourne uniquement les documents `demand_hourly_zone` existants : une heure absente n'apparaît pas dans `data`, jamais sous forme de `pickup_count = 0`. Les lignes sont validées par `DemandHourlyRow` (`pickup_count` entier).
- `GET /forecast` retourne `ForecastRow` avec `predicted_pickups` uniquement, séparé de la demande observée ; `meta.warnings` contient la mention historique 2025≠2026 et l'avertissement « demande observée ». Aucun `0` n'est inventé pour une observation manquante.
- `pickup_count`/`predicted_pickups` ne peuvent pas être `null` dans les schémas de réponse ; l'absence d'observation est une **absence de ligne** ou un `null` côté jointure UI, jamais un zéro silencieux.
- `meta.warnings` ne porte pas de champ de couverture dédié dans le schéma API ; la couverture est calculée côté UI à partir des lignes de prévision et des lignes observées retournées.

### 1.4 Vue Forecast (`frontend/src/utils/forecast.ts`, `ForecastPage.tsx`)

- `buildForecastSeries` joint les 24 lignes de prévision avec les lignes `demand` : une heure observée absente reçoit `observed: null` et `error: null` (jamais 0).
- Le tableau affiche « Aucune observation » pour `observed === null` ; l'erreur affiche « — ».
- Le graphique Recharts de la demande observée utilise `connectNulls={false}` : les trous ne sont pas reliés et aucune valeur n'est interpolée à zéro.
- Les KPI affichent `observedHours` et `missingObservedHours` dans l'indice de la MAE rétrospective (heures sans observation exclues), ainsi qu'un message explicite quand aucune demande observée n'est retournée pour la journée/zone.
- La prévision (`predicted`) est tracée séparément de l'observation (`observed`, ligne pointillée) ; les tests `forecast-null-observation-not-assimilated-to-zero`, `forecast-missing-observed-comparison` et les tests Vitest (`forecast.test.ts`, `app.integration.test.tsx`) couvrent ces cas.
- **Contrat à rendre explicite :** cette sémantique était présente dans le code/tests et partiellement dans `docs/06` §4, mais pas formulée comme clause contractuelle dédiée dans `specs/001-core-analytics/contracts/api.md`. La Mission 014.2 ajoute cette clause documentaire, sans changer le contrat de réponse.

---

## 2. Vérification des contrats C2

| Exigence | État constaté | Preuve |
|---|---|---|
| Une heure absente n'est jamais silencieusement transformée en zéro | **Respecté** : `NaN` dans les séries, ligne omise par l'API `demand`, `observed: null` dans l'UI ; seule la prédiction produit une valeur pour les cellules non observées, ce qui est son rôle | `series.py`, `evaluation.py`, `analytics_service.py`, `forecast.ts` |
| Une valeur `null` n'est pas interprétée comme une observation nulle | **Respecté** : `null` d'observation → « Aucune observation »/`connectNulls=false` ; `pickup_count`/`predicted_pickups` typés non nuls dans l'API ; tests dédiés | `ForecastPage.tsx`, `forecast.test.ts`, `app.integration.test.tsx` |
| Indicateurs de couverture explicites | **Partiellement explicite** : `observedHours`/`missingObservedHours` et message de comparaison vide dans l'UI ; pas de champ de couverture dans l'enveloppe API (aucun changement de contrat API autorisé dans cette mission) | `ForecastPage.tsx` l. 233–243, 313–321 |
| Graphiques distinguent observations absentes et valeurs nulles | **Respecté** : deux séries séparées, trous non connectés (`connectNulls=false`), tableau « Aucune observation » | `ForecastPage.tsx`, `forecast.ts` |
| Prédictions séparées des observations | **Respecté** : `predicted_pickups` séparé de `demand` (jointe côté client), mention 2025≠2026 dans `meta.warnings` et UI | `publish.py`, `ForecastRow`, `ForecastPage.tsx` |

Aucun défaut de code n'a été identifié nécessitant une correction dans cette mission. Les tests existants couvrent la non-assimilation à zéro.

---

## 3. C3 — Décision de registre

**Le problème de contrat est résolu** (sémantique explicite dans les séries, l'API et l'UI ; les tests et l'E2E le vérifient). **L'incertitude structurelle demeure** : la source `demand_hourly_zone` ne contient aucune cellule à 0 pickup, donc une cellule absente ne peut pas être qualifiée avec certitude de « zéro demande » ou de « donnée manquante ». Cette incertitude ne peut pas être éliminée sans données de comptage explicites (par ex. compteurs horaires exhaustifs incluant les zéros) ou une source opérationnelle. Elle est donc **acceptée et encadrée**, pas présentée comme résolue.

| ID | Ancien statut | Nouveau statut | Justification | Preuve | Condition de réexamen |
|---|---|---|---|---|---|
| R-022 | `CLOSED` (014.1, diagnostic seul) | **ACCEPTED** | Sémantique des cellules absentes auditée et explicite : absence ≠ zéro dans les séries/API/UI, prédictions séparées, couverture affichée (`observedHours`/`missingObservedHours`), graphique avec `connectNulls=false`, tests/E2E dédiés. Limite structurelle conservée : aucune cellule source à 0 pickup (min 1), 36,33 % de cellules cibles non observées, impossible de distinguer zéro réel et donnée manquante ; biais sur faibles volumes documenté (précaution d'usage dans `docs/10` §3) | `phase-a-audit.json` (0 cellule zéro, 1 430 167 observées / 2 294 858 attendues) ; `forecast-rolling-origin.json` (`diagnostics_low_volume`) ; `forecast.test.ts`, `app.integration.test.tsx`, E2E `forecast-null-observation-not-assimilated-to-zero` ; clause ajoutée `docs/06` §4 et `specs/.../contracts/api.md` | Si une source publie exhaustivement les heures à 0 pickup (ou compteurs de couverture), reclasser la sémantique et réévaluer le biais du modèle |

**Aucune donnée métier supprimée ou modifiée ; aucun modèle changé ; aucune prévision republiée.** La limite de qualité du modèle sur les faibles volumes reste suivie par R-021/R-023 et les précautions d'usage de `docs/10`.
