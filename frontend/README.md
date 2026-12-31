# Frontend — NYC Urban Mobility Intelligence

Dashboard React / TypeScript strict / Vite / Recharts consommant l'API FastAPI en lecture seule du projet. Quatre vues : **Overview**, **Demand Intelligence**, **Operational Performance**, **OD Flows**.

> **Demande observée** : les volumes affichés sont les courses enregistrées, jamais la demande non satisfaite.
> **Prévisions** : non disponibles dans ce MVP (D-11 non implémentée) ; `GET /api/v1/analytics/forecast` renvoie `404` et n'est pas présenté comme disponible.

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

Le build de production a été exécuté avec succès (`dist/index.html`, CSS ~14,9 kB, JS ~855 kB / 250 kB gzip — Recharts inclus). Un avertissement de taille de chunk (> 500 kB) subsiste ; aucune optimisation de découpage n'a été ajoutée dans cette mission.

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
    │   ├── App.tsx             # shell, navigation 4 vues, routes React Router
    │   ├── queryClient.ts      # QueryClient TanStack Query
    │   ├── GlobalPeriodProvider.tsx / PeriodContext.ts
    │   └── ErrorBoundary.tsx
    ├── components/             # Badge, ChartCard, KpiCard, Notice, PeriodFilter,
    │                           # ProvenanceBar, StatePanel, SystemStatus
    ├── features/
    │   ├── overview/OverviewPage.tsx
    │   ├── demand/DemandPage.tsx
    │   ├── performance/PerformancePage.tsx
    │   └── od-flows/OdFlowsPage.tsx
    ├── hooks/
    │   ├── useApiQueries.ts    # hooks TanStack Query par endpoint
    │   └── useGlobalPeriod.ts
    ├── services/api.ts         # client HTTP centralisé, erreurs, timeout, annulation
    ├── types/api.ts            # types explicites alignés sur src/schemas/api.py
    ├── utils/
    │   ├── dates.ts            # validation période, période précédente
    │   ├── format.ts           # formatage FR, null -> « Indisponible », D-12
    │   ├── series.ts           # agrégations additives/pondérées, heatmap
    │   └── chart.ts            # palette et constantes Recharts
    ├── styles/global.css       # tokens CSS, responsive, thème sobre
    └── tests/                  # setup + tests Vitest / Testing Library
```

### Choix techniques

- **React 19 + TypeScript 5.9 strict + Vite 7** : stack imposée D-09, typage explicite des contrats réels, build rapide.
- **Recharts 3** : graphiques déclaratifs pour séries temporelles, barres, répartition et comparaisons.
- **React Router 7** : navigation entre les 4 vues avec URL propres (`/overview`, `/demand`, `/performance`, `/od-flows`).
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

`forecast` n'est pas appelé : l'endpoint n'existe pas (404) et la vue Forecast est hors périmètre de cette mission.

## 5. Vues et fonctionnalités

### Layout global

- En-tête : titre, statut API/MongoDB/Redis et run actif (`meta/runs`) ;
- navigation 4 vues ;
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

### États et erreurs

Chaque vue gère : chargement, succès, erreur avec bouton « Réessayer », état vide explicite, valeurs nulles/partielles. Les erreurs sont affichées en clair (jamais de page vide silencieuse). Un `ErrorBoundary` couvre les erreurs de rendu.

## 6. Tests et vérifications

```bash
cd frontend
npm run lint        # ESLint 9
npm test            # Vitest + Testing Library (jsdom)
npm run build       # TypeScript strict + build production
npm run test:real   # vérification navigateur contre API + MongoDB + Redis réels
```

- **Tests unitaires et d'intégration frontend** : 5 fichiers, **36 tests** — client API (sérialisation, erreurs, timeout, annulation), formatage (null → indisponible, dates, D-12), validation de période, agrégations pondérées (dénominateurs, pas de moyenne de moyennes, heatmap), parcours intégré (navigation 4 vues, filtres transmis, pagination OD, erreur + retry, état vide, période invalide).
- **Vérification réelle** (`npm run test:real`, `scripts/verify-real-backend.mjs`) : nécessite l'API sur `127.0.0.1:8000`, le frontend sur `127.0.0.1:5173` et Chromium Playwright dans `~/.cache/ms-playwright` (ou `PLAYWRIGHT_CHROMIUM_EXECUTABLE`). Le script vérifie `/health`, le cache Redis (`meta.cached=true` au second appel), `forecast` 404, les 4 vues, le filtre zone + heatmap horaire, la pagination OD réelle, l'absence de débordement horizontal desktop/tablette/mobile et l'absence d'erreurs console/page ; il produit les captures et `reports/evidence/mission013/real-backend-verification.json`.

Résultats observés au 2026-12-31 : lint 0 problème, 36/36 tests, build production OK, 17/17 vérifications réelles passées, captures dans `reports/evidence/mission013/`.

## 7. Limites connues

- `forecast` absent (D-11 non implémentée) : aucune vue Forecast ni prévision ;
- `median_duration_min` toujours `null` (D-07) : affiché « Indisponible », jamais inventé ;
- pas de tri serveur sur OD Flows (l'API n'expose pas de paramètre `sort`) : le tri s'applique à la page courante, l'ordre natif de l'API est conservé par défaut ;
- données 2024 absentes du périmètre actif : les comparaisons avec la période précédente sur janvier 2025 affichent un état vide explicite ;
- pas de service frontend/API dans Docker Compose (démarrage local en deux processus loopback) ;
- pas de découpage de bundle (avertissement Vite > 500 kB) ;
- pas d'authentification (l'API est en lecture seule sur loopback, D-15) ;
- CI : job frontend ajouté (lint, tests, build) sans services externes ; la vérification réelle navigateur reste locale et opt-in.

## 8. Documentation liée

- Rapport de mission : `../docs/reviews/mission013-dashboard-foundation-report.md`
- Architecture frontend et démarrage : `../docs/16-frontend-dashboard.md`
- Contrats API : `../docs/06-data-schemas-and-api.md`, `../src/api/README.md`
- Preuves et captures : `../reports/evidence/mission013/`
