# Dashboard frontend — architecture, démarrage et périmètre

**État au 2026-12-31 (Mission 013)** — dashboard React/TypeScript/Recharts implémenté dans `frontend/`, consommant l'API FastAPI en lecture seule. Guide opérationnel détaillé : [`../frontend/README.md`](../frontend/README.md). Rapport de mission : [`reviews/mission013-dashboard-foundation-report.md`](reviews/mission013-dashboard-foundation-report.md).

## 1. Position dans l'architecture

```mermaid
flowchart LR
    MONGO[(MongoDB\nagrégats analytiques)] --> API["API FastAPI\n127.0.0.1:8000"]
    REDIS[(Redis\ncache-aside)] <--> API
    API -->|"GET /health\nGET /api/v1/meta/runs\nGET /api/v1/zones\nGET /api/v1/analytics/*"| FE["Dashboard React/TS\n127.0.0.1:5173"]
    FE --> V["4 vues\nOverview · Demand · Performance · OD Flows"]
```

- Le frontend ne contacte **jamais** MongoDB ni Redis directement ; il consomme uniquement les 7 endpoints GET de l'API.
- Aucun changement de contrat API n'a été nécessaire ; les types TypeScript (`frontend/src/types/api.ts`) reflètent `src/schemas/api.py`.
- CORS backend déjà limité à `http://127.0.0.1:5173` et `http://localhost:5173` (méthodes `GET`/`OPTIONS`, en-tête `Content-Type`, sans credentials).
- `forecast` n'est pas implémenté (`404 NOT_FOUND`) et n'est pas présenté comme disponible.

## 2. Organisation du code

| Couche | Chemin | Responsabilité |
|---|---|---|
| Shell applicatif | `frontend/src/app/` | `App.tsx` (routes, navigation, header/footer), `GlobalPeriodProvider` (période globale), `queryClient.ts` (TanStack Query), `ErrorBoundary` |
| Vues métier | `frontend/src/features/{overview,demand,performance,od-flows}/` | Une page par vue, filtres locaux, graphiques Recharts, états |
| Composants | `frontend/src/components/` | KpiCard, ChartCard, Notice, Badge, ProvenanceBar, PeriodFilter, SystemStatus, StatePanel |
| Accès données | `frontend/src/services/api.ts`, `frontend/src/hooks/useApiQueries.ts` | Client HTTP centralisé (URL, params triés, timeout 15 s, `ApiError`, annulation) et hooks TanStack Query |
| Types | `frontend/src/types/api.ts` | Enveloppe `{meta, filters, data}`, lignes analytiques, `Pagination`, `PeriodComparison`, erreurs, `/health` |
| Utilitaires | `frontend/src/utils/` | Validation période (`dates.ts`), formatage FR et D-12 (`format.ts`), agrégations pondérées/heatmap (`series.ts`), palette (`chart.ts`) |
| Styles | `frontend/src/styles/global.css` | Tokens CSS, grille responsive, thème sobre, aucun framework UI |
| Tests | `frontend/src/tests/` | 5 fichiers Vitest / Testing Library (jsdom) |

### Règles de calcul

- Les KPI globaux proviennent directement de l'API (`overview`, `performance`).
- Pour les séries et répartitions, le frontend additionne les volumes et recalcule des moyennes **pondérées** uniquement depuis les champs exposés : durée/distance = `sum_* / trip_count`, vitesse = `sum_speed_mph / speed_valid_count`. Jamais de moyenne de moyennes.
- `median_duration_min` toujours `null` (D-07) → « Indisponible ».
- `null` n'est jamais converti en zéro (formatage « Indisponible »).
- D-12 : `variation_pct_masked=true` → pourcentage masqué, valeurs absolues conservées ; `REFERENCE_ZERO` → aucun pourcentage ; le détail est affiché dans la carte de comparaison.
- OD Flows : une seule page chargée (`limit` 1..500, `page` 1..100) ; le tri s'applique aux lignes de la page courante car l'API n'expose pas de paramètre de tri.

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
| `npm test` | Vitest + Testing Library | 36 tests / 5 fichiers |
| `npm run build` | `tsc --noEmit && vite build` | `dist/` production |
| `npm run test:real` | Playwright headless contre API/MongoDB/Redis réels | 17 vérifications + captures `reports/evidence/mission013/` |

La CI GitHub Actions ajoute un job `frontend` (`npm ci`, `npm run lint`, `npm test`, `npm run build`) sans service externe. La vérification navigateur réelle (`test:real`) reste locale/opt-in.

## 5. Limites et évolutions hors périmètre

- Prévision (D-11) et vue Forecast non implémentées ;
- pas de service Docker frontend/API dans Compose ;
- pas de tri serveur OD (contrat API inchangé) ;
- pas de code-splitting du bundle (avertissement Vite > 500 kB) ;
- pas d'authentification ; l'API reste en lecture seule sur loopback ;
- aucune donnée fictive, aucun calcul analytique dupliqué, aucune écriture MongoDB/Redis/HDFS.
