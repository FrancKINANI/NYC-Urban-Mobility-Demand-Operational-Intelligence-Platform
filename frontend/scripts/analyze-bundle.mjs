#!/usr/bin/env node
// Analyse et contrôle des budgets du bundle frontend (Mission 014.1, Lot 6).
//
// Lit dist/assets après `npm run build`, mesure chaque chunk JS (brut + gzip)
// et applique des budgets stables :
// - chunk d'entrée applicatif (index-*.js) : <= 60 kB brut ;
// - chunk graphique partagé (charts-*.js ou chart-*.js) : <= 460 kB brut / 125 kB gzip ;
// - chaque chunk de route *Page-*.js : <= 20 kB brut ;
// - total JavaScript du build : <= 900 kB brut / 275 kB gzip.
//
// Usage : node scripts/analyze-bundle.mjs [--output fichier.json]
import { readdir, readFile, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ASSETS_DIR = join(ROOT, "dist", "assets");

const BUDGETS = {
  entryKb: 60,
  chartKb: 460,
  chartGzipKb: 125,
  pageKb: 20,
  totalJsKb: 900,
  totalJsGzipKb: 275,
};

async function main() {
  let files;
  try {
    files = await readdir(ASSETS_DIR);
  } catch {
    console.error("dist/assets introuvable : lancez `npm run build` d'abord.");
    process.exit(2);
  }
  const jsFiles = files.filter((name) => name.endsWith(".js")).sort();
  const chunks = [];
  for (const name of jsFiles) {
    const content = await readFile(join(ASSETS_DIR, name));
    const gzipBytes = gzipSync(content, { level: 9 }).byteLength;
    chunks.push({
      name,
      bytes: content.byteLength,
      gzipBytes,
      kb: Number((content.byteLength / 1000).toFixed(2)),
      gzipKb: Number((gzipBytes / 1000).toFixed(2)),
    });
  }
  const entry = chunks.find((chunk) => /^index-[^/]+\.js$/.test(chunk.name));
  // Le chunk graphique partagé est le plus gros chunk charts-*/chart-* :
  // `chart-*.js` peut aussi être le petit module utilitaire src/utils/chart.ts.
  const chart = chunks
    .filter((chunk) => /^(charts|chart)-[^/]+\.js$/.test(chunk.name))
    .sort((left, right) => right.bytes - left.bytes)[0];
  const pages = chunks.filter((chunk) => /Page-[^/]+\.js$/.test(chunk.name));
  const totalJsKb = Number(
    (chunks.reduce((sum, chunk) => sum + chunk.bytes, 0) / 1000).toFixed(2),
  );
  const totalJsGzipKb = Number(
    (chunks.reduce((sum, chunk) => sum + chunk.gzipBytes, 0) / 1000).toFixed(2),
  );

  const checks = [
    {
      name: "entry-brut",
      value: entry?.kb ?? null,
      budget: BUDGETS.entryKb,
      unit: "kB",
      passed: entry !== undefined && entry.kb <= BUDGETS.entryKb,
    },
    {
      name: "chart-brut",
      value: chart?.kb ?? null,
      budget: BUDGETS.chartKb,
      unit: "kB",
      passed: chart !== undefined && chart.kb <= BUDGETS.chartKb,
    },
    {
      name: "chart-gzip",
      value: chart?.gzipKb ?? null,
      budget: BUDGETS.chartGzipKb,
      unit: "kB",
      passed: chart !== undefined && chart.gzipKb <= BUDGETS.chartGzipKb,
    },
    {
      name: "pages-max-brut",
      value: pages.length ? Math.max(...pages.map((page) => page.kb)) : null,
      budget: BUDGETS.pageKb,
      unit: "kB",
      passed: pages.length > 0 && pages.every((page) => page.kb <= BUDGETS.pageKb),
    },
    {
      name: "total-js-brut",
      value: totalJsKb,
      budget: BUDGETS.totalJsKb,
      unit: "kB",
      passed: totalJsKb <= BUDGETS.totalJsKb,
    },
    {
      name: "total-js-gzip",
      value: totalJsGzipKb,
      budget: BUDGETS.totalJsGzipKb,
      unit: "kB",
      passed: totalJsGzipKb <= BUDGETS.totalJsGzipKb,
    },
  ];

  const report = {
    manifest_type: "frontend_bundle_budget",
    generated_at: new Date().toISOString(),
    budgets: BUDGETS,
    chunks,
    totals: {
      js_files: chunks.length,
      js_kb: totalJsKb,
      js_gzip_kb: totalJsGzipKb,
    },
    checks,
    passed: checks.every((check) => check.passed),
  };

  const outputIndex = process.argv.indexOf("--output");
  if (outputIndex !== -1 && process.argv[outputIndex + 1]) {
    const outputPath = resolve(process.argv[outputIndex + 1]);
    await writeFile(outputPath, `${JSON.stringify(report, null, 2)}\n`, "utf8");
  }
  console.log(JSON.stringify(report, null, 2));
  process.exit(report.passed ? 0 : 1);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
