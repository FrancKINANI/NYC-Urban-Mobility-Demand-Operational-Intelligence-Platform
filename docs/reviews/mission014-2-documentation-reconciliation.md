# Mission 014.2 — Lot D : réconciliation de la documentation Docker

**Date :** 2027-01-01  
**Base de départ :** `main` HEAD `993985a`  
**Document principal :** `docs/12-docker-environment.md`  
**Documents également audités :** `README.md`, `docs/README.md`, `docs/10-open-decisions-and-risks.md`, `docs/05-architecture.md`, `docs/07-implementation-plan.md`, `docs/09-testing-and-validation-criteria.md`, `docs/14-analytical-pipeline-architecture.md`, `docs/16-frontend-dashboard.md`, `frontend/README.md`, `src/api/README.md`, `specs/001-core-analytics/contracts/api.md`.

---

## 1. Contradictions identifiées

| # | Emplacement | Affirmation obsolète | État réel vérifié | Correction appliquée |
|---|---|---|---|---|
| D-01 | `docs/12` ligne 5 (statut) | « **Restent non implémentés** : dashboard React/TypeScript/Recharts et prévision (D-09/D-11 décidées). » | Dashboard 5 vues implémenté (Missions 013–014, 45 tests, E2E 30/30) ; prévision D-11 implémentée, publiée (`forecast_hourly_zone`, 6 288 docs) et exposée par `/api/v1/analytics/forecast` + vue Forecast (Mission 014) | Phrase remplacée par l'état daté exact : API/cache/dashboard/prévision implémentés hors images Docker ; aucune image API/frontend dédiée ni service Compose |
| D-02 | `docs/12` lignes 11, 12, 64, 91 | `nyc-mobility-api:dev` / `nyc-mobility-api` qualifiés de « future » sans distinction | L'**image** API et le **service Compose** ne sont pas fournis, mais l'**application API** est implémentée et lancée en local (`.venv` + `uvicorn`) ; le frontend est lancé via Vite | Mention précisée : « image non fournie ; application implémentée et lancée hors Docker » (diagramme et conventions) |
| D-03 | `docs/12` ligne 265 (§5 Données) | « MongoDB `nyc_mobility` (5 collections ; `forecast_hourly_zone` différée avec la prévision) » | 5 collections à l'issue de la Mission 009, puis **6 collections** depuis la Mission 014 (`forecast_hourly_zone` publiée : 6 288 documents rétrospectifs 2025) | Phrase historique conservée et complétée : « état Mission 009 : 5 collections ; `forecast_hourly_zone` publiée en Mission 014 (6 288 docs) » |
| D-04 | `docs/12` ligne 273 (distinction finale) | « non testable = repli applicatif Redis (API absente), restauration de volume » | Repli Redis testé (Mission 012 + scénarios réels Mission 014.1) ; restauration MongoDB testée (Mission 014.1, R-015a) ; restauration HDFS non testée (R-015b `OPEN`) | Distinction actualisée : testé = repli Redis, restauration MongoDB ; non testé = restauration des volumes HDFS ; image API non fournie mais application lancée hors Docker |
| D-05 | `docs/12` §3.6.1 ligne 180 | « Restauration contrôlée testée (R-015) » sans distinguer HDFS | MongoDB = R-015a `CLOSED` ; HDFS = R-015b `OPEN` (Mission 014.2) | Renvoi explicite à la décomposition R-015a/R-015b et au rapport `mission014-2-r015-reconciliation.md` ; limite HDFS conservée |
| D-06 | `docs/10` D-09 et D-12 | « reste le dashboard React/TypeScript/Recharts », « reste l'affichage dashboard » | Dashboard 5 vues implémenté et testé (Missions 013–014) | Conditions résiduelles marquées satisfaites (Missions 013–014) sans réécrire les décisions |
| D-07 | `docs/10` §5 | « La restauration de volume n'a pas été testée » | MongoDB restaurée et vérifiée (014.1) ; HDFS non testée | Phrase actualisée : MongoDB testée, HDFS non testée (R-015b `OPEN`) |
| D-08 | `docs/05` ligne 3, `docs/14` ligne 5, `docs/07` ligne 138 | « Restent hors périmètre : tests E2E complets en CI, mesure sous charge concurrente… » / « Prochaine étape : E2E complets en CI, charge concurrente » | E2E déterministe 30/30 intégré au job CI `e2e` et vert (run `53087975299`) ; benchmark concurrent 2 100 requêtes exécuté (Mission 014.1) ; reste l'orchestration YARN/WebHDFS (R-031) | Statuts datés actualisés avec renvoi au rapport 014.1 ; limites restantes non masquées (orchestration, HDFS hors CI, restauration HDFS) |
| D-09 | `docs/09` V-09 | Présentait décembre rolling-origin 10,757 comme comparaison de décembre sans préciser la couverture | Le rolling-origin de décembre ne couvre que 2 jours (3 et 13 décembre) ; le split TEST décembre complet donne blend 12,498587 vs naïve 12,185056 (Mission 014.2) | V-09 complétée avec les deux mesures et la non-comparabilité ; renvoi au rapport R-021 |
| D-10 | `docs/09` V-13, `docs/10` §6, `docs/12` §5 | « R-015/R-016 `CLOSED` » sans distinction HDFS | R-015a `CLOSED`, R-015b `OPEN` | Mentions remplacées par la décomposition, sans prétendre à une fermeture HDFS |

---

## 2. Règles de rédaction respectées

1. **Historique conservé** : les mentions Mission 001/009/etc. sont conservées comme état daté, complétées et non effacées (ex. ligne 265).
2. **Architecture ancienne identifiée** : les images/conteneurs API restent marqués « non fournis » tant qu'aucune image n'existe ; l'application est décrite comme lancée hors Docker.
3. **Implémenté ≠ opérationnel en conteneur** : l'API, le cache, le dashboard et la prévision sont implémentés et lancés en local ; aucun service `api`/`frontend` n'est ajouté au Compose (R-036 `DEFERRED`).
4. **A_lab / B_lab / environnements applicatifs distingués** : la stack de développement (3 services), le Lab B multi-conteneurs (`lab_*`) et les processus applicatifs loopback restent décrits séparément ; aucune orchestration complète n'est annoncée.
5. **Limites Docker/Hadoop conservées** : mono-nœud dev RF=1, RF=2 logique Lab B sur hôte unique, `TimeoutStopUs` non appliqué, Redis volatile, volumes non supprimés, restauration HDFS non testée, vulnérabilités résiduelles R-013 `ACCEPTED`.
6. **Aucune orchestration inventée** : pas de service API/frontend dans `docker-compose.dev.yml` ; pas de `docker-compose.demo.yml`.

---

## 3. Fichiers modifiés par le lot D

- `docs/12-docker-environment.md` (statut ligne 5, conventions/diagramme API, §3.6.1 R-015a/R-015b, §5 données et distinction finale)
- `docs/10-open-decisions-and-risks.md` (D-09, D-12, §3 prévisions, journal 014.2, §5, §6)
- `docs/05-architecture.md` (statut courant)
- `docs/07-implementation-plan.md` (statut courant / prochaine étape)
- `docs/14-analytical-pipeline-architecture.md` (statut courant)
- `docs/09-testing-and-validation-criteria.md` (V-09, V-11, V-13)
- `docs/06-data-schemas-and-api.md` et `specs/001-core-analytics/contracts/api.md` (clause sémantique R-022)
- `README.md`, `docs/README.md`, `docs/reviews/README.md`, `reports/README.md` (traçabilité Mission 014.2 et compteurs du registre)

---

## 4. Vérification

- `python3 .github/scripts/check_readme_links.py` : liens locaux valides après modifications.
- `git diff --check` : aucune erreur de whitespace.
- Cohérence des compteurs du registre vérifiée par script (20 `CLOSED` / 10 `ACCEPTED` / 5 `DEFERRED` / 2 `OPEN` sur 37 réserves courantes ; R-015 décomposée en R-015a/R-015b).
- Aucune affirmation ne présente la restauration HDFS comme testée ni le Compose comme incluant l'API/frontend.

**Verdict du lot D :** contradictions résolues ; documentation alignée sur l'état vérifié, limites conservées.
