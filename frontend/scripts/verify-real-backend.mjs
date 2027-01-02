import { existsSync } from "node:fs";
import { mkdir, readdir, writeFile } from "node:fs/promises";
import { homedir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "playwright-core";

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(__dirname, "..", "..");
const FRONTEND_URL = process.env.FRONTEND_URL ?? "http://127.0.0.1:5173";
const API_URL = process.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
const OUT_DIR = process.env.EVIDENCE_DIR
  ? resolve(process.env.EVIDENCE_DIR)
  : join(ROOT, "reports", "evidence", "e2e");
const EXPECTED_MODEL_VERSION =
  process.env.EXPECTED_FORECAST_MODEL_VERSION ?? "seasonal_blend_v1";
const EXPECTED_MODEL_TYPE =
  EXPECTED_MODEL_VERSION === "seasonal_blend_v2"
    ? "seasonal_two_lag_blend"
    : "seasonal_profile_blend";

// État partagé pour produire un rapport et des artefacts même en cas d'échec.
const state = {
  results: [],
  consoleErrors: [],
  pageErrors: [],
  apiChecks: {},
  executablePath: null,
  browser: null,
  context: null,
  page: null,
  tracingStarted: false,
};

async function findChromiumExecutable() {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE) {
    return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
  }
  // Playwright 1.66 installe Chrome for Testing sous chrome-linux64/chrome et
  // Chrome Headless Shell sous chrome-headless-shell-linux64/ ; les anciennes
  // révisions utilisaient chrome-linux/chrome et chrome-linux/headless_shell.
  const defaultExecutable = chromium.executablePath();
  if (existsSync(defaultExecutable)) {
    return defaultExecutable;
  }
  const cache = join(homedir(), ".cache", "ms-playwright");
  const entries = await readdir(cache);
  const candidates = [];
  for (const entry of entries.sort().reverse()) {
    if (entry.startsWith("chromium_headless_shell-")) {
      candidates.push(
        join(cache, entry, "chrome-headless-shell-linux64", "chrome-headless-shell"),
        join(cache, entry, "chrome-linux", "headless_shell"),
      );
    } else if (entry.startsWith("chromium-")) {
      candidates.push(
        join(cache, entry, "chrome-linux64", "chrome"),
        join(cache, entry, "chrome-linux", "chrome"),
      );
    }
  }
  for (const candidate of candidates) {
    if (existsSync(candidate)) {
      return candidate;
    }
  }
  throw new Error(
    `Aucun Chromium Playwright exécutable trouvé (attendu : ${defaultExecutable}).`,
  );
}

async function waitForText(page, text, timeout = 20_000) {
  await page.getByText(text, { exact: false }).first().waitFor({ timeout });
}

async function checkNoHorizontalOverflow(page, label, results) {
  const overflow = await page.evaluate(() => {
    const doc = document.documentElement;
    return doc.scrollWidth - window.innerWidth;
  });
  results.push({
    check: `no-horizontal-overflow:${label}`,
    passed: overflow <= 1,
    detail: `scrollWidth - innerWidth = ${overflow}px`,
  });
}

async function main() {
  await mkdir(OUT_DIR, { recursive: true });
  const { results, consoleErrors, pageErrors, apiChecks } = state;

  // Vérifications directes de l'API réelle (sans navigateur)
  const health = await (await fetch(`${API_URL}/health`)).json();
  apiChecks.health = health;
  const runs = await (await fetch(`${API_URL}/api/v1/meta/runs?limit=5`)).json();
  apiChecks.latestRun = runs.data?.[0] ?? null;
  const overviewUrl = `${API_URL}/api/v1/analytics/overview?from=2025-01-01&to=2025-01-07`;
  const first = await (await fetch(overviewUrl)).json();
  const second = await (await fetch(overviewUrl)).json();
  apiChecks.overview = {
    first_cached: first.meta?.cached,
    second_cached: second.meta?.cached,
    pickups_total: first.data?.[0]?.pickups_total,
    comparison: first.data?.[0]?.comparison,
  };
  const forecastUrl = `${API_URL}/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=161`;
  const forecastFirst = await (await fetch(forecastUrl)).json();
  const forecastSecond = await (await fetch(forecastUrl)).json();
  const forecastMissing = await fetch(
    `${API_URL}/api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&model_version=unknown_v9`,
  );
  const forecastMissingBody = await forecastMissing.json();
  apiChecks.forecast = {
    rows: forecastFirst.data?.length,
    horizons: forecastFirst.data?.map((row) => row.horizon_hour),
    first_target_hour: forecastFirst.data?.[0]?.target_hour,
    last_target_hour: forecastFirst.data?.at(-1)?.target_hour,
    model_version: forecastFirst.data?.[0]?.model_version,
    model_type: forecastFirst.data?.[0]?.model_type,
    forecast_origin: forecastFirst.data?.[0]?.forecast_origin,
    dataset_version: forecastFirst.meta?.dataset_version,
    run_id: forecastFirst.meta?.run_id,
    warnings: forecastFirst.meta?.warnings,
    first_cached: forecastFirst.meta?.cached,
    second_cached: forecastSecond.meta?.cached,
    unknown_model_status: forecastMissing.status,
    unknown_model_code: forecastMissingBody.error?.code,
  };
  results.push({
    check: "api-health-ok",
    passed: health.status === "ok" && health.mongodb === "ok",
    detail: JSON.stringify(health),
  });
  results.push({
    check: "api-redis-cache-hit-on-second-call",
    passed: second.meta?.cached === true,
    detail: `first=${first.meta?.cached} second=${second.meta?.cached}`,
  });
  results.push({
    check: "api-forecast-available-24h",
    passed:
      forecastFirst.data?.length === 24 &&
      forecastFirst.data?.[0]?.horizon_hour === 1 &&
      forecastFirst.data?.at(-1)?.horizon_hour === 24 &&
      forecastFirst.data?.[0]?.target_hour === "2025-11-01T00:00:00" &&
      forecastFirst.data?.[0]?.forecast_origin === "2025-10-31T23:00:00" &&
      forecastFirst.data?.[0]?.model_version === EXPECTED_MODEL_VERSION &&
      forecastFirst.data?.[0]?.model_type === EXPECTED_MODEL_TYPE,
    detail: `rows=${forecastFirst.data?.length} model=${forecastFirst.data?.[0]?.model_version} type=${forecastFirst.data?.[0]?.model_type} expected=${EXPECTED_MODEL_VERSION} origin=${forecastFirst.data?.[0]?.forecast_origin}`,
  });
  results.push({
    check: "api-forecast-mandatory-warning",
    passed: (forecastFirst.meta?.warnings ?? []).some((warning) =>
      warning.includes(
        "Les prévisions reposent sur les données historiques disponibles de 2025. Elles ne représentent pas une estimation de la demande actuelle de 2026.",
      ),
    ),
    detail: JSON.stringify(forecastFirst.meta?.warnings ?? []),
  });
  results.push({
    check: "api-forecast-redis-cache-hit-on-second-call",
    passed:
      forecastFirst.meta?.cached === false && forecastSecond.meta?.cached === true,
    detail: `first=${forecastFirst.meta?.cached} second=${forecastSecond.meta?.cached}`,
  });
  results.push({
    check: "api-forecast-unknown-model-404",
    passed:
      forecastMissing.status === 404 &&
      forecastMissingBody.error?.code === "FORECAST_NOT_FOUND",
    detail: `status=${forecastMissing.status} code=${forecastMissingBody.error?.code}`,
  });

  const executablePath = await findChromiumExecutable();
  state.executablePath = executablePath;
  const browser = await chromium.launch({ executablePath, headless: true });
  state.browser = browser;

  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
    locale: "fr-FR",
  });
  state.context = context;
  await context.tracing.start({ screenshots: true, snapshots: true });
  state.tracingStarted = true;
  const page = await context.newPage();
  state.page = page;
  page.on("console", (message) => {
    if (message.type() === "error") {
      const url = message.location()?.url;
      consoleErrors.push(url ? `${message.text()} (${url})` : message.text());
    }
  });
  page.on("pageerror", (error) => pageErrors.push(error.message));

  // 1. Overview desktop
  await page.goto(`${FRONTEND_URL}/overview`, { waitUntil: "domcontentloaded" });
  await waitForText(page, "Courses observées");
  await page.waitForTimeout(1200);
  await page.screenshot({ path: join(OUT_DIR, "01-overview-desktop.png"), fullPage: true });
  results.push({
    check: "overview-renders-kpis-and-run",
    passed:
      (await page.getByText("Courses observées").count()) > 0 &&
      (await page.getByText("Demande observée").count()) > 0 &&
      (await page.getByText("Cache Redis · hit").count()) > 0,
    detail: "KPI, avertissement demande observée et indicateur cache présents",
  });
  results.push({
    check: "overview-median-unavailable",
    passed: (await page.getByText("Indisponible").count()) > 0,
    detail: "Médiane de durée affichée comme indisponible",
  });
  await checkNoHorizontalOverflow(page, "overview-desktop", results);

  // 2. Demand
  await page.getByRole("link", { name: "Demand Intelligence" }).click();
  await waitForText(page, "Série temporelle des pickups observés");
  await page.waitForTimeout(1200);
  await page.screenshot({ path: join(OUT_DIR, "02-demand-desktop.png"), fullPage: true });
  results.push({
    check: "demand-renders-series-and-boroughs",
    passed:
      (await page.getByText("Série temporelle des pickups observés").count()) > 0 &&
      (await page.getByText("Répartition par borough").count()) > 0,
    detail: "Série, top zones et répartition borough affichés",
  });

  // Filtre zone + granularité horaire pour la heatmap
  await page.getByLabel("Filtrer par zone de pickup").selectOption("161");
  await page.getByLabel("Granularité").selectOption("hour");
  await waitForText(page, "Heatmap date × heure");
  await page.waitForTimeout(1500);
  await page.screenshot({
    path: join(OUT_DIR, "03-demand-heatmap-desktop.png"),
    fullPage: true,
  });
  results.push({
    check: "demand-zone-filter-and-hourly-heatmap",
    passed:
      (await page.locator(".heatmap__cell").count()) > 0 &&
      (await page.getByLabel("Filtrer par zone de pickup").inputValue()) === "161",
    detail: `cellules heatmap=${await page.locator(".heatmap__cell").count()}`,
  });
  await checkNoHorizontalOverflow(page, "demand-desktop", results);

  // 3. Performance
  await page.getByRole("link", { name: "Operational Performance" }).click();
  await waitForText(page, "Trajets flaggés");
  await page.waitForTimeout(1500);
  await page.screenshot({
    path: join(OUT_DIR, "04-performance-desktop.png"),
    fullPage: true,
  });
  results.push({
    check: "performance-renders-metrics-and-comparison",
    passed:
      (await page.getByText("Durée moyenne").count()) > 0 &&
      (await page.getByText("Comparaison entre périodes").count()) > 0,
    detail: "KPI durée/distance/vitesse et comparaison de périodes présents",
  });
  await checkNoHorizontalOverflow(page, "performance-desktop", results);

  // 4. OD Flows + pagination réelle
  await page.getByRole("link", { name: "OD Flows" }).click();
  await waitForText(page, "Tableau des flux origine → destination");
  await page.waitForTimeout(1000);
  await page.screenshot({ path: join(OUT_DIR, "05-od-flows-desktop.png"), fullPage: true });
  const rowsPage1 = await page.locator(".data-table tbody tr").count();
  const pageLabel1 = await page.locator(".pagination__label").innerText();
  await page.getByRole("button", { name: "Suivant" }).click();
  await page.waitForFunction(
    () => document.querySelector(".pagination__label")?.textContent?.trim().startsWith("2"),
    null,
    { timeout: 15_000 },
  );
  await page.waitForTimeout(800);
  const rowsPage2 = await page.locator(".data-table tbody tr").count();
  const pageLabel2 = await page.locator(".pagination__label").innerText();
  await page.screenshot({
    path: join(OUT_DIR, "06-od-flows-page2-desktop.png"),
    fullPage: true,
  });
  results.push({
    check: "od-flows-pagination-real",
    passed:
      rowsPage1 > 0 &&
      rowsPage2 > 0 &&
      pageLabel1.trim().startsWith("1") &&
      pageLabel2.trim().startsWith("2"),
    detail: `page1=${pageLabel1.trim()} (${rowsPage1} lignes), page2=${pageLabel2.trim()} (${rowsPage2} lignes)`,
  });
  await checkNoHorizontalOverflow(page, "od-flows-desktop", results);

  // 5. Forecast (5e vue)
  await page.getByRole("link", { name: "Forecast" }).click();
  await waitForText(page, "Prévision horaire sur 24 h");
  await page.waitForTimeout(1500);
  await page.screenshot({ path: join(OUT_DIR, "10-forecast-desktop.png"), fullPage: true });
  const forecastTableRows = await page.locator(".data-table tbody tr").count();
  results.push({
    check: "forecast-view-renders-24h-series-and-provenance",
    passed:
      (await page.getByText("Prévision horaire sur 24 h").count()) > 0 &&
      (await page.getByText("Origine de prévision").count()) > 0 &&
      (await page.getByText(EXPECTED_MODEL_VERSION).count()) > 0 &&
      (await page.getByText(EXPECTED_MODEL_TYPE).count()) > 0 &&
      (await page.getByText("yellow_2025_v001").count()) > 0 &&
      (await page.getByText("run_e2e_fixture").count()) > 0 &&
      forecastTableRows === 24 &&
      (await page.getByLabel("Sélectionner la zone de prévision").inputValue()) === "161",
    detail: `lignes tableau=${forecastTableRows} zone=161 modèle=${EXPECTED_MODEL_VERSION} type=${EXPECTED_MODEL_TYPE} provenance=dataset+run`,
  });
  results.push({
    check: "forecast-view-model-type-and-provenance",
    passed:
      (await page.getByText("Modèle", { exact: true }).count()) > 0 &&
      (await page.getByText(EXPECTED_MODEL_VERSION).count()) > 0 &&
      (await page.getByText(EXPECTED_MODEL_TYPE).count()) > 0 &&
      (await page.getByText("yellow_2025_v001").count()) > 0 &&
      (await page.getByText("run_e2e_fixture").count()) > 0 &&
      (await page.getByText("Origine de prévision").count()) > 0,
    detail: `version active=${EXPECTED_MODEL_VERSION}, type=${EXPECTED_MODEL_TYPE}, dataset/run visibles`,
  });
  results.push({
    check: "forecast-view-mandatory-warning-2025-2026",
    passed:
      (await page.getByText(
        "Les prévisions reposent sur les données historiques disponibles de 2025. Elles ne représentent pas une estimation de la demande actuelle de 2026.",
        { exact: false },
      ).count()) > 0,
    detail: "Mention obligatoire 2025 ≠ 2026 affichée dans la vue Forecast",
  });
  await checkNoHorizontalOverflow(page, "forecast-desktop", results);

  // 6. Tablette
  await page.setViewportSize({ width: 1024, height: 900 });
  await page.goto(`${FRONTEND_URL}/overview`, { waitUntil: "domcontentloaded" });
  await waitForText(page, "Courses observées");
  await page.waitForTimeout(1000);
  await page.screenshot({ path: join(OUT_DIR, "07-overview-tablet.png"), fullPage: true });
  await checkNoHorizontalOverflow(page, "overview-tablet", results);

  // 7. Mobile
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${FRONTEND_URL}/overview`, { waitUntil: "domcontentloaded" });
  await waitForText(page, "Courses observées");
  await page.waitForTimeout(1000);
  await page.screenshot({ path: join(OUT_DIR, "08-overview-mobile.png"), fullPage: true });
  await checkNoHorizontalOverflow(page, "overview-mobile", results);

  await page.goto(`${FRONTEND_URL}/od-flows`, { waitUntil: "domcontentloaded" });
  await waitForText(page, "Tableau des flux origine → destination");
  await page.waitForTimeout(1000);
  await page.screenshot({ path: join(OUT_DIR, "09-od-flows-mobile.png"), fullPage: true });
  await checkNoHorizontalOverflow(page, "od-flows-mobile", results);

  await page.goto(`${FRONTEND_URL}/forecast`, { waitUntil: "domcontentloaded" });
  await waitForText(page, "Prévision horaire sur 24 h");
  await page.waitForTimeout(1200);
  await page.screenshot({ path: join(OUT_DIR, "11-forecast-mobile.png"), fullPage: true });
  await checkNoHorizontalOverflow(page, "forecast-mobile", results);

  // 8. Scénarios déterministes complémentaires (R-003) sur desktop.
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${FRONTEND_URL}/forecast`, { waitUntil: "domcontentloaded" });
  await waitForText(page, "Prévision horaire sur 24 h");
  await page.waitForTimeout(1000);
  const nullObservedCells = await page
    .getByRole("cell", { name: "Aucune observation", exact: true })
    .count();
  results.push({
    check: "forecast-null-observation-not-assimilated-to-zero",
    passed: nullObservedCells > 0,
    detail: `cellules « Aucune observation »=${nullObservedCells}`,
  });

  await page.getByLabel("Journée cible de la prévision").fill("2025-11-02");
  await waitForText(page, "Aucune prévision publiée pour cette journée");
  await page.screenshot({ path: join(OUT_DIR, "12-forecast-empty.png"), fullPage: true });
  results.push({
    check: "forecast-empty-state-for-day-without-publication",
    passed:
      (await page.getByText("Aucune prévision publiée pour cette journée").count()) > 0 &&
      (await page.locator(".data-table tbody tr").count()) === 0,
    detail: "Journée 2025-11-02 sans prévision : état vide explicite",
  });

  await page.getByLabel("Journée cible de la prévision").fill("2025-11-01");
  await waitForText(page, "Prévision horaire sur 24 h");
  await page.getByLabel("Sélectionner la zone de prévision").selectOption("4");
  await waitForText(page, "Aucune demande observée n'est retournée pour cette journée");
  await page.screenshot({
    path: join(OUT_DIR, "13-forecast-absence-observation.png"),
    fullPage: true,
  });
  results.push({
    check: "forecast-missing-observed-comparison",
    passed:
      (await page.getByText("Aucune demande observée n'est retournée pour cette journée").count()) > 0 &&
      (await page.locator(".data-table tbody tr").count()) === 24,
    detail: "Zone 4 : prévision 24 h affichée sans observation, comparaison vide explicite",
  });

  // État de chargement pendant une requête Forecast retardée.
  const loadingPage = await context.newPage();
  loadingPage.on("pageerror", (error) => pageErrors.push(error.message));
  await loadingPage.route("**/api/v1/analytics/forecast*", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 900));
    await route.continue();
  });
  await loadingPage.goto(`${FRONTEND_URL}/forecast`, { waitUntil: "domcontentloaded" });
  let loadingSeen = false;
  try {
    await loadingPage.getByText("Chargement de la prévision horaire…").waitFor({ timeout: 10_000 });
    loadingSeen = true;
    await loadingPage.screenshot({ path: join(OUT_DIR, "16-forecast-loading.png"), fullPage: true });
  } catch {
    loadingSeen = false;
  }
  await loadingPage.getByText("Prévision horaire sur 24 h").waitFor({ timeout: 20_000 });
  results.push({
    check: "forecast-loading-state-visible",
    passed:
      loadingSeen &&
      (await loadingPage.getByText("Prévision horaire sur 24 h").count()) > 0,
    detail: `état de chargement observé=${loadingSeen}, contenu rendu ensuite`,
  });
  await loadingPage.close();

  // Erreur API 503 simulée par interception réseau puis récupération par « Réessayer ».
  const errorPage = await context.newPage();
  errorPage.on("console", (message) => {
    if (message.type() === "error" && !message.text().includes("503")) {
      const url = message.location()?.url;
      consoleErrors.push(url ? `${message.text()} (${url})` : message.text());
    }
  });
  errorPage.on("pageerror", (error) => pageErrors.push(error.message));
  let failOverview = true;
  await errorPage.route("**/api/v1/analytics/overview*", async (route) => {
    if (failOverview) {
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          error: {
            code: "MONGODB_UNAVAILABLE",
            message: "Backend MongoDB indisponible.",
            details: {},
          },
        }),
      });
    } else {
      await route.continue();
    }
  });
  await errorPage.goto(`${FRONTEND_URL}/overview`, { waitUntil: "domcontentloaded" });
  await errorPage.getByText("MongoDB est indisponible. Réessayez lorsque le service est rétabli.").waitFor({ timeout: 25_000 });
  await errorPage.screenshot({ path: join(OUT_DIR, "14-overview-error-503.png"), fullPage: true });
  failOverview = false;
  await errorPage.getByRole("button", { name: "Réessayer" }).click();
  await waitForText(errorPage, "Courses observées");
  await errorPage.waitForTimeout(800);
  results.push({
    check: "overview-error-503-and-retry-recovery",
    passed:
      (await errorPage.getByText("Courses observées").count()) > 0 &&
      (await errorPage.getByText("Demande observée").count()) > 0,
    detail: "503 MONGODB_UNAVAILABLE affiché puis récupération après Réessayer",
  });
  await errorPage.close();

  // Vue vide globale (période sans données) via le filtre de période global.
  await page.goto(`${FRONTEND_URL}/demand`, { waitUntil: "domcontentloaded" });
  await waitForText(page, "Série temporelle des pickups observés");
  const dateInputs = page.locator(".period-filter input[type=date]");
  await dateInputs.nth(0).fill("2025-03-01");
  await dateInputs.nth(1).fill("2025-03-01");
  await page.getByRole("button", { name: "Appliquer" }).click();
  await waitForText(page, "Aucun pickup observé");
  await page.screenshot({ path: join(OUT_DIR, "15-demand-empty-period.png"), fullPage: true });
  results.push({
    check: "demand-empty-state-for-period-without-data",
    passed: (await page.getByText("Aucun pickup observé").count()) > 0,
    detail: "Période globale 2025-03-01 sans données : état vide explicite",
  });

  const tracePath = join(OUT_DIR, "trace.zip");
  await context.tracing.stop({ path: tracePath });
  state.tracingStarted = false;
  await context.close();
  await browser.close();

  results.push({
    check: "no-console-errors",
    passed: consoleErrors.length === 0,
    detail: consoleErrors.join(" | ") || "aucune",
  });
  results.push({
    check: "no-page-errors",
    passed: pageErrors.length === 0,
    detail: pageErrors.join(" | ") || "aucune",
  });

  const summary = {
    generated_at: new Date().toISOString(),
    frontend_url: FRONTEND_URL,
    api_url: API_URL,
    chromium: executablePath,
    expected_forecast_model_version: EXPECTED_MODEL_VERSION,
    expected_forecast_model_type: EXPECTED_MODEL_TYPE,
    trace: tracePath,
    api_checks: apiChecks,
    results,
    console_errors: consoleErrors,
    page_errors: pageErrors,
    passed: results.every((result) => result.passed),
  };
  await writeFile(
    join(OUT_DIR, "real-backend-verification.json"),
    `${JSON.stringify(summary, null, 2)}\n`,
    "utf8",
  );
  console.log(JSON.stringify(summary, null, 2));
  if (!summary.passed) {
    process.exitCode = 1;
  }
}

main().catch(async (error) => {
  const failureArtifacts = [];
  try {
    await mkdir(OUT_DIR, { recursive: true });
    if (state.page) {
      try {
        const screenshotPath = join(OUT_DIR, "failure-page.png");
        await state.page.screenshot({ path: screenshotPath, fullPage: true });
        failureArtifacts.push(screenshotPath);
      } catch {
        // La page peut être déjà fermée ou le navigateur planté.
      }
    }
    if (state.tracingStarted && state.context) {
      try {
        const tracePath = join(OUT_DIR, "failure-trace.zip");
        await state.context.tracing.stop({ path: tracePath });
        state.tracingStarted = false;
        failureArtifacts.push(tracePath);
      } catch {
        // Trace non disponible.
      }
    }
    if (state.browser) {
      try {
        await state.browser.close();
      } catch {
        // Navigateur déjà fermé.
      }
    }
  } catch {
    // Ne jamais masquer l'erreur initiale.
  }
  const summary = {
    generated_at: new Date().toISOString(),
    frontend_url: FRONTEND_URL,
    api_url: API_URL,
    chromium: state.executablePath,
    expected_forecast_model_version: EXPECTED_MODEL_VERSION,
    expected_forecast_model_type: EXPECTED_MODEL_TYPE,
    error: String(error?.stack ?? error),
    failure_artifacts: failureArtifacts,
    api_checks: state.apiChecks,
    results: state.results,
    console_errors: state.consoleErrors,
    page_errors: state.pageErrors,
    passed: false,
  };
  try {
    await writeFile(
      join(OUT_DIR, "real-backend-verification.json"),
      `${JSON.stringify(summary, null, 2)}\n`,
      "utf8",
    );
  } catch (writeError) {
    console.error(writeError);
  }
  console.error(error);
  process.exitCode = 1;
});
