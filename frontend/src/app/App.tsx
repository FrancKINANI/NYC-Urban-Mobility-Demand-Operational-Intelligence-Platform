import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";

import { PeriodFilter } from "../components/PeriodFilter";
import { SystemStatus } from "../components/SystemStatus";
import { DemandPage } from "../features/demand/DemandPage";
import { OdFlowsPage } from "../features/od-flows/OdFlowsPage";
import { OverviewPage } from "../features/overview/OverviewPage";
import { PerformancePage } from "../features/performance/PerformancePage";
import { ErrorBoundary } from "./ErrorBoundary";
import { GlobalPeriodProvider } from "./GlobalPeriodProvider";
import { queryClient } from "./queryClient";

const NAV_ITEMS = [
  { to: "/overview", label: "Overview", end: false },
  { to: "/demand", label: "Demand Intelligence", end: false },
  { to: "/performance", label: "Operational Performance", end: false },
  { to: "/od-flows", label: "OD Flows", end: false },
];

export function AppShell() {
  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header__brand">
          <span className="app-header__eyebrow">NYC Urban Mobility Intelligence</span>
          <h1 className="app-header__title">Dashboard mobilité — Yellow Taxi 2025</h1>
          <p className="app-header__subtitle">
            Demande observée, performance opérationnelle et flux origine-destination
            à partir des agrégats analytiques publiés.
          </p>
        </div>
        <SystemStatus />
      </header>

      <nav className="app-nav" aria-label="Navigation principale">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              `app-nav__link${isActive ? " app-nav__link--active" : ""}`
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>

      <section className="global-filter" aria-label="Filtres globaux">
        <PeriodFilter />
      </section>

      <main className="app-main">
        <Routes>
          <Route path="/" element={<Navigate to="/overview" replace />} />
          <Route path="/overview" element={<OverviewPage />} />
          <Route path="/demand" element={<DemandPage />} />
          <Route path="/performance" element={<PerformancePage />} />
          <Route path="/od-flows" element={<OdFlowsPage />} />
          <Route
            path="*"
            element={
              <div className="page">
                <div className="state-panel state-panel--empty">
                  <div>
                    <strong>Page introuvable</strong>
                    <p>Utilisez la navigation pour revenir à une vue du dashboard.</p>
                  </div>
                </div>
              </div>
            }
          />
        </Routes>
      </main>

      <footer className="app-footer">
        <span>
          Données Yellow Taxi 2025 · API FastAPI en lecture seule · Les volumes
          représentent la demande observée, pas la demande non satisfaite.
        </span>
        <span>
          Prévisions : non disponibles dans ce MVP (D-11 non implémentée).
        </span>
      </footer>
    </div>
  );
}

export function App({ client = queryClient }: { client?: QueryClient } = {}) {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={client}>
        <GlobalPeriodProvider>
          <BrowserRouter>
            <AppShell />
          </BrowserRouter>
        </GlobalPeriodProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}
