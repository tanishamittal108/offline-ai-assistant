// report/load_results.js
// =========================
// Reads the CSV/JSON files produced by the Python benchmark scripts in
// benchmarks/. If a results file doesn't exist yet (because the user
// hasn't run the benchmarks on their machine), this returns `null` for
// that dataset rather than fabricating numbers -- build_report.js then
// renders an honest "pending" placeholder section instead of fake data.

const fs = require("fs");
const path = require("path");

const RESULTS_DIR = path.join(__dirname, "..", "results");

function readCsvIfExists(filename) {
  const filePath = path.join(RESULTS_DIR, filename);
  if (!fs.existsSync(filePath)) return null;
  const raw = fs.readFileSync(filePath, "utf-8").trim();
  if (!raw) return null;
  const lines = raw.split("\n");
  const headers = lines[0].split(",");
  const rows = lines.slice(1).map((line) => {
    // Simple CSV split (benchmark data has no embedded commas in values)
    const values = line.split(",");
    const row = {};
    headers.forEach((h, i) => {
      row[h.trim()] = values[i] !== undefined ? values[i].trim() : "";
    });
    return row;
  });
  return rows;
}

function readJsonIfExists(filename) {
  const filePath = path.join(RESULTS_DIR, filename);
  if (!fs.existsSync(filePath)) return null;
  try {
    return JSON.parse(fs.readFileSync(filePath, "utf-8"));
  } catch (e) {
    return null;
  }
}

function imagePathIfExists(filename) {
  const filePath = path.join(RESULTS_DIR, "charts", filename);
  return fs.existsSync(filePath) ? filePath : null;
}

function loadAllResults() {
  return {
    phase1: readCsvIfExists("phase1_benchmarks.csv"),
    phase2: readCsvIfExists("phase2_json_reliability.csv"),
    phase3: readCsvIfExists("phase3_temperature_summary.csv"),
    phase3_outputs: readJsonIfExists("phase3_temperature_outputs.json"),
    phase4: readCsvIfExists("phase4_comparison_metrics.csv"),
    phase4_quality: readCsvIfExists("phase4_quality_scoring_template.csv"),
    charts: {
      tps: imagePathIfExists("phase1_tps.png"),
      latency: imagePathIfExists("phase1_latency.png"),
      ram: imagePathIfExists("phase1_ram.png"),
      gpu_mem: imagePathIfExists("phase1_gpu_mem.png"),
      ttft: imagePathIfExists("phase1_ttft.png"),
      json_reliability: imagePathIfExists("json_reliability.png"),
      temperature_consistency: imagePathIfExists("temperature_consistency.png"),
      phase4_tps: imagePathIfExists("phase4_tps_by_category.png"),
      phase4_latency: imagePathIfExists("phase4_latency_by_category.png"),
    },
  };
}

// ---- Aggregation helpers used by build_report.js ----

function groupAverage(rows, groupKey, valueKey) {
  if (!rows) return {};
  const sums = {};
  const counts = {};
  for (const row of rows) {
    const raw = row[valueKey];
    if (raw === undefined || raw === "" || raw === "None") continue;
    const v = parseFloat(raw);
    if (Number.isNaN(v)) continue;
    const g = row[groupKey];
    sums[g] = (sums[g] || 0) + v;
    counts[g] = (counts[g] || 0) + 1;
  }
  const out = {};
  for (const g of Object.keys(sums)) out[g] = sums[g] / counts[g];
  return out;
}

function uniqueValues(rows, key) {
  if (!rows) return [];
  const seen = [];
  for (const row of rows) {
    if (!seen.includes(row[key])) seen.push(row[key]);
  }
  return seen;
}

module.exports = { loadAllResults, groupAverage, uniqueValues, RESULTS_DIR };
