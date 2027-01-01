# Frontend — NYC Urban Mobility Intelligence

Dashboard React / TypeScript strict / Vite / Recharts consommant l'API FastAPI en lecture seule du projet. Cinq vues : **Overview**, **Demand Intelligence**, **Operational Performance**, **OD Flows**, **Forecast**.

> **Demande observée** : les volumes affichés sont les courses enregistrées, jamais la demande non satisfaite.
> **Prévisions** : prévisions horaires 2025 rétrospectives (D-11, Mission 014), publiées pour une fenêtre hors échantillon (origine `2025-10-31T23:00`, cibles `2025-11-01`). **Les prévisions reposent sur les données historiques disponibles de 2025. Elles ne représentent pas une estimation de la demande actuelle de 2026.**

## 1. Prérequis

- Node.js ≥ 22.22 (développé avec Node `v26.15.1`, npm `12.2.3`) ;
- l'API FastAPI démarrée sur `http://127.0.0.1:8000` avec MongoDB et, si disponible, Redis (voir `../src/api/README.md`) ;
- aucune modification du contrat API n'est requise.

## 2. Démarrage local

### 2.1 Démarrer le backend (terminal 1)

Depuis la racine du dépôt :

```bash
.venv/bin/python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

Vérification rapide :

```bash
curl -s http://127.0.0.1:8000/health
curl -s 'http://127.0.0.1:8000/api/v1/analytics/overview?from=2025-01-01&to=2025-01-07'
```

### 2.2 Démarrer le frontend (terminal 2)

```bash
cd frontend
npm ci
cp .env.example .env.local   # optionnel : VITE_API_BASE_URL=http://127.0.0.1:8000
npm run dev
```

Ouvrir **http://127.0.0.1:5173**. Le serveur Vite est volontairement lié à `127.0.0.1:5173` (`strictPort: true`) pour rester dans les origines CORS autorisées par l'API (`NYC_API_CORS_ORIGINS=http://127.0.0.1:5173,http://localhost:5173`). Ne pas l'exposer sur `0.0.0.0`.

### 2.3 Démarrage combiné avec Docker Compose

`docker-compose.dev.yml` fournit l'infrastructure (Hadoop, MongoDB, Redis) mais **aucun service API ni frontend**. Le démarrage combiné reste donc :

1. `docker compose -f docker-compose.dev.yml up -d` pour MongoDB/Redis (Hadoop inutile pour le dashboard) ;
2. API Uvicorn sur `127.0.0.1:8000` (terminal 1) ;
3. Vite sur `127.0.0.1:5173` (terminal 2).

Aucun service interne (MongoDB `27017`, Redis `6379`) n'est exposé publiquement ; l'API et le frontend restent sur loopback (D-15).

### 2.4 Build de production

```bash
cd frontend
npm run build     # tsc --noEmit && vite build -> dist/
npm run preview   # sert dist/ sur 127.0.0.1:5173
```

Le build de production a été exécuté avec succès avec **découpage par routes** (`React.lazy` + `Suspense`) et **`manualChunks`** (Mission 014.1, Lot 6) : 13 fichiers JS, chunk d'entrée **15,00 kB (5,55 kB gzip)**, chunk graphique `charts` **437,99 kB (116,61 kB gzip)**, `react` 222,26 kB (69,04 kB gzip), `vendor` 70,44 kB, `router` 38,73 kB, `query` 33,68 kB, vues 6,40–9,50 kB chacune, total **866,66 kB (258,36 kB gzip)**, CSS ~15 kB. Plus d'avertissement Vite de chunk > 500 kB ; le fallback de chargement affiche « Chargement de la vue… ».

**Budgets de bundle** (`node scripts/analyze-bundle.mjs`, exécuté dans le job CI `frontend` après le build) : entrée ≤ 60 kB, chunk graphique ≤ 460 kB / 125 kB gzip, page ≤ 20 kB, total JS ≤ 900 kB / 275 kB gzip (unités 1000 octets). Baseline avant découpage `manualChunks` : entrée 302,93 kB (95,64 kB gzip), `chart` 412,06 kB (118,33 kB gzip), total 871,78 kB (266,70 kB gzip), budget d'entrée en échec (`../reports/evidence/mission014-1/frontend-bundle-baseline.json`) ; après : 6/6 budgets PASS (`../reports/evidence/mission014-1/frontend-bundle-after.json`). Mesure de chargement : `node scripts/measure-frontend-perf.mjs` sur `vite preview` (5 routes × 5 itérations, contexte neuf, 1440×1000) — `ready_ms` médian 677–977 ms, FCP 148–196 ms, ~834 kB de JS décodé sur les vues avec graphiques (`../reports/evidence/mission014-1/frontend-load-measure.json`).

## 3. Variables d'environnement

| Variable | Fichier | Défaut | Rôle |
|---|---|---|---|
| `VITE_API_BASE_URL` | `frontend/.env.local` (ou export) | `http://127.0.0.1:8000` | URL de base de l'API FastAPI ; ne pas inclure de slash final (toléré). |
| `NYC_API_CORS_ORIGINS` | racine `.env` | `http://127.0.0.1:5173,http://localhost:5173` | Origines frontend autorisées côté API. |

Le fichier `frontend/.env.example` documente `VITE_API_BASE_URL`. Aucun secret n'est stocké côté frontend.

## 4. Architecture frontend

```
frontend/
├── index.html
├── package.json / package-lock.json
├── vite.config.ts          # Vite + Vitest (jsdom), serveur 127.0.0.1:5173
├── tsconfig.json           # TypeScript strict, noUnusedLocals, noEmit
├── eslint.config.js        # ESLint 9 flat config + TypeScript + React Hooks
├── scripts/
│   └── verify-real-backend.mjs  # vérification navigateur + captures contre API réelle
└── src/
    ├── app/
    │   ├── App.tsx             # shell, navigation 5 vues, routes React Router
    │   ├── queryClient.ts      # QueryClient TanStack Query
    │   ├── GlobalPeriodProvider.tsx / PeriodContext.ts
    │   └── ErrorBoundary.tsx
    ├── components/             # Badge, ChartCard, KpiCard, Notice, PeriodFilter,
    │                           # ProvenanceBar, StatePanel, SystemStatus
    ├── features/
    │   ├── overview/OverviewPage.tsx
    │   ├── demand/DemandPage.tsx
    │   ├── performance/PerformancePage.tsx
    │   ├── od-flows/OdFlowsPage.tsx
    │   └── forecast/ForecastPage.tsx
    ├── hooks/
    │   ├── useApiQueries.ts    # hooks TanStack Query par endpoint
    │   └── useGlobalPeriod.ts
    ├── services/api.ts         # client HTTP centralisé, erreurs, timeout, annulation
    ├── types/api.ts            # types explicites alignés sur src/schemas/api.py
    ├── utils/
    │   ├── dates.ts            # validation période, période précédente
    │   ├── format.ts           # formatage FR, null -> « Indisponible », D-12
    │   ├── series.ts           # agrégations additives/pondérées, heatmap
    │   ├── forecast.ts         # série 24 h + comparaison observée (null ≠ 0), mention 2025≠2026
    │   └── chart.ts            # palette et constantes Recharts
    ├── styles/global.css       # tokens CSS, responsive, thème sobre
    └── tests/                  # setup + tests Vitest / Testing Library
```

### Choix techniques

- **React 19 + TypeScript 5.9 strict + Vite 7** : stack imposée D-09, typage explicite des contrats réels, build rapide.
- **Recharts 3** : graphiques déclaratifs pour séries temporelles, barres, répartition et comparaisons.
- **React Router 7** : navigation entre les 5 vues avec URL propres (`/overview`, `/demand`, `/performance`, `/od-flows`, `/forecast`), découpage par routes `React.lazy` + `Suspense`.
- **TanStack Query 5** : cache de requêtes, déduplication, états `loading/error/success`, annulation via `AbortSignal`, retry limité (1 tentative sur erreurs réseau/5xx, aucune sur 4xx).
- **Aucune bibliothèque de composants** : CSS maison avec tokens, composants légers.
- **Aucun calcul analytique dupliqué** : les KPI et moyennes viennent de l'API ; le frontend ne fait que des sommes additives et des moyennes pondérées à partir des champs `sum_*`, `trip_count`, `speed_valid_count` exposés par l'API (jamais de moyenne de moyennes). `median_duration_min` reste `null` et s'affiche « Indisponible ».

### Client API (`src/services/api.ts`)

- URL de base lue depuis `VITE_API_BASE_URL` (défaut `http://127.0.0.1:8000`) ;
- sérialisation triée et déterministe des paramètres, omission des valeurs `undefined`/`null`/vides ;
- timeout 15 s via `AbortController`, propagation de l'annulation externe (TanStack Query) ;
- lecture des erreurs structurées `{error: {code, message, details}}` → `ApiError(status, code, message, details)` ;
- messages compréhensibles pour `MONGODB_UNAVAILABLE`, `NO_ACTIVE_RUN`, `ZONE_NOT_FOUND`, `TIMEOUT`, `NETWORK_ERROR`.

### Endpoints consommés

| Endpoint | Usage frontend |
|---|---|
| `GET /health` | Statut API/MongoDB/Redis dans l'en-tête et indicateur de cache |
| `GET /api/v1/meta/runs?limit=20` | Run actif affiché dans l'en-tête (`status=SUCCEEDED`) |
| `GET /api/v1/zones` | Référentiel zones/boroughs pour filtres et libellés |
| `GET /api/v1/analytics/overview` | Vue Overview (KPI, comparaison D-12) |
| `GET /api/v1/analytics/demand` | Vue Demand (série, zones, borough, heatmap) |
| `GET /api/v1/analytics/performance` | Vue Performance (courante + période précédente) |
| `GET /api/v1/analytics/od-flows` | Vue OD Flows (tableau paginé, `limit` 1..500, `page` 1..100) |
| `GET /api/v1/analytics/forecast` | Vue Forecast (série horaire 24 h par zone, `zone_id`, journée cible, `model_version` optionnel, provenance, avertissements 2025≠2026) |

## 5. Vues et fonctionnalités

### Layout global

- En-tête : titre, statut API/MongoDB/Redis et run actif (`meta/runs`) ;
- navigation 5 vues ;
- filtre global de période (`from`/`to` ISO `YYYY-MM-DD`, max 31 jours inclus, validation locale avant appel) ;
- barre de provenance sur chaque vue : `dataset_version`, `run_id`, période, `generated_at`, fuseau, indicateur discret `meta.cached` (`Cache Redis · hit` / `MongoDB · cache miss` / `MongoDB · cache indisponible`) ;
- bandeau « Demande observée » reprenant `meta.warnings` et rappelant que les courses ne sont pas la demande non satisfaite.

### Overview (`/overview`)

- KPI : courses observées, trajets performance, durée/distance/vitesse moyennes, trajets flaggés, médiane de durée (toujours « Indisponible », D-07), zones actives (si la demande de la période est disponible) ;
- évolution des pickups observés (série `demand`, granularité horaire si période ≤ 2 jours, sinon journalière) ;
- comparaison avec la période précédente de même durée : valeurs absolues toujours affichées ; D-12 respectée (`REFERENCE_ZERO` → aucun pourcentage ; `REFERENCE_BELOW_THRESHOLD_20` → pourcentage masqué, valeurs absolues conservées) ;
- répartition par borough.

### Demand Intelligence (`/demand`)

- filtres : zone de pickup, borough, granularité `hour`/`day` (intersection zone ∩ borough, période globale) ;
- série temporelle, top 10 zones, répartition par borough ;
- heatmap date × heure uniquement avec la granularité horaire et des lignes horaires ; sinon message explicite « non applicable » ;
- KPI pickups, zones actives, créneaux, pic par créneau ;
- avertissement si requête horaire volumineuse sans filtre sur une période > 3 jours.

### Operational Performance (`/performance`)

- filtres : zone de pickup, borough, granularité, métrique affichée ;
- KPI avec dénominateurs visibles : durée/distance divisées par `trip_count`, vitesse divisée par `speed_valid_count` ; `null` → « Indisponible » ; jamais de moyenne de moyennes ;
- série temporelle pondérée par créneau, top 10 zones ;
- comparaison avec la période précédente (même durée) : écarts descriptifs masqués si la période de référence contient moins de 20 trajets ; état vide explicite si la période précédente n'a pas de données (cas réel pour janvier 2025, aucune donnée 2024 dans le périmètre actif).

### OD Flows (`/od-flows`)

- filtres : origine, destination, lignes par page (25/50/100/200/500), tri de la page courante ;
- une seule page demandée à l'API ; pagination précédente/suivante bornée par `meta.pagination` et `page` 1..100 ;
- tableau période / origine / destination / volume et KPI de page (lignes affichées, volume de la page, total de flux, page courante) ;
- état vide explicite si aucun flux.

### Forecast (`/forecast`)

- sélection de la zone (défaut 161) et de la journée cible de 24 h (défaut `2025-11-01`, fenêtre publiée ; `min`/`max` = bornes du dataset 2025) ; le filtre de période globale n'est pas appliqué ;
- série Recharts 24 h : pickups prédits vs demande observée de la même journée ; une heure sans observation reste vide (« Aucune observation »), jamais zéro ;
- KPI : total prédit sur 24 h, pic horaire prédit, nombre d'heures, MAE rétrospective calculée sur les seules heures observées ;
- provenance : `model_version`, `model_type`, `forecast_origin`, `forecast_timestamp`, horizon 1→24 h, `dataset_version`, `run_id` ;
- mention obligatoire affichée en tête de vue : « Les prévisions reposent sur les données historiques disponibles de 2025. Elles ne représentent pas une estimation de la demande actuelle de 2026. » ;
- états : chargement, vide explicite si aucune prévision publiée pour la journée/zone, erreur avec « Réessayer », comparaison observée indisponible sans masquer la prévision.

### États et erreurs

Chaque vue gère : chargement, succès, erreur avec bouton « Réessayer », état vide explicite, valeurs nulles/partielles. Les erreurs sont affichées en clair (jamais de page vide silencieuse). Un `ErrorBoundary` couvre les erreurs de rendu.

## 6. Tests et vérifications

```bash
cd frontend
npm run lint        # ESLint 9
npm test            # Vitest + Testing Library (jsdom)
npm run build       # TypeScript strict + build production
npm run test:real   # vérification navigateur (fixture E2E déterministe isolée par défaut)
node scripts/analyze-bundle.mjs        # budgets de taille du build production
node scripts/measure-frontend-perf.mjs # mesure de chargement (preview production)
```

- **Tests unitaires et d'intégration frontend** : 6 fichiers, **45 tests** — client API (sérialisation, erreurs, timeout, annulation, URL forecast), formatage (null → indisponible, dates, D-12), validation de période, agrégations pondérées (dénominateurs, pas de moyenne de moyennes, heatmap), utilitaires forecast (mention 2025≠2026, jointure sans zéro inventé, MAE sur heures observées, provenance), parcours intégré (navigation 5 vues, filtres transmis, pagination OD, erreur + retry, état vide, période invalide, vue Forecast avec provenance/zone/état vide/erreur).
- **Vérification réelle** (`npm run test:real`, `scripts/verify-real-backend.mjs`) : paramétrable par `FRONTEND_URL`, `VITE_API_BASE_URL`, `EVIDENCE_DIR`, `MONGODB_DB` et Chromium Playwright (`PLAYWRIGHT_CHROMIUM_EXECUTABLE` ou `~/.cache/ms-playwright`). Depuis la Mission 014.1, la procédure locale/CI utilise la **fixture E2E déterministe isolée** (`scripts/seed_e2e_fixture.py`, base `nyc_mobility_e2e_<uuid>`, préfixe Redis unique, aucune lecture/écriture de `nyc_mobility`) via `scripts/run_e2e_local.sh` ; le script vérifie `/health`, le cache Redis (`meta.cached=true` au second appel), l'endpoint `forecast` réel (24 lignes, horizons 1..24, origine `2025-10-31T23:00`, modèle `seasonal_blend_v1`, avertissement 2025≠2026, cache hit, modèle inconnu → 404 `FORECAST_NOT_FOUND`), les 5 vues, le filtre zone + heatmap horaire, la pagination OD réelle, la vue Forecast (série 24 h, provenance, zone 161, tableau 24 lignes), **les états d'erreur 503 + retry, les périodes vides, les valeurs `null` et l'absence d'observation Forecast**, l'absence de débordement horizontal desktop/tablette/mobile et l'absence d'erreurs console/page ; il produit les captures (15 PNG) et `real-backend-verification.json` dans `EVIDENCE_DIR` (rapport et logs même en échec).

Résultats observés au 2026-12-31 (Mission 014.1) : lint 0 problème, 45/45 tests, build production OK, budgets bundle 6/6 PASS, 30/30 vérifications E2E locales passées sur fixture déterministe (`../reports/evidence/mission014-1/e2e-local/`, 15 captures, 0 erreur console/page), 5 routes mesurées (`../reports/evidence/mission014-1/frontend-load-measure.json`). Le job CI `e2e` a été ajouté et validé en YAML localement ; son premier run GitHub Actions reste à observer après le commit/push du 2027-01-01.

## 7. Limites connues

- prévisions **rétrospectives 2025 uniquement** (fenêtre publiée : cibles `2025-11-01`, origine `2025-10-31T23:00`) : aucune prévision 2026, la mention obligatoire 2025≠2026 est affichée ; zones à faible volume et mois de décembre moins précis (voir rapport Mission 014) ;
- `median_duration_min` toujours `null` (D-07) : affiché « Indisponible », jamais inventé ;
- pas de tri serveur sur OD Flows (l'API n'expose pas de paramètre `sort`) : le tri s'applique à la page courante, l'ordre natif de l'API est conservé par défaut ;
- données 2024 absentes du périmètre actif : les comparaisons avec la période précédente sur janvier 2025 affichent un état vide explicite ;
- pas de service frontend/API dans Docker Compose (démarrage local en deux processus loopback) ;
- chunk graphique `charts` encore le plus volumineux (437,99 kB / 116,61 kB gzip) mais sous budget (≤ 460 kB / 125 kB gzip) ; toute nouvelle dépendance graphique doit respecter `scripts/analyze-bundle.mjs` en CI ; aucune fonctionnalité retirée pour réduire le bundle ;
- mesure de chargement locale (preview production, contexte neuf) indicative : `ready_ms` médian 677–977 ms selon la vue, FCP 148–196 ms ; non représentative d'un réseau réel ;
- pas d'authentification (l'API est en lecture seule sur loopback, D-15) ;
- CI : job `frontend` (lint, tests, build, budgets bundle) sans service externe ; job `e2e` ajouté en Mission 014.1 (MongoDB 8/Redis 8 éphémères, fixture déterministe, 22 intégrations opt-in, E2E 30 contrôles, artefacts en échec) — premier run GitHub à observer après le push du 2027-01-01 (R-001 `DEFERRED`).

## 8. Documentation liée

- Rapports de mission : `../docs/reviews/mission013-dashboard-foundation-report.md`, `../docs/reviews/mission014-forecasting-report.md`
- Architecture frontend et démarrage : `../docs/16-frontend-dashboard.md`
- Contrats API : `../docs/06-data-schemas-and-api.md`, `../src/api/README.md`
- Preuves et captures : `../reports/evidence/mission013/`, `../reports/evidence/mission014/`, `../reports/evidence/mission014-1/e2e-local/` (E2E 30/30), `../reports/evidence/mission014-1/frontend-bundle-*.json`, `../reports/evidence/mission014-1/frontend-load-measure.json`
