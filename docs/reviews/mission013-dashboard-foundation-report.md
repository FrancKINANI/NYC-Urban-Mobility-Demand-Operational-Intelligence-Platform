# Mission 013 — Dashboard React/TypeScript : rapport de clôture

**Date :** 2026-12-31
**Périmètre :** frontend React/TypeScript/Recharts consommant l'API FastAPI en lecture seule (4 vues), sans modification de contrat API, sans écriture MongoDB/Redis/HDFS, sans ajout d'authentification, sans données fictives.
**Preuves :** `reports/evidence/mission013/` (captures PNG, `real-backend-verification.json`, `frontend-checks.txt`).

---

## 1. État initial (Phase A, audit lecture seule)

- **Aucun frontend existant** : `frontend/` absent, aucun `package.json`, aucun `docs/09-frontend-design.md`.
- **Backend disponible et inchangé** : API FastAPI (`src/api/`), MongoDB `nyc_mobility` (run actif `run_20261229T1842Z_m009_c`, dataset `yellow_2025_v001`, 2025), Redis cache-aside (Mission 012).
- **Contrats réels** dans `src/schemas/api.py` : enveloppe `{meta, filters, data}`, `meta` (`dataset_version`, `run_id`, `generated_at`, `cached`, `timezone`, `data_period`, `warnings`, `pagination`), `OverviewData` avec `comparison` D-12, lignes Demand/Performance/OD, `median_duration_min` toujours `null`, erreurs `{error:{code,message,details}}`.
- **Endpoints disponibles** : `GET /health`, `/api/v1/meta/runs`, `/api/v1/zones`, `/api/v1/analytics/overview`, `/demand`, `/performance`, `/od-flows` ; `forecast` → `404 NOT_FOUND`.
- **CORS déjà prêt** : `http://127.0.0.1:5173` et `http://localhost:5173`, `GET`/`OPTIONS`, `Content-Type`, sans credentials ; bind loopback D-15.
- **Aucune modification de contrat API nécessaire** ; aucune évolution d'architecture backend.
- **Environnement** : Node `v26.15.1`, npm `12.2.3`, Chromium headless Playwright en cache ; MongoDB/Redis réels healthy ; API lancée localement pour la validation.

## 2. Choix techniques

| Choix | Justification |
|---|---|
| React 19 + TypeScript 5.9 strict + Vite 7 | Stack imposée D-09 ; typage strict aligné sur les contrats Pydantic ; build rapide ; **découpage par routes via `React.lazy` + `Suspense`** (chaque vue et le moteur de graphiques sont chargés à la demande, fallback « Chargement de la vue… »). |
| Recharts 3 | Graphiques déclaratifs : séries temporelles, barres horizontales, répartition, comparaisons. |
| React Router 7 | URLs propres pour les 4 vues (`/overview`, `/demand`, `/performance`, `/od-flows`). |
| TanStack Query 5 | Cache/déduplication, états `loading/error/success`, annulation par `AbortSignal`, retry limité (1 sur réseau/5xx, aucun sur 4xx). |
| Aucune bibliothèque UI | CSS maison avec tokens ; composants légers, pas de sur-abstraction. |
| Vitest 3 + Testing Library + jsdom | Tests unitaires et d'intégration frontend sans backend. |
| ESLint 9 flat config + typescript-eslint + React Hooks | Qualité statique ; 0 problème au final. |
| Playwright (`playwright-core`) + Chromium headless local | Vérification navigateur réelle et captures, sans dépendance à un service externe. |

## 3. Architecture implémentée

```
frontend/
├── package.json, package-lock.json, vite.config.ts, tsconfig.json, eslint.config.js, index.html
├── .env.example, README.md
├── scripts/verify-real-backend.mjs
└── src/
    ├── app/          App.tsx, queryClient.ts, GlobalPeriodProvider.tsx, PeriodContext.ts, ErrorBoundary.tsx
    ├── components/   Badge, ChartCard, KpiCard, Notice, PeriodFilter, ProvenanceBar, StatePanel, SystemStatus
    ├── features/     overview/OverviewPage.tsx, demand/DemandPage.tsx,
    │                 performance/PerformancePage.tsx, od-flows/OdFlowsPage.tsx
    ├── hooks/        useApiQueries.ts, useGlobalPeriod.ts
    ├── services/     api.ts
    ├── types/        api.ts
    ├── utils/        dates.ts, format.ts, series.ts, chart.ts
    ├── styles/       global.css
    └── tests/        setup.ts + 5 fichiers de tests
```

- **Client API centralisé** (`services/api.ts`) : `VITE_API_BASE_URL` (défaut `http://127.0.0.1:8000`), paramètres triés et sérialisés, omission des valeurs absentes, timeout 15 s, annulation externe, erreurs structurées `ApiError(status, code, message, details)`, messages dédiés (`MONGODB_UNAVAILABLE`, `NO_ACTIVE_RUN`, `ZONE_NOT_FOUND`, `TIMEOUT`, `NETWORK_ERROR`).
- **Types** (`types/api.ts`) : reflet explicite de `src/schemas/api.py` ; aucun `any`.
- **Calculs frontend limités** : sommes additives et moyennes pondérées uniquement depuis `sum_*` / `trip_count` / `speed_valid_count` ; jamais de moyenne de moyennes ; `null` → « Indisponible » ; `median_duration_min` jamais inventé.
- **Documentation** : `frontend/README.md` (démarrage, architecture, endpoints, limites), `docs/16-frontend-dashboard.md` (architecture et démarrage centralisés), `.env.example` racine complété (`VITE_API_BASE_URL`), `.gitignore` complété (`node_modules/`, `dist/`, `frontend/.env.local`, etc.).
- **CI** : nouveau job `frontend` (`npm ci`, `npm run lint`, `npm test`, `npm run build`) sans service externe ; jobs Python/Java existants inchangés.

## 4. Pages et fonctionnalités

| Vue | Implémenté | Testé automatiquement | Validé manuellement (API réelle) |
|---|---|---|---|
| **Layout global** | Header, statut API/MongoDB/Redis, run actif (`meta/runs`), navigation 4 vues, filtre période global validé (ISO, `from ≤ to`, max 31 jours), barre de provenance (`dataset_version`, `run_id`, période, `generated_at`, fuseau, `meta.cached` discret), bandeau « Demande observée » issu de `meta.warnings`, footer rappelant l'absence de prévision | Navigation, filtre, D-12, métadonnées, période invalide | Statut réel `ok/ok/ok`, run `run_20261229T1842Z_m009_c`, indicateur `Cache Redis · hit` |
| **Overview** | KPI courses/trajets/durée/distance/vitesse/flags, médiane « Indisponible », zones actives ; évolution des pickups ; comparaison période précédente avec D-12 (`REFERENCE_ZERO`, `REFERENCE_BELOW_THRESHOLD_20`) et valeurs absolues conservées ; répartition borough | Rendu KPI, avertissement, D-12 masqué, médiane indisponible | 624 443 pickups, 624 443 trajets, 15,39 min, 4,42 mi, 18,05 mph, 71 072 flaggés, comparaison `REFERENCE_ZERO` affichée sans pourcentage |
| **Demand Intelligence** | Filtres zone/borough/granularité `hour|day`, série temporelle, top 10 zones, répartition borough, KPI, heatmap date × heure uniquement en horaire, avertissement requête horaire volumineuse | Filtres transmis à l'API, navigation | 253 zones actives, heatmap 168 cellules avec zone 161 + horaire, répartition borough réelle |
| **Operational Performance** | Filtres zone/borough/granularité/métrique ; KPI avec dénominateurs (`trip_count`, `speed_valid_count`) ; série pondérée ; top 10 zones ; comparaison période précédente avec écart masqué si référence < 20 trajets ; état vide explicite si période précédente absente | Rendu KPI, comparaison | 613 175 vitesses valides / 624 443 trajets ; période précédente 2024 vide → message explicite (aucune donnée 2024 dans le périmètre) |
| **OD Flows** | Filtres origine/destination, `limit` 25/50/100/200/500, tri de la page courante, pagination précédente/suivante bornée (page 1..100), tableau, KPI de page, état vide | Pagination page 2, limites `limit`/`page`, tableau | Page 1/520 (100 lignes), page 2/520 (100 lignes), une seule page par requête |
| **États transverses** | Loading, empty, error avec « Réessayer », valeurs nulles, ErrorBoundary | Erreur 503 + retry, état vide | Aucune erreur console/page sur les 4 vues |

## 5. Endpoints consommés (réels, sans modification)

- `GET /health`
- `GET /api/v1/meta/runs?limit=20`
- `GET /api/v1/zones`
- `GET /api/v1/analytics/overview`
- `GET /api/v1/analytics/demand`
- `GET /api/v1/analytics/performance` (période courante et période précédente)
- `GET /api/v1/analytics/od-flows`

`forecast` n'est pas appelé et reste `404 NOT_FOUND` ; aucune vue Forecast n'est présentée comme disponible.

## 6. Captures des vues principales

Captures générées contre l'API réelle (MongoDB + Redis) dans `reports/evidence/mission013/` :

- `01-overview-desktop.png` — Overview desktop (1440 px) ;
- `02-demand-desktop.png` — Demand Intelligence desktop ;
- `03-demand-heatmap-desktop.png` — Demand filtrée zone 161 + granularité horaire avec heatmap ;
- `04-performance-desktop.png` — Operational Performance desktop ;
- `05-od-flows-desktop.png` — OD Flows page 1 ;
- `06-od-flows-page2-desktop.png` — OD Flows page 2 après pagination réelle ;
- `07-overview-tablet.png` — Overview tablette (1024 px) ;
- `08-overview-mobile.png` — Overview mobile (390 px) ;
- `09-od-flows-mobile.png` — OD Flows mobile (390 px, tableau à défilement interne).

## 7. Résultats des tests

### 7.1 Tests frontend automatisés (`npm test`)

**36 tests / 5 fichiers — 36 passed** (sortie complète : `reports/evidence/mission013/frontend-checks.txt`) :

- `api.test.ts` (9) : sérialisation triée des paramètres, omission des valeurs absentes, conservation de `0`/`false`, URL/méthode/en-têtes, erreurs HTTP structurées, réponse non JSON, erreur réseau, timeout 15 s, annulation externe, messages d'erreur ;
- `format.test.ts` (9) : `null`/`undefined`/`NaN` → « Indisponible », formatage FR, pourcentages signés, dates ISO, buckets horaires en heure de New York, D-12 (variation normale, masquée < 20, référence nulle) ;
- `dates.test.ts` (5) : validation ISO, borne 31 jours, ordre des dates, dates invalides, période précédente de même durée ;
- `series.test.ts` (7) : séries demande, agrégats zones/borough, heatmap sans invention d'heures, moyennes performance par bons dénominateurs (durée/distance / `trip_count`, vitesse / `speed_valid_count`), `null` si dénominateur nul, pas de moyenne de moyennes, écart sans division par zéro ;
- `app.integration.test.tsx` (6) : Overview avec métadonnées/avertissement/D-12/médiane indisponible, navigation entre les 4 vues et transmission des filtres à l'API, pagination OD (page 2, `limit=100`), erreur 503 + retry, état vide explicite, période invalide bloquée avant appel.

### 7.2 Lint et TypeScript

- `npm run lint` : **0 problème** (0 erreur, 0 avertissement).
- `tsc --noEmit` (via `npm run build`) : **OK** en TypeScript strict.

### 7.3 Vérification réelle backend + navigateur (`npm run test:real`)

**17/17 vérifications passées** (`reports/evidence/mission013/real-backend-verification.json`) :

- `/health` réel `{"status":"ok","mongodb":"ok","redis":"ok"}` ;
- cache Redis : `meta.cached=true` au second appel de la même requête ;
- `forecast` réel → `404` ;
- rendu réel des 4 vues, KPI, avertissement « Demande observée », médiane « Indisponible » ;
- filtre zone 161 + granularité horaire → heatmap 168 cellules ;
- pagination OD réelle page 1/520 → page 2/520 (100 lignes chacune) ;
- aucun débordement horizontal sur desktop (Overview, Demand, Performance, OD), tablette 1024 px, mobile 390 px (Overview et OD) ;
- aucune erreur console ni erreur de page.

### 7.4 Non-régression backend

- `pytest -q` backend inchangé exécuté après modifications : **129 passed, 22 skipped** (intégrations opt-in).
- Aucun fichier Python/Java/Hadoop/Compose modifié ; aucune donnée MongoDB/HDFS modifiée.

## 8. Build de production

```
npm run build
vite v7.3.8 building client environment for production...
✓ 719 modules transformed.
dist/index.html                            0.59 kB │ gzip:   0.38 kB
dist/assets/index-CYmg1Wqt.css            15.02 kB │ gzip:   3.09 kB
dist/assets/OdFlowsPage-BR2L3PrR.js        6.31 kB │ gzip:   2.20 kB
dist/assets/OverviewPage-TDYQjGfE.js       7.70 kB │ gzip:   2.77 kB
dist/assets/DemandPage-BDe3WGvo.js         7.84 kB │ gzip:   3.07 kB
dist/assets/series-ChSEdfBy.js             7.98 kB │ gzip:   2.49 kB
dist/assets/PerformancePage-Dtzq6Gv0.js   22.11 kB │ gzip:   7.92 kB
dist/assets/AreaChart-BYgKNp_A.js         50.41 kB │ gzip:  15.20 kB
dist/assets/index-CpXueC61.js            309.35 kB │ gzip:  97.88 kB
dist/assets/chart-qF25BqfN.js            448.22 kB │ gzip: 128.73 kB
✓ built in 5.22s
```

**Découpage par routes** : le chunk d'entrée passe de 855 kB (250 kB gzip) à 309 kB (98 kB gzip) ; chaque vue est un chunk séparé (6–22 kB) et le moteur de graphiques partagé (`chart`, 448 kB / 129 kB gzip, incluant Recharts) n'est chargé qu'avec la première vue. Plus aucun avertissement Vite de chunk > 500 kB. La somme initiale (shell + premier graphe) reste proche de l'ancien bundle, mais les vues suivantes et les mises à jour ne rechargent plus tout le code ; les chunks sont cachés séparément par le navigateur.

## 9. Vérification responsive et état Git/CI

- **Responsive vérifié** : desktop 1440 px (4 vues), tablette 1024 px (Overview), mobile 390 px (Overview, OD Flows) — aucun débordement horizontal du document ; grilles KPI et cartes empilées, navigation défilante horizontalement sur mobile, tableaux et heatmap à défilement interne.
- **Backend non-régression** : `pytest -q` → `129 passed, 22 skipped` ; `python3 .github/scripts/check_readme_links.py` → tous les liens locaux existent ; `compileall -q scripts src poc` OK ; `git diff --check` OK.
- **État Git et CI** : Mission 013 initiale commitée et poussée sur `main` — commit `ad6eae5` (`feat: add React/TypeScript dashboard foundation (Mission 013)`), CI GitHub Actions **`success`** (run `52961861352`, jobs Python, Java et nouveau job `frontend` : `npm ci`, lint, 36 tests, build). Corrections post-CI (découpage par routes `React.lazy`/`Suspense` + mise à jour du présent rapport et des guides) **non encore commitées** (commit/push soumis à autorisation explicite) ; CI non encore observée pour ces corrections. Arbre de travail : seuls `frontend/src/app/App.tsx`, le test d'intégration, les guides et ce rapport sont modifiés.
- **Fichiers ajoutés** : `frontend/` (code, tests, config, README, script de vérification), `docs/16-frontend-dashboard.md`, `docs/reviews/mission013-dashboard-foundation-report.md`, `reports/evidence/mission013/` (9 captures, JSON de vérification, sortie des checks).
- **Fichiers modifiés** : `.env.example`, `.gitignore`, `.github/workflows/ci.yml`, `README.md`, `docs/README.md`, `docs/reviews/README.md`, `reports/README.md`, `specs/001-core-analytics/tasks.md` (statuts T070–T073/T075–T076).

## 10. Limites et réserves

- `forecast` / prévision D-11 non implémentés : aucune vue Forecast, aucune donnée de prévision affichée ou inventée.
- `median_duration_min` toujours `null` (D-07) : affiché « Indisponible ».
- Pas de tri serveur OD Flows (contrat API inchangé) : tri limité à la page courante ; ordre natif de l'API par défaut.
- Comparaison janvier 2025 vs décembre 2024 vide (aucune donnée 2024 dans le périmètre actif) : état vide explicite, pas de fausse référence.
- Pas de service frontend/API dans `docker-compose.dev.yml` : démarrage local en deux processus loopback documenté.
- Bundle : découpage par routes et chargement paresseux de Recharts en place (plus d'avertissement > 500 kB) ; le chunk partagé de graphiques reste volumineux (~448 kB / 129 kB gzip) et devra être réévalué si d'autres dépendances graphiques sont ajoutées.
- Pas d'authentification ni de rate limiting (API lecture seule sur loopback, D-15) ; ne pas exposer publiquement sans revue.
- Vérification navigateur réelle (`test:real`) hors CI (nécessite API/MongoDB/Redis/Chromium locaux) ; la CI couvre lint, tests unitaires/intégration mockés et build.
- Captures et vérifications réalisées sur le run actif `run_20261229T1842Z_m009_c` / dataset `yellow_2025_v001` ; les chiffres affichés dépendent des données publiées.
- Aucune mesure de performance frontend (temps de rendu, bundle) au-delà de la taille du build.

## 11. Verdict pour Mission 014

**GO WITH RESERVATIONS** pour la suite (prévision D-11 / extension du dashboard) :

- **Go** : les 4 vues sont livrées et fonctionnelles contre l'API réelle ; contrat API strictement respecté et typé ; client centralisé avec timeout/erreurs/annulation ; états loading/empty/error/retry gérés ; D-12, « demande observée », dénominateurs de performance, `null` → indisponible et pagination OD bornée vérifiés ; 36 tests frontend verts, lint 0 problème, build production OK, 17/17 vérifications réelles passées ; responsive desktop/tablette/mobile sans débordement ; aucune régression backend ni modification de données.
- **Réservations** : (1) ne pas présenter `forecast` ni la vue Forecast comme disponibles tant que D-11, la collection `forecast_hourly_zone` et l'endpoint ne sont pas implémentés et testés ; (2) conserver la règle D-12 et le libellé « demande observée » dans toute nouvelle vue ; (3) ne pas ajouter de tri serveur OD sans évolution explicite du contrat API ; (4) si la charge augmente, mesurer l'impact des lectures de métadonnées MongoDB signalé en Mission 012 avant d'optimiser ; (5) maintenir le bind loopback et réévaluer D-15 avant toute exposition ; (6) ajouter une vérification navigateur/E2E en CI ou une procédure documentée avant une démonstration finale ; (7) le découpage par routes est en place ; surveiller la taille du chunk partagé de graphiques (~448 kB) lors des prochains ajouts de vues ou de dépendances.

---

## Addendum daté — 2026-12-31 (Mission 014.1, Lot 1 — gouvernance documentaire)

Le §9 ci-dessus est **conservé tel quel** : « non encore commitées » et « CI non encore observée » décrivent l'état à la rédaction du rapport (après le run `52961861352` sur `ad6eae5`), pas l'état courant. Mise à jour factuelle vérifiée sur l'historique Git :

- les corrections post-CI (découpage par routes `React.lazy`/`Suspense`, tests et guides) ont été commitées dans `0b34062` (Mission 014, avec la vue Forecast), puis `3a5de90` (alignement documentaire) ; aucun run CI spécifique à `0b34062` n'est consigné dans les preuves disponibles au 2026-12-31 — ne pas l'inventer ;
- la prévision D-11 et la 5e vue Forecast ont été livrées en Mission 014 (`0b34062`), et les vérifications E2E Playwright sont passées de 25 à 30 contrôles en Mission 014.1 (fixture déterministe + job CI `e2e`, preuve locale `reports/evidence/mission014-1/e2e-local/real-backend-verification.json`, 30/30 PASS) ;
- la mesure de performance frontend et l'analyse du bundle (deux points encore ouverts au §10/§11) sont traitées au Lot 6 de la Mission 014.1 (`reports/evidence/mission014-1/frontend-bundle-*.json`, `frontend-load-measure.json`, budgets `frontend/scripts/analyze-bundle.mjs`).
