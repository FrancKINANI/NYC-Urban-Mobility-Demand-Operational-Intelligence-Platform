# Dashboard frontend — architecture, démarrage et périmètre

**État au 2026-12-31 (Missions 013–014, complété Mission 014.1)** — dashboard React/TypeScript/Recharts implémenté dans `frontend/`, 5 vues (Overview, Demand Intelligence, Operational Performance, OD Flows, Forecast), consommant l'API FastAPI en lecture seule. Guide opérationnel détaillé : [`../frontend/README.md`](../frontend/README.md). Rapports : [`reviews/mission013-dashboard-foundation-report.md`](reviews/mission013-dashboard-foundation-report.md), [`reviews/mission014-forecasting-report.md`](reviews/mission014-forecasting-report.md), [`reviews/mission014-1-final-report.md`](reviews/mission014-1-final-report.md).

## 1. Position dans l'architecture

```mermaid
flowchart LR
    MONGO[(MongoDB\nagrégats analytiques)] --> API["API FastAPI\n127.0.0.1:8000"]
    REDIS[(Redis\ncache-aside)] <--> API
    API -->|"GET /health\nGET /api/v1/meta/runs\nGET /api/v1/zones\nGET /api/v1/analytics/*"| FE["Dashboard React/TS\n127.0.0.1:5173"]
    FE --> V["5 vues\nOverview · Demand · Performance · OD Flows · Forecast"]
```

- Le frontend ne contacte **jamais** MongoDB ni Redis directement ; il consomme uniquement les endpoints GET de l'API (8 endpoints, dont `forecast` depuis la Mission 014).
- Les types TypeScript (`frontend/src/types/api.ts`) reflètent `src/schemas/api.py`, y compris `ForecastRow`/`ForecastEnvelope` (Mission 014) ; aucune évolution silencieuse de contrat.
- CORS backend déjà limité à `http://127.0.0.1:5173` et `http://localhost:5173` (méthodes `GET`/`OPTIONS`, en-tête `Content-Type`, sans credentials).
- `forecast` est implémenté depuis la Mission 014 (`GET /api/v1/analytics/forecast`, cache Redis, 404 `FORECAST_NOT_FOUND` si aucune prévision publiée) et présenté avec la mention obligatoire 2025 ≠ 2026.

## 2. Organisation du code

| Couche | Chemin | Responsabilité |
|---|---|---|
| Shell applicatif | `frontend/src/app/` | `App.tsx` (routes, navigation, header/footer), `GlobalPeriodProvider` (période globale), `queryClient.ts` (TanStack Query), `ErrorBoundary` |
| Vues métier | `frontend/src/features/{overview,demand,performance,od-flows,forecast}/` | Une page par vue, filtres locaux, graphiques Recharts, états ; `ForecastPage` (série 24 h + comparaison observée, provenance, mention 2025≠2026) |
| Composants | `frontend/src/components/` | KpiCard, ChartCard, Notice, Badge, ProvenanceBar, PeriodFilter, SystemStatus, StatePanel |
| Accès données | `frontend/src/services/api.ts`, `frontend/src/hooks/useApiQueries.ts` | Client HTTP centralisé (URL, params triés, timeout 15 s, `ApiError`, annulation) et hooks TanStack Query |
| Types | `frontend/src/types/api.ts` | Enveloppe `{meta, filters, data}`, lignes analytiques dont `ForecastRow`, `Pagination`, `PeriodComparison`, erreurs, `/health` |
| Utilitaires | `frontend/src/utils/` | Validation période (`dates.ts`), formatage FR et D-12 (`format.ts`), agrégations pondérées/heatmap (`series.ts`), série de prévision + comparaison sans zéro inventé et mention 2025≠2026 (`forecast.ts`), palette (`chart.ts`) |
| Styles | `frontend/src/styles/global.css` | Tokens CSS, grille responsive, thème sobre, aucun framework UI |
| Tests | `frontend/src/tests/` | 6 fichiers Vitest / Testing Library (jsdom), 45 tests |

### Règles de calcul

- Les KPI globaux proviennent directement de l'API (`overview`, `performance`).
- Pour les séries et répartitions, le frontend additionne les volumes et recalcule des moyennes **pondérées** uniquement depuis les champs exposés : durée/distance = `sum_* / trip_count`, vitesse = `sum_speed_mph / speed_valid_count`. Jamais de moyenne de moyennes.
- `median_duration_min` toujours `null` (D-07) → « Indisponible ».
- `null` n'est jamais converti en zéro (formatage « Indisponible »).
- D-12 : `variation_pct_masked=true` → pourcentage masqué, valeurs absolues conservées ; `REFERENCE_ZERO` → aucun pourcentage ; le détail est affiché dans la carte de comparaison.
- OD Flows : une seule page chargée (`limit` 1..500, `page` 1..100) ; le tri s'applique aux lignes de la page courante car l'API n'expose pas de paramètre de tri.
- Forecast : journée cible de 24 h (défaut `2025-11-01`, fenêtre publiée), zone sélectionnée (défaut 161), jointure prévision + demande observée de la même journée ; une heure sans observation reste `null`/« Aucune observation », jamais zéro ; MAE rétrospective calculée uniquement sur les heures observées ; provenance modèle/type/origine/horizon/dataset/run ; mention obligatoire « Les prévisions reposent sur les données historiques disponibles de 2025. Elles ne représentent pas une estimation de la demande actuelle de 2026. » ; le filtre de période globale ne s'applique pas à cette vue.

## 3. Démarrage

### 3.1 Backend seul (terminal 1)

```bash
.venv/bin/python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

### 3.2 Frontend seul (terminal 2)

```bash
cd frontend
npm ci
npm run dev
# http://127.0.0.1:5173
```

Configuration : `frontend/.env.local` (optionnel) avec `VITE_API_BASE_URL=http://127.0.0.1:8000` (défaut). Le serveur Vite est lié à `127.0.0.1:5173` avec `strictPort: true` ; ne pas l'exposer sur `0.0.0.0`.

### 3.3 Démarrage combiné

`docker-compose.dev.yml` ne contient pas de service API ni frontend : lancer MongoDB/Redis via Compose si nécessaire, puis l'API et Vite en deux processus loopback comme ci-dessus. Aucun port interne supplémentaire n'est exposé (D-15).

## 4. Tests, build et CI

| Commande | Portée | Résultat attendu |
|---|---|---|
| `npm run lint` | ESLint 9 + TypeScript + React Hooks | 0 problème |
| `npm test` | Vitest + Testing Library | 45 tests / 6 fichiers |
| `npm run build` | `tsc --noEmit && vite build` | 13 chunks JS, entrée 15,00 kB (5,55 kB gzip), `charts` 437,99 kB (116,61 kB gzip), total 866,66 kB (258,36 kB gzip) |
| `node scripts/analyze-bundle.mjs` | Budgets de taille du build (`dist/assets/*.js`) | **6/6 budgets PASS** (entrée ≤ 60 kB, chunk graphique ≤ 460 kB / 125 kB gzip, page ≤ 20 kB, total ≤ 900 kB / 275 kB gzip) |
| `npm run test:real` | Playwright headless sur fixture E2E déterministe isolée (`scripts/seed_e2e_fixture.py`, base `nyc_mobility_e2e_*`, préfixe Redis unique) | **30 contrôles PASS** + 15 captures (`EVIDENCE_DIR` configurable, défaut `reports/evidence/e2e/`, preuve locale `reports/evidence/mission014-1/e2e-local/`) |
| `node scripts/measure-frontend-perf.mjs` | Mesure de chargement (preview production, 5 routes × 5 itérations, contexte navigateur neuf 1440×1000) | `ready_ms` médian 677–977 ms, FCP 148–196 ms, JS décodé ~834 kB sur les vues avec graphiques (`reports/evidence/mission014-1/frontend-load-measure.json`) |

**Budgets de bundle (Mission 014.1, Lot 6)** : `frontend/scripts/analyze-bundle.mjs` mesure les fichiers `dist/assets/*.js` et vérifie 6 seuils versionnés (unités 1000 octets) : entrée ≤ 60 kB, chunk graphique (`charts-*.js`) ≤ 460 kB et ≤ 125 kB gzip, page de vue ≤ 20 kB, total JS ≤ 900 kB et ≤ 275 kB gzip. Avant `manualChunks` Vite : entrée 302,93 kB (95,64 kB gzip), `chart` 412,06 kB (118,33 kB gzip), total 871,78 kB (266,70 kB gzip) → échec du budget d'entrée (`frontend-bundle-baseline.json`). Après découpage `manualChunks` (`charts`, `react`, `router`, `query`, `vendor`, pages lazy) : entrée **15,00 kB (5,55 kB gzip)**, `charts` 437,99 kB (116,61 kB gzip), `react` 222,26 kB, `vendor` 70,44 kB, `router` 38,73 kB, `query` 33,68 kB, pages 6,40–9,50 kB, total 866,66 kB (258,36 kB gzip) → 6/6 PASS (`frontend-bundle-after.json`). Aucune fonctionnalité retirée ; La CI GitHub Actions exécute `npm ci`, `npm run lint`, `npm test`, `npm run build` puis `node scripts/analyze-bundle.mjs` dans le job `frontend` sans service externe. Le job `e2e` (ajouté en Mission 014.1) démarre MongoDB 8/Redis 8 éphémères, seed la fixture, exécute les 22 intégrations opt-in puis l'E2E Playwright et uploade les artefacts en cas d'échec ; son premier run GitHub `53087975299` est vert (22 intégrations opt-in + E2E 30/30, 2027-01-01). La vérification navigateur réelle (`test:real`) reste exécutable localement/opt-in.

## 5. Limites et évolutions hors périmètre

- Prévisions D-11 publiées **rétrospectives 2025** uniquement (origine 2025-10-31T23:00, cibles 2025-11-01) : aucune prévision 2026, mention obligatoire affichée ; une journée sans prévision publiée affiche un état vide explicite ;
- pas de service Docker frontend/API dans Compose ;
- pas de tri serveur OD (contrat API inchangé) ;
- découpage par routes (`React.lazy` + `Suspense`) et `manualChunks` en place ; chunk graphique `charts` 437,99 kB (116,61 kB gzip) sous budget (≤ 460 kB / 125 kB gzip) mais toujours le plus volumineux, surveillé par `analyze-bundle.mjs` et l'étape CI ;
- chargement mesuré sur build production local (5 itérations, contexte neuf) : `ready_ms` médian 677–977 ms selon la vue, FCP 148–196 ms, ~834 kB de JS décodé sur les vues avec graphiques ; mesure indicative non comparable à un réseau réel ;
- pas d'authentification ; l'API reste en lecture seule sur loopback ;
- aucune donnée fictive, aucun calcul analytique dupliqué, aucune écriture MongoDB/Redis/HDFS.
