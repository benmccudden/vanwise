#!/usr/bin/env node
/* Recompute each job's saved fitted price from labour hours x repairer rate
 * (+ part), using the same engine as the report builder.
 *
 *   node tools/recompute-bands.js [path/to/app.db] [--dry-run]
 *
 * Skips jobs where Ben explicitly typed his own price (bandManual: true) and
 * jobs with nothing to calculate from. Stop the site first: it writes the DB.
 */
"use strict";
const path = require("path");
const { DatabaseSync } = require("node:sqlite");
const R = require("./report-assemble.js");

const args = process.argv.slice(2);
const dry = args.includes("--dry-run");
const dbPath = args.find((a) => !a.startsWith("--")) ||
  path.join(__dirname, "..", "data", "app.db");

function bucket(low, high) {
  const mid = (low + high) / 2;
  return mid < 200 ? "under $200"
    : mid < 400 ? "$200–$400"
    : mid < 700 ? "$400–$700"
    : mid < 1000 ? "$700–$1,000"
    : mid < 1500 ? "$1,000–$1,500"
    : "over $1,500";
}

const db = new DatabaseSync(dbPath);
const rows = db.prepare("SELECT id, van, report_json FROM jobs").all();
const upd = db.prepare("UPDATE jobs SET report_json = ? WHERE id = ?");
let changed = 0;
for (const row of rows) {
  let state;
  try { state = JSON.parse(row.report_json || "{}"); } catch (e) { continue; }
  if (state.bandManual === true) continue;
  const auto = R.autoBand(state);
  if (!auto) continue;
  if (state.bandExact === auto.text) continue;
  console.log(`${row.id}  ${row.van}: ${state.bandExact || state.band || "(none)"} -> ${auto.text}`);
  state.bandExact = auto.text;
  state.band = bucket(auto.low, auto.high);
  state.bandManual = false;
  if (!dry) upd.run(JSON.stringify(state), row.id);
  changed++;
}
console.log(`${changed} job(s) ${dry ? "would change" : "updated"}.`);
