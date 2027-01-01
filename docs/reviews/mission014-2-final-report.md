# Rapport final — Mission 014.2 : réconciliation des preuves et correction de dette technique

**Date :** 2027-01-01  
**Base :** `main`, HEAD `993985a` (aucun commit ni push effectué)  
**Périmètre :** lots A à D — R-015 (MongoDB/HDFS), R-021 (décembre), R-022 (heures non observées), documentation Docker ; mise à jour du registre et de `docs/10-open-decisions-and-risks.md`.  
**Verdict : GO WITH RESERVATIONS** (justification en section 11).

---

## 1. Résumé exécutif

La Mission 014.2 ne développe aucune fonctionnalité métier et ne modifie ni le modèle `seasonal_blend_v1`, ni les données, ni les prévisions publiées. Elle rétablit la correspondance entre affirmations et preuves :

1. **R-015 décomposée** en **R-015a MongoDB `CLOSED`** (preuves existantes suffisantes, non rejouées) et **R-015b HDFS `OPEN`** (la restauration de volumes HDFS n'a jamais été démontrée ; seule une sauvegarde `tar` en lecture seule du NameNode existe).
2. **R-021 remise `OPEN`** : la reproduction exacte du split TEST de décembre (mois complet, 744 h, même masque commun n=97 160) redonne les métriques historiques à l'identique (`all_metrics_match_original=true`) : `seasonal_blend_v1` MAE **12,498587** contre baseline naïve t-24 **12,185056**. La clôture 014.1 s'appuyait sur 2 fenêtres rolling-origin de décembre (3 et 13 décembre seulement), non comparables au mois complet.
3. **R-022 reclassée `ACCEPTED`** : la sémantique des heures absentes est auditée et rendue explicite dans les séries, l'API et l'UI (absence ≠ zéro, `null` d'observation, `connectNulls=false`, prédictions séparées, couverture affichée, tests/E2E) ; l'incertitude structurelle demeure (0 cellule source à 0 pickup, minimum 1 ; 36,33 % de cellules cibles non observées), elle est acceptée et encadrée.
4. **Documentation Docker réconciliée** : suppression des affirmations « dashboard/prévision non implémentés », distinction image API non fournie vs application API lancée hors Docker, 6 collections avec `forecast_hourly_zone`, distinction R-015a/R-015b conservée partout.

**Registre consolidé après Mission 014.2 : 37 réserves courantes — 20 `CLOSED`, 10 `ACCEPTED`, 5 `DEFERRED`, 2 `OPEN`** (R-015b et R-021). Aucune autre réserve n'a changé de statut.

---

## 2. Résultats du lot A — R-015

Rapport détaillé : [`mission014-2-r015-reconciliation.md`](mission014-2-r015-reconciliation.md).

**R-015a MongoDB — `CLOSED` conservé.** Preuve unique `reports/evidence/mission014-1/reliability-scenarios.json` (scénario `R-015/R-016`, PASS) : archive `132 011 982` octets (125,9 Mo) créée en `23,803 s`, restaurée en `133,122 s` dans `nyc_mobility_restore_test_00f0d593`, 6 collections restaurées avec comptages identiques, `dbHash` identique collection par collection, index identiques, source `nyc_mobility` inchangée (comptages et `dbHash`), base temporaire et archive supprimées. Aucune restauration n'a été rejouée.

**R-015b HDFS — `OPEN`.** Audit en lecture seule : procédure de sauvegarde/restauration documentée dans `docs/12` §3.6/§3.6.1, sauvegarde `tar` du volume `hadoop_namenode` vérifiée en lecture seule le 2026-12-25 (`tar tzf` : `current/VERSION`, `fsimage`, `edits`), procédure de restauration **jamais exécutée**, aucun script de restauration HDFS dans `scripts/`. Aucun démarrage du Lab B, aucune suppression/reformatage/restauration de volume, aucune simulation. **La restauration HDFS reste non démontrée.**

---

## 3. Résultats du lot B — R-021

Rapport détaillé : [`mission014-2-r021-reconciliation.md`](mission014-2-r021-reconciliation.md).  
Preuves : `reports/evidence/mission014-2/december-reproduction.json` et `scripts/reproduce_forecast_december.py` (lecture seule MongoDB, paramètres figés, aucun hyperparamètre sélectionné).

- Protocole reconstitué : split TEST 2025-11-01 → 2025-12-31 (1 464 h), sous-ensemble décembre 2025-12-01 → 2025-12-31 (744 h, indices 8015..8758), masque commun cible observée + lags t-24 h et t-168 h observés, cellule absente = `NaN` jamais zéro ; 9/9 contrôles anti-leakage passés.
- Surface : 194 928 cellules, 125 857 observées (64,5659 %), **97 160 cellules dans le masque commun (49,8440 %)**.
- Reproduction : `n`, MAE et RMSE recalculés strictement égaux à `reports/evidence/mission014/forecast-evaluation.json` pour les 4 modèles (`reproduction_check.all_metrics_match_original=true`). Réexécution du script vers `/tmp` : JSON identique hors `generated_at` (`equal_ignoring_generated_at=true`).

| Modèle (décembre, masque commun n=97 160) | MAE | RMSE | Mean Error |
|---|---:|---:|---:|
| Baseline naïve t-24 h (A) | **12,185056** | 30,173132 | −0,035179 |
| Baseline saisonnière t-168 h (B) | 14,649928 | 36,540783 | +1,660611 |
| Profil seul | 13,078884 | 31,595850 | −2,966274 |
| **`seasonal_blend_v1`** | **12,498587** | 30,286072 | −1,578208 |

Écart du blend vs naïve t-24 : MAE **+0,313531 (+2,5731 %)**, RMSE +0,112940 (+0,3743 %), Mean Error −1,543029. Le blend est battu par A.

Analyse par segment : dégradation **concentrée** — semaine MAE 12,424645 vs 11,508111 (pire), week-end 12,713739 vs 14,154762 (meilleur) ; heures 15–22 défavorables (maximum +4,417 à 18 h ; nuit 00–06 favorable) ; demandes 51–100 (+2,780) et 101+ (+4,431) pires, 1–50 meilleures ; palier élevé +1,252 pire, faible/moyen meilleurs ; 179 zones meilleures vs naïve, 57 pires sur 236. **Le problème est confirmé, R-021 reste `OPEN`, modèle inchangé.**

---

## 4. Résultats du lot C — R-022

Rapport détaillé : [`mission014-2-r022-reconciliation.md`](mission014-2-r022-reconciliation.md).

Audit code/données/UI : `demand_hourly_zone` ne contient que des cellules observées (1 430 167 docs, min 1, 0 cellule à 0, 864 691 cellules attendues absentes, couverture 62,32 %) ; `build_series` initialise à `NaN` et rejette doublons/valeurs invalides ; `lagged_values` conserve `NaN` ; `partition_data` exclut les non-observées du masque commun ; `fit_seasonal_profile` divise par les compteurs **observés** (remplissage zéro uniquement pour les accumulateurs) ; `publish.py` écrit `predicted_pickups` séparément ; l'API `demand` omet les heures absentes (`pickup_count` non nul), l'API `forecast` retourne des prédictions (`ForecastRow`) avec avertissements 2025≠2026/demande observée ; l'UI Forecast joint l'observé, met `observed=null`/« Aucune observation », `connectNulls=false`, affiche `observedHours`/`missingObservedHours`, et l'E2E couvre `forecast-null-observation-not-assimilated-to-zero` et `forecast-missing-observed-comparison`.

Clause contractuelle ajoutée à `docs/06-data-schemas-and-api.md` §4 et `specs/001-core-analytics/contracts/api.md`, sans changement de contrat de réponse API. Diagnostic faible volume rappelé : 36,33 % de cellules cibles non observées, prédiction finie sur 100 %, biais +0,868 sur cellules observées à 1 pickup. **R-022 passe de `CLOSED` à `ACCEPTED`** : le contrat sémantique est résolu, l'incertitude structurelle (zéro réel vs donnée manquante) reste non éliminable sans compteurs exhaustifs incluant les zéros. Aucun modèle/API/UI/donnée modifié.

---

## 5. Résultats du lot D — Documentation Docker

Rapport détaillé : [`mission014-2-documentation-reconciliation.md`](mission014-2-documentation-reconciliation.md).

Contradictions corrigées : `docs/12` ligne 5 (dashboard/prévision annoncés non implémentés), conventions/diagramme API (« future » sans distinguer image et application), §5 données (5 collections sans `forecast_hourly_zone`), §3.6.1 (R-015 sans distinction HDFS), distinction finale (« non testable = repli Redis, restauration de volume »). Documents complémentaires alignés : `docs/05`, `docs/07`, `docs/09` (V-09 décembre, V-11, V-13), `docs/10` (D-09, D-12, risques, journal, §5, §6), `docs/06`, `specs/.../contracts/api.md`, `README.md`, `docs/README.md`, `docs/reviews/README.md`, `reports/README.md`, addendum daté au rapport 014.1. Historique conservé, A_lab/B_lab/processus applicatifs distingués, aucune orchestration inventée, limites Docker/Hadoop conservées.

---

## 6. Réserves dont le statut a changé

| ID | Ancien statut | Nouveau statut | Justification | Preuve |
|---|---|---|---|---|
| R-015a | R-015 `CLOSED` (mélange MongoDB/HDFS) | **CLOSED** | Volet MongoDB seul, preuves suffisantes conservées | `reports/evidence/mission014-1/reliability-scenarios.json` ; `mission014-2-r015-reconciliation.md` §2 |
| R-015b | R-015 `CLOSED` (implicite) | **OPEN** | Restauration HDFS jamais exécutée, seule sauvegarde `tar` lecture seule vérifiée | `mission014-2-r015-reconciliation.md` §3 ; `docs/12` §3.6 |
| R-021 | `CLOSED` (014.1, 2 jours rolling-origin) | **OPEN** | Dégradation décembre confirmée sur protocole exact : MAE 12,498587 vs naïve 12,185056 | `reports/evidence/mission014-2/december-reproduction.json` ; `mission014-2-r021-reconciliation.md` |
| R-022 | `CLOSED` (014.1) | **ACCEPTED** | Sémantique des heures absentes explicitée et vérifiée ; incertitude structurelle conservée | `mission014-2-r022-reconciliation.md` ; `docs/06` §4 ; `specs/.../contracts/api.md` |

Compteurs recalculés (vérifiés par script) : **20 `CLOSED` / 10 `ACCEPTED` / 5 `DEFERRED` / 2 `OPEN` / 0 `BLOCKED` sur 37 réserves courantes** (R-015 décomposée) ; avec traces H-001..H-004 : 41 entrées, 24 `CLOSED`. Aucun autre statut modifié.

---

## 7. Réserves maintenues

**Nouvelles réserves non fermées :**

| ID | Statut | Raison | Impact | Risque | Action restante | Condition de fermeture |
|---|---|---|---|---|---|---|
| R-015b | `OPEN` | Restauration HDFS non démontrée ; mission interdit démarrage Lab B et opérations de volume | Capacité de reprise HDFS non prouvée | Indisponibilité/Perte de données HDFS en cas de sinistre du NameNode/DataNode | Tester une restauration réelle sur cible temporaire isolée (volumes `lab_*` ou copie) | Restauration réelle NameNode + DataNode avec vérifications `VERSION`/`fsck`/fichiers/blocs et nettoyage cible |
| R-021 | `OPEN` | Dégradation décembre confirmée sur le protocole exact (blend battu par naïve t-24) | MAE décembre +2,57 % vs naïve, surtout semaine/heures 15–22/zones et demandes élevées | Prévisions moins bonnes que la baseline naïve sur cette période | Améliorer le modèle ou prévoir un repli explicite, sélectionné **hors test** (validation/rolling-origin), puis réévaluer sur le même protocole | Nouvelle évaluation exacte sur décembre montrant un choix documenté et non dégradé vs baseline retenue ; modèle actuel conservé jusque-là |
| R-022 | `ACCEPTED` | Incertitude structurelle : 0 cellule source à 0 pickup, 36,33 % de cibles non observées | Distinction zéro réel / donnée manquante impossible ; biais faible volume documenté | Interprétation abusive si la sémantique n'est pas respectée | Encadrement contractuel/UI et précautions d'usage | Réexamen si source exhaustive incluant les zéros ou compteurs de couverture |

**Réserves antérieures inchangées (voir registre pour le détail) :** `ACCEPTED` — R-009, R-013, R-014, R-024, R-025, R-026, R-028, R-032, R-035 ; `DEFERRED` — R-012, R-027, R-029, R-031, R-036. Toutes conservent justification, impact et condition de reprise au registre ; aucune n'a été supprimée ni modifiée par cette mission.

---

## 8. Fichiers créés et modifiés

**Créés :**

- `scripts/reproduce_forecast_december.py`
- `reports/evidence/mission014-2/december-reproduction.json`
- `docs/reviews/mission014-2-r015-reconciliation.md`
- `docs/reviews/mission014-2-r021-reconciliation.md`
- `docs/reviews/mission014-2-r022-reconciliation.md`
- `docs/reviews/mission014-2-documentation-reconciliation.md`
- `docs/reviews/mission014-2-final-report.md` (ce rapport)

**Modifiés (documentation uniquement, aucun code applicatif/test) :**

- `docs/reviews/technical-debt-and-reservations-register.md` (décomposition R-015, reclassements, compteurs, preuves 014.2)
- `docs/10-open-decisions-and-risks.md` (D-09, D-12, risques, journal 014.2, §5, §6)
- `docs/12-docker-environment.md` (statut, conventions/diagramme API, §3.6.1, §5, distinction finale)
- `docs/05-architecture.md`, `docs/07-implementation-plan.md`, `docs/14-analytical-pipeline-architecture.md` (statuts courants / limites restantes)
- `docs/09-testing-and-validation-criteria.md` (V-09 décembre, V-11, V-13)
- `docs/06-data-schemas-and-api.md`, `specs/001-core-analytics/contracts/api.md` (clause sémantique heures absentes)
- `docs/reviews/mission014-1-final-report.md` (addendum daté 2027-01-01, résultats initiaux non réécrits)
- `README.md`, `docs/README.md`, `docs/reviews/README.md`, `reports/README.md` (traçabilité Mission 014.2 et compteurs)

---

## 9. Vérifications exécutées

| Vérification | Commande / méthode | Résultat observé |
|---|---|---|
| Reproduction décembre | `.venv/bin/python scripts/reproduce_forecast_december.py --output /tmp/december-reproduction-check.json` (lecture seule MongoDB) | `all_metrics_match_original=true`, `n=97 160`, blend 12,498587 vs naïve 12,185056 ; JSON identique à la preuve versionnée hors `generated_at` |
| JSON | `python3 -m json.tool reports/evidence/mission014-2/december-reproduction.json` | OK |
| Liens Markdown | `python3 .github/scripts/check_readme_links.py` | « All local README links point to existing paths. » |
| Diff | `git diff --check` | OK, aucune erreur de whitespace |
| Compteurs registre | Script de lecture des lignes `R-…` | 37 lignes courantes : 20 CLOSED, 10 ACCEPTED, 5 DEFERRED, 2 OPEN ; en-tête cohérent |
| Intégrité MongoDB (lecture seule) | Comptages + `dbHash` sur les 6 collections `nyc_mobility` comparés à la preuve 014.1 | `counts_match_evidence=True`, `dbhash_match_evidence=True`, aucune base `restore_test_*` résiduelle |
| Périmètre code | Aucun fichier `src/`, `frontend/src/`, tests, `jobs/`, `docker/` modifié | Non applicable — tests unitaires/frontend/build/E2E/Maven/HDFS non relancés (aucun code modifié) |

**Limites :** aucun test unitaire/intégration/benchmark n'a été relancé car la mission est exclusivement documentaire + script de reproduction en lecture seule ; seuls les contrôles ciblés ci-dessus ont été exécutés. Aucun commit, aucun push.

---

## 10. Limites restantes

- **Restauration HDFS non démontrée** (R-015b `OPEN`) : procédure documentée, sauvegarde `tar` lecture seule validée, mais aucune restauration réelle NameNode + DataNode ; cible temporaire et validation préalable requises.
- **Dégradation décembre du modèle** (R-021 `OPEN`) : `seasonal_blend_v1` reste inchangé et battu par la baseline naïve t-24 sur le mois complet (MAE 12,498587 vs 12,185056), surtout semaine/heures 15–22/zones et demandes élevées.
- **Incertitude structurelle sur les heures absentes** (R-022 `ACCEPTED`) : 36,33 % de cellules cibles non observées, aucune cellule source à 0 pickup, distinction zéro réel/donnée manquante impossible ; biais faible volume documenté.
- **Limites antérieures inchangées** : tests HDFS opt-in hors CI (R-012 `DEFERRED`), résiduels upstream des images Hadoop durcies (R-013 `ACCEPTED`, condition avant exposition publique/Kiri), digests non épinglés (R-014 `ACCEPTED`), orchestration/contrat C (R-031 `DEFERRED`), override systemd (R-027), revue visuelle des diagrammes (R-029), compose démo API/frontend (R-036), hôte unique/HA, données 2025 uniquement (R-024), etc.
- **Périmètre volontairement non élargi** : aucun changement de modèle, aucune donnée modifiée, aucune prévision republiée, aucun volume touché, Lab B non démarré, aucun commit/push.

---

## 11. Verdict

**GO WITH RESERVATIONS.**

Justification fondée sur les preuves :

- Les quatre points d'audit sont traités sans régression : R-015 est correctement décomposée (MongoDB prouvé, HDFS non démontré et désormais visible), R-021 est rétablie sur une comparaison exacte et reproductible, R-022 est encadrée contractuellement et classée `ACCEPTED`, la documentation Docker et les compteurs sont réconciliés.
- Aucun code applicatif, modèle, donnée ou prévision n'a été modifié ; l'intégrité MongoDB (`counts` et `dbHash` 6/6) est vérifiée en lecture seule ; les liens, le JSON, le diff et les compteurs sont validés.
- Le verdict n'est pas `GO` car deux réserves restent ouvertes avec impact réel : la restauration HDFS non démontrée (**R-015b `OPEN`**) et la dégradation de décembre confirmée (**R-021 `OPEN`**), auxquelles s'ajoutent les réserves acceptées/différées antérieures.
- Le verdict n'est pas `NO-GO` car le système reste opérationnel, les preuves sont reproductibles, aucune régression n'est introduite et chaque réserve non fermée dispose d'une justification, d'un impact et d'une condition de fermeture vérifiable.
