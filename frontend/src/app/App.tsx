import { lazy, Suspense } from "react";
import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";

import { PeriodFilter } from "../components/PeriodFilter";
import { LoadingState } from "../components/StatePanel";
import { SystemStatus } from "../components/SystemStatus";
import { ErrorBoundary } from "./ErrorBoundary";
import { GlobalPeriodProvider } from "./GlobalPeriodProvider";
import { queryClient } from "./queryClient";

const OverviewPage = lazy(() =>
  import("../features/overview/OverviewPage").then((module) => ({
    default: module.OverviewPage,
  })),
);
const DemandPage = lazy(() =>
  import("../features/demand/DemandPage").then((module) => ({
    default: module.DemandPage,
  })),
);
const PerformancePage = lazy(() =>
  import("../features/performance/PerformancePage").then((module) => ({
    default: module.PerformancePage,
  })),
);
const OdFlowsPage = lazy(() =>
  import("../features/od-flows/OdFlowsPage").then((module) => ({
    default: module.OdFlowsPage,
  })),
);
const ForecastPage = lazy(() =>
  import("../features/forecast/ForecastPage").then((module) => ({
    default: module.ForecastPage,
  })),
);

const NAV_ITEMS = [
  { to: "/overview", label: "Overview", end: false },
  { to: "/demand", label: "Demand Intelligence", end: false },
  { to: "/performance", label: "Operational Performance", end: false },
  { to: "/od-flows", label: "OD Flows", end: false },
  { to: "/forecast", label: "Forecast", end: false },
];

export function AppShell() {
  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header__brand">
          <span className="app-header__eyebrow">NYC Urban Mobility Intelligence</span>
          <h1 className="app-header__title">Dashboard mobilité — Yellow Taxi 2025</h1>
          <p className="app-header__subtitle">
            Demande observée, performance opérationnelle, flux
            origine-destination et prévisions horaires à partir des agrégats
            analytiques publiés.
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
        <Suspense
          fallback={
            <div className="page">
              <LoadingState label="Chargement de la vue…" />
            </div>
          }
        >
          <Routes>
            <Route path="/" element={<Navigate to="/overview" replace />} />
            <Route path="/overview" element={<OverviewPage />} />
            <Route path="/demand" element={<DemandPage />} />
            <Route path="/performance" element={<PerformancePage />} />
            <Route path="/od-flows" element={<OdFlowsPage />} />
            <Route path="/forecast" element={<ForecastPage />} />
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
        </Suspense>
      </main>

      <footer className="app-footer">
        <span>
          Données Yellow Taxi 2025 · API FastAPI en lecture seule · Les volumes
          représentent la demande observée, pas la demande non satisfaite.
        </span>
        <span>
          Prévisions horaires 2025 (D-11) : rétrospectives, non représentatives
          de la demande 2026.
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
