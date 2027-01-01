#!/usr/bin/env node
// Mesure légère et reproductible du chargement/rendu frontend (Mission 014.1, R-005).
//
// Prérequis : frontend servi (prévisualisation du build de production de
// préférence), API réelle disponible et Chromium Playwright local.
// Variables : FRONTEND_URL, VITE_API_BASE_URL, PERF_ITERATIONS (défaut 5),
//             PERF_OUTPUT (chemin JSON optionnel).
//
// Pour chaque route, ouvre un contexte neuf (cache vide), attend le texte
// d'état prêt de la vue et relève les timings Navigation/Paint/Resource.
import { readdir, writeFile } from "node:fs/promises";
import { homedir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "playwright-core";

const __dirname = dirname(fileURLToPath(import.meta.url));
const FRONTEND_URL = (process.env.FRONTEND_URL ?? "http://127.0.0.1:5173").replace(/\/+$/, "");
const API_URL = (process.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
const ITERATIONS = Number(process.env.PERF_ITERATIONS ?? "5");
const OUTPUT = process.env.PERF_OUTPUT ?? null;

const ROUTES = [
  { path: "/overview", ready: "Courses observées" },
  { path: "/demand", ready: "Série temporelle des pickups observés" },
  { path: "/performance", ready: "Trajets flaggés" },
  { path: "/od-flows", ready: "Tableau des flux origine → destination" },
  { path: "/forecast", ready: "Prévision horaire sur 24 h" },
];

async function findChromiumExecutable() {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE) {
    return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
  }
  const cache = join(homedir(), ".cache", "ms-playwright");
  const entries = await readdir(cache);
  const headless = entries
    .filter((entry) => entry.startsWith("chromium_headless_shell-"))
    .sort()
    .reverse();
  if (headless.length > 0) {
    return join(cache, headless[0], "chrome-linux", "headless_shell");
  }
  throw new Error("Aucun Chromium Playwright headless trouvé dans ~/.cache/ms-playwright.");
}

function median(values) {
  const ordered = [...values].sort((a, b) => a - b);
  const middle = Math.floor(ordered.length / 2);
  return ordered.length % 2 === 0
    ? (ordered[middle - 1] + ordered[middle]) / 2
    : ordered[middle];
}

function summarize(samples) {
  const fields = Object.keys(samples[0]);
  const summary = {};
  for (const field of fields) {
    const values = samples.map((sample) => sample[field]).filter((value) => value !== null);
    summary[field] = {
      median: Number(median(values).toFixed(2)),
      min: Number(Math.min(...values).toFixed(2)),
      max: Number(Math.max(...values).toFixed(2)),
    };
  }
  return summary;
}

async function measureOnce(browser, route) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
    locale: "fr-FR",
  });
  const page = await context.newPage();
  const started = performance.now();
  await page.goto(`${FRONTEND_URL}${route.path}`, { waitUntil: "domcontentloaded" });
  await page.getByText(route.ready, { exact: false }).first().waitFor({ timeout: 25_000 });
  const readyMs = performance.now() - started;
  const metrics = await page.evaluate(() => {
    const navigation = performance.getEntriesByType("navigation")[0];
    const paints = Object.fromEntries(
      performance.getEntriesByType("paint").map((entry) => [entry.name, entry.startTime]),
    );
    const resources = performance.getEntriesByType("resource").map((entry) => ({
      name: entry.name,
      initiatorType: entry.initiatorType,
      encodedBodySize: entry.encodedBodySize,
      decodedBodySize: entry.decodedBodySize,
    }));
    const sumBy = (predicate, field) =>
      resources.filter(predicate).reduce((sum, entry) => sum + (entry[field] ?? 0), 0);
    return {
      ttfb_ms: navigation ? navigation.responseStart : null,
      dom_content_loaded_ms: navigation ? navigation.domContentLoadedEventEnd : null,
      load_ms: navigation ? navigation.loadEventEnd : null,
      fcp_ms: paints["first-contentful-paint"] ?? null,
      resources_total: resources.length,
      js_requests: resources.filter((entry) => entry.name.endsWith(".js")).length,
      js_decoded_bytes: sumBy((entry) => entry.name.endsWith(".js"), "decodedBodySize"),
      js_encoded_bytes: sumBy((entry) => entry.name.endsWith(".js"), "encodedBodySize"),
      css_decoded_bytes: sumBy((entry) => entry.name.endsWith(".css"), "decodedBodySize"),
      api_requests: resources.filter((entry) => entry.name.includes("/api/v1/")).length,
    };
  });
  await context.close();
  return {
    ready_ms: Number(readyMs.toFixed(2)),
    ttfb_ms: metrics.ttfb_ms === null ? null : Number(metrics.ttfb_ms.toFixed(2)),
    dom_content_loaded_ms:
      metrics.dom_content_loaded_ms === null
        ? null
        : Number(metrics.dom_content_loaded_ms.toFixed(2)),
    load_ms: metrics.load_ms === null ? null : Number(metrics.load_ms.toFixed(2)),
    fcp_ms: metrics.fcp_ms === null ? null : Number(metrics.fcp_ms.toFixed(2)),
    resources_total: metrics.resources_total,
    js_requests: metrics.js_requests,
    js_decoded_bytes: metrics.js_decoded_bytes,
    js_encoded_bytes: metrics.js_encoded_bytes,
    css_decoded_bytes: metrics.css_decoded_bytes,
    api_requests: metrics.api_requests,
  };
}

async function main() {
  if (!Number.isInteger(ITERATIONS) || ITERATIONS < 1) {
    throw new Error("PERF_ITERATIONS doit être un entier >= 1.");
  }
  const executablePath = await findChromiumExecutable();
  const browser = await chromium.launch({ executablePath, headless: true });
  const routes = {};
  try {
    for (const route of ROUTES) {
      const samples = [];
      for (let iteration = 0; iteration < ITERATIONS; iteration += 1) {
        samples.push(await measureOnce(browser, route));
      }
      routes[route.path] = {
        ready_text: route.ready,
        iterations: samples.length,
        samples,
        summary: summarize(samples),
      };
    }
  } finally {
    await browser.close();
  }
  const report = {
    manifest_type: "frontend_load_measure",
    generated_at: new Date().toISOString(),
    environment: {
      frontend_url: FRONTEND_URL,
      api_url: API_URL,
      chromium_executable: executablePath,
      iterations_per_route: ITERATIONS,
      method: (
        "contexte navigateur neuf par itération (cache vide), viewport 1440x1000, " +
        "attente du texte d'état prêt de la vue ; timings Navigation/Paint/Resource " +
        "du navigateur ; ready_ms inclut navigation + API + rendu React"
      ),
    },
    routes,
  };
  if (OUTPUT) {
    await writeFile(resolve(OUTPUT), `${JSON.stringify(report, null, 2)}\n`, "utf8");
  }
  const compact = Object.fromEntries(
    Object.entries(routes).map(([path, data]) => [
      path,
      {
        ready_ms: data.summary.ready_ms,
        fcp_ms: data.summary.fcp_ms,
        dom_content_loaded_ms: data.summary.dom_content_loaded_ms,
        js_decoded_bytes: data.summary.js_decoded_bytes,
        api_requests: data.summary.api_requests,
      },
    ]),
  );
  console.log(JSON.stringify(compact, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
