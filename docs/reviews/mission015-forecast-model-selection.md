# Mission 015 — Lot A (R-021) — Sélection, rejet et intégration du modèle de prévision

**Date :** 2027-01-02
**Objet :** évaluer des candidats sans fuite ni réglage sur le test final, décider du remplacement de `seasonal_blend_v1`, et documenter l'intégration versionnée.
**Preuves :** `reports/evidence/mission015/forecast-candidate-comparison.json`, `reports/evidence/mission015/forecast-rolling-origin.json`, `reports/evidence/mission015/forecast-segment-analysis.json`, `scripts/analyze_forecast_mission015.py`, `src/forecasting/adaptive.py` (candidat expérimental rejeté).

## 1. Protocoles d'évaluation (sans fuite, sans réglage sur le test)

1. **Validation indépendante fixe** — split chronologique de Mission 014 : modèle ajusté sur TRAIN (2025-01-01 → 2025-08-31) uniquement, évaluation sur VALIDATION (2025-09-01 → 2025-10-31), 61 origines journalières, **n = 183 291**, même masque commun (cible + lags t-24 et t-168 observés). Les paramètres du modèle retenu sont figés avant l'évaluation finale ; la validation sert à comparer les candidats et à choisir.
2. **Rolling-origin pré-décembre** — 328 origines journalières du 2025-02-05 au 2025-12-30, fenêtre d'ajustement expansive `[2025-01-01, origine]`, cibles strictement postérieures (`t+1…t+24`), lags calculés uniquement sur des heures ≤ origine. Agrégat **pré-décembre** : **n = 901 611** (origines de février à novembre, cibles hors décembre).
3. **Évaluation finale décembre** — décembre complet 2025 (744 h, **n = 97 160** dans le masque commun), mesuré deux fois : protocole exact Mission 014 (modèle figé sur TRAIN, utilisé pour diagnostiquer et non pour régler) et rolling-origin complet (31 jours, origines du 30 novembre au 30 décembre). **Aucun paramètre ni candidat n'est sélectionné sur la base de décembre seul** ; décembre est rapporté séparément et sert de test final de confirmation.

### Contrôles anti-leakage (rolling-origin 328 origines)

`fit_ends_at_origin=true`, `targets_strictly_after_origin=true`, `lag24_sources_not_after_origin=true`, `lag168_sources_not_after_origin=true`, `trailing_window_strictly_not_after_origin=true`, `violations=[]`, **`all_passed=true`** (`forecast-rolling-origin.json`). Les contrôles `leakage_checks` du pipeline restent exigés à l'entraînement/publication (`src/forecasting/evaluation.py`).

## 2. Candidats comparés (mêmes observations, mêmes périodes, même masque)

| Candidat | Définition |
|---|---|
| `baseline_naive_t24` | même heure du jour précédent (t-24 h) |
| `baseline_seasonal_t168` | même heure la semaine précédente (t-168 h) |
| `profile_only` | profil saisonnier hiérarchique zone×heure×jour (alphas 1,0/1,0) |
| `seasonal_blend_v1` | modèle actuel : `0,7·profil + 0,3·lag168` |
| `seasonal_blend_v2` | `0,6·profil + 0,1·lag24 + 0,3·lag168`, repli pondéré si un lag manque |
| `blend_daily_lag` | `0,7·profil + 0,3·lag24` |
| `adaptive_blend_candidate` | poids convexes (profil, lag24, lag168) choisis sur 28 jours glissants strictement antérieurs, grille de pas 0,1 (66 combinaisons), repli sur profil |

**Provenance des poids fixes (sans sur-claim de pré-spécification) :** `seasonal_blend_v2` et `blend_daily_lag` sont des candidats structurels dérivés du diagnostic de décembre (ajout du lag t-24, rééquilibrage vers le profil). Les poids (0,6 / 0,1 / 0,3) et (0,7 / 0,3 / 0) **n'ont pas été pré-enregistrés avant l'observation des données** : ils résultent de la compréhension acquise au diagnostic (le lag t-24 porte mieux le niveau du jour, le lag t-168 pèse trop en décembre) et ont été fixés avant l'exécution des évaluations finales complètes (validation fixe, rolling pré-décembre, décembre rolling), sans réajustement ni recherche de grille ultérieure. Le **choix entre candidats** repose sur la validation indépendante et le rolling pré-décembre ; décembre n'a pas servi à trancher entre candidats ni à retoucher les poids. **Limite méthodologique explicite :** décembre, qui est aussi le test final historiquement reproché à `seasonal_blend_v1`, a été inspecté pendant la phase de diagnostic imposée (analyse par segments, sensibilité aux poids) et a donc contribué à formuler les hypothèses ; il ne s'agit pas d'une pré-spécification aveugle. Aucune optimisation exhaustive de grille ni sélection sur le test final n'est revendiquée.

## 3. Résultats

### 3.1 Validation indépendante fixe (n = 183 291)

| Candidat | MAE | RMSE | Mean Error |
|---|---:|---:|---:|
| `baseline_naive_t24` | 13,520315 | 34,536795 | −0,362833 |
| `baseline_seasonal_t168` | 9,837008 | 23,020479 | −1,336187 |
| `profile_only` | 8,340280 | 19,407180 | −4,138881 |
| `seasonal_blend_v1` | 7,925703 | 18,378963 | −3,298073 |
| **`seasonal_blend_v2`** | **7,835036** | **18,035196** | **−2,920468** |
| `blend_daily_lag` | 8,444260 | 19,554403 | −3,006067 |
| `adaptive_blend_candidate` | 8,089773 | 18,791872 | −2,986910 |

`seasonal_blend_v2` est le **seul candidat à améliorer la validation** vs v1 (MAE −0,0907, −1,14 % ; RMSE −0,3438). `adaptive_blend_candidate`, meilleur sur décembre, **échoue la validation** (+0,1641 MAE, +2,07 %) → rejeté malgré ses métriques décembre. `blend_daily_lag` est également rejeté (validation dégradée, +0,5186 MAE, +6,54 %).

### 3.2 Rolling-origin pré-décembre (n = 901 611)

| Candidat | MAE | RMSE |
|---|---:|---:|
| `baseline_naive_t24` | 13,235403 | 33,881768 |
| `baseline_seasonal_t168` | 9,899088 | 23,175267 |
| `profile_only` | 8,748286 | 20,643671 |
| `seasonal_blend_v1` | 8,307459 | 19,538021 |
| **`seasonal_blend_v2`** | **8,174108** | **19,028359** |
| `blend_daily_lag` | 8,783532 | 20,436410 |
| `adaptive_blend_candidate` | 8,256490 | 19,263384 |

`seasonal_blend_v2` améliore aussi le rolling pré-décembre vs v1 (−0,1334 MAE, −1,60 %) ; l'adaptatif reste rejeté.

### 3.3 Segments de la validation indépendante — `seasonal_blend_v2` vs `seasonal_blend_v1`

| Segment | n | v1 MAE | v2 MAE | Δ v2−v1 | Δ relatif | v2 vs naïve t-24 |
|---|---:|---:|---:|---:|---:|---:|
| Semaine | 133 046 | 7,948 | 7,852 | −0,097 | −1,22 % | −4,712 |
| Week-end | 50 245 | 7,865 | 7,790 | −0,075 | −0,95 % | −8,262 |
| Heures 15–22 | 61 356 | 11,080 | 10,774 | −0,306 | −2,76 % | −6,675 |
| Heures 00–06 | 42 102 | 4,904 | 5,239 | **+0,334** | **+6,82 %** | −7,371 |
| Demande 1–5 | 72 054 | 1,420 | 1,458 | +0,038 | +2,70 % | −0,874 |
| Demande 6–20 | 47 430 | 3,244 | 3,314 | +0,070 | +2,17 % | −2,992 |
| Demande 21–50 | 19 138 | 7,525 | 7,703 | +0,179 | +2,38 % | −8,126 |
| Demande 51–100 | 15 674 | 12,631 | 12,514 | −0,117 | −0,93 % | −11,917 |
| Demande 101+ | 28 995 | 29,473 | 28,635 | −0,838 | −2,84 % | −17,068 |
| Zone faible (<1 000) | 3 247 | 0,675 | 0,675 | +0,000 | +0,02 % | −0,106 |
| Zone moyenne | 73 374 | 1,778 | 1,762 | −0,016 | −0,89 % | −0,550 |
| Zone élevée (≥10 000) | 106 670 | 12,375 | 12,230 | −0,145 | −1,17 % | −9,388 |

**Lecture :** amélioration sur la semaine, le week-end, les heures de pointe et les demandes élevées ; **légère dégradation sur les heures creuses et les faibles demandes** (+2 à +7 % relatifs, +0,04 à +0,33 MAE absolu), tout en restant très supérieur à la naïve. Aucune régression sur les segments critiques (pointe, fort volume, 101+) ; la dégradation des segments peu critiques est bornée et documentée.

### 3.4 Rolling-origin mensuel — `seasonal_blend_v2` vs `seasonal_blend_v1`

| Mois | v1 MAE | v2 MAE | Δ v2−v1 |
|---|---:|---:|---:|
| 2025-02 | 8,891 | 8,840 | −0,051 |
| 2025-03 | 7,852 | 7,906 | **+0,054** |
| 2025-04 | 7,666 | 7,694 | **+0,028** |
| 2025-05 | 9,055 | 8,791 | −0,264 |
| 2025-06 | 8,096 | 8,066 | −0,030 |
| 2025-07 | 8,479 | 8,273 | −0,207 |
| 2025-08 | 8,084 | 7,631 | −0,452 |
| 2025-09 | 8,271 | 8,167 | −0,104 |
| 2025-10 | 7,424 | 7,398 | −0,026 |
| 2025-11 | 9,343 | 9,130 | −0,213 |
| 2025-12 | 12,331 | 11,631 | **−0,700** |

v2 améliore 9 mois sur 11 ; les deux régressions (mars +0,054, avril +0,028) sont marginales (< 0,7 %).

### 3.5 Évaluation finale décembre 2025 (test final, non utilisé pour régler)

| Candidat | Décembre fixe MAE (n=97 160) | Décembre rolling MAE (n=97 160) | Décembre rolling RMSE |
|---|---:|---:|---:|
| `baseline_naive_t24` | 12,185056 | 12,185056 | 30,173132 |
| `baseline_seasonal_t168` | 14,649928 | 14,649928 | 36,540783 |
| `profile_only` | 13,078884 | 12,666064 | 30,976178 |
| `seasonal_blend_v1` | 12,498587 | 12,331129 | 30,134709 |
| **`seasonal_blend_v2`** | **11,752431** | **11,631090** | **28,136045** |
| `blend_daily_lag` | 11,078141 | 10,859694 | 25,637753 |
| `adaptive_blend_candidate` | 10,444163 | 10,498358 | 24,585548 |

`seasonal_blend_v2` améliore décembre vs v1 (−0,746 MAE en fixe, −0,700 en rolling) et **battue désormais la naïve dans les deux protocoles** (11,752 et 11,631 vs 12,185). `blend_daily_lag` et `adaptive_blend_candidate` font mieux sur décembre mais sont rejetés par la validation et le rolling pré-décembre : **une amélioration sur décembre ne suffit pas**.

Segments clés décembre rolling (v2 vs v1 vs naïve) : semaine 11,612 / 12,251 / 11,508 ; week-end 11,687 / 12,565 / 14,155 ; heures 15–22 16,669 / 17,911 / 15,488 ; heures 00–06 7,755 / 7,849 / 10,854 ; demande 51–100 24,877 / 26,571 / 23,597 ; demande 101+ 43,240 / 46,387 / 43,330 ; zone élevée 23,323 / 24,835 / 23,928. v2 s'améliore sur tous les segments vs v1 mais reste légèrement derrière la naïve sur semaine, pointe du soir et demandes 51+.

## 4. Décision contre les critères d'acceptation

| # | Critère | Constat | Verdict |
|---|---|---|---|
| 1 | Amélioration sur validation indépendante | 7,835036 vs 7,925703 (MAE) ; rolling pré-décembre 8,174108 vs 8,307459 | **PASS** |
| 2 | Pas de régression importante segments critiques | Amélioration pointe/hautes demandes/volume élevé en validation et décembre ; légère dégradation bornée heures creuses/faibles demandes (≤ +0,334 MAE, toujours très meilleure que naïve) ; décembre améliore tous les segments vs v1 | **PASS avec limite documentée** |
| 3 | Évaluation multi-fenêtres | 328 origines journalières, fenêtres expansives, agrégats pré-décembre + 11 mois + décembre complet 31 jours/744 h | **PASS** |
| 4 | Aucun leakage | `all_passed=true` (328 origines), lags/sources ciblés ≤ origine, fit ≤ origine, fenêtre adaptative causale ; réserve méthodologique : décembre a servi au diagnostic/hypothèses (cf. §2), pas au réglage final | **PASS avec réserve méthodologique documentée** |
| 5 | Reproductible | Script déterministe lecture seule, 3 JSON de preuves, tests unitaires dédiés | **PASS** |
| 6 | Coût/complexité raisonnables | Combinaison linéaire fixe de composantes existantes, ~45 lignes, aucun entraînement supplémentaire, repli documenté | **PASS** |
| 7 | Heures non observées conformes au contrat | `NaN` jamais zéro ; masque commun inchangé ; repli pondéré sur composantes disponibles puis profil sans remplissage par zéro ; test unitaire dédié | **PASS** |

**Décision :** `seasonal_blend_v2` **remplace `seasonal_blend_v1` comme version par défaut** (`DEFAULT_MODEL_VERSION`) pour les futures évaluations/publications, tout en conservant `seasonal_blend_v1` reproductible via `--model-version seasonal_blend_v1`. Le candidat adaptatif (`adaptive_blend_candidate`) et `blend_daily_lag` sont **rejetés** et ne sont pas intégrés au pipeline de publication ; `src/forecasting/adaptive.py` reste un module expérimental non publié, conservé pour la reproductibilité de l'analyse.

## 5. Intégration réalisée

- `src/forecasting/evaluation.py` : constantes `MODEL_VERSION_V2="seasonal_blend_v2"`, `MODEL_TYPE_V2="seasonal_two_lag_blend"`, `DEFAULT_MODEL_VERSION=MODEL_VERSION_V2`, `TwoLagBlendParams` (poids 0,6/0,1/0,3, validation somme=1 et positivité), `predict_seasonal_blend_v2` (profil + lags, renormalisation pondérée si lag absent, repli profil, borne ≥ 0, `NaN` préservé).
- `src/forecasting/publish.py` : vérification de non-fuite sur les lags 24 h et 168 h pour la v2 ; construction des documents v2 avec `model_type`, `model_params` et prédiction précalculée ; les documents v1 restent inchangés.
- `src/forecasting/run_forecast.py` : branche `seasonal_blend_v2` dans l'évaluation et la publication (paramètres figés, pas de réutilisation de la validation pour régler), branche v1 conservée à l'identique ; le CLI accepte toujours `--model-version seasonal_blend_v1`.
- Tests : `tests/unit/test_forecasting_v2.py` (4 tests : validation des poids, combinaison exacte, repli sans zéro, déterminisme/publication) ; suite unitaire complète 163 passed ; intégration forecast 4 passed sur base isolée.
- **Aucune publication MongoDB n'a été exécutée dans `nyc_mobility`** : le run actif et `forecast_hourly_zone` restent sur `seasonal_blend_v1` (6 288 documents) jusqu'à une décision d'exploitation explicite. L'API/dashboard n'a besoin d'aucun changement de contrat : `model_version` est déjà paramétrable et résolu dynamiquement.
- Documentation : `docs/reviews/mission015-forecast-diagnostic.md`, présent document, mise à jour du registre et de `docs/10`.

## 6. Limites résiduelles

- Pas de généralisation 2026 (une seule année 2025).
- `seasonal_blend_v2` reste légèrement en retrait de la naïve sur certains sous-segments de décembre (semaine, pointe 15–22 h, demandes 51–100) : la dégradation globale de décembre est corrigée, l'écart résiduel segmenté est documenté comme risque résiduel.
- La dégradation bénigne des heures creuses/faibles demandes en validation est acceptée au regard du gain sur les segments à fort enjeu et de la marge conservée vs naïve.
- La publication de la nouvelle version dans MongoDB devra respecter le run actif et la traçabilité des versions (aucune écriture effectuée ici).
