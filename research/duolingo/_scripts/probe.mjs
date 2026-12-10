#!/usr/bin/env node
// Fetch a Pixlpin app page, pull the embedded flight payload, and report its flows/screens.
// Usage: node probe.mjs <url> [out.json]
import { writeFile } from "node:fs/promises";

const url = process.argv[2] || "https://pixlpin.com/apps/duolingo?tab=flows";
const out = process.argv[3];

const html = await (await fetch(url, { headers: { "user-agent": "Mozilla/5.0" } })).text();

const chunks = [];
const re = /self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)/g;
for (const m of html.matchAll(re)) {
  try {
    chunks.push(JSON.parse(m[1]));
  } catch {}
}
const flight = chunks.join("");

const extractArray = (key) => {
  const marker = `"${key}":[`;
  const at = flight.indexOf(marker);
  if (at < 0) return null;
  const start = at + marker.length - 1;
  let depth = 0;
  let inStr = false;
  let esc = false;
  for (let i = start; i < flight.length; i += 1) {
    const c = flight[i];
    if (inStr) {
      if (esc) esc = false;
      else if (c === "\\") esc = true;
      else if (c === '"') inStr = false;
      continue;
    }
    if (c === '"') inStr = true;
    else if (c === "[") depth += 1;
    else if (c === "]") {
      depth -= 1;
      if (depth === 0) return JSON.parse(flight.slice(start, i + 1));
    }
  }
  return null;
};

const screens = extractArray("screens");
const flows = extractArray("flows");

const summary = {
  url,
  htmlBytes: html.length,
  flightBytes: flight.length,
  screens: screens?.length ?? null,
  flows: flows?.length ?? null,
  screenKeys: screens?.[0] ? Object.keys(screens[0]) : [],
  flowKeys: flows?.[0] ? Object.keys(flows[0]) : [],
  firstFlows: (flows || []).slice(0, 15).map((f) => ({ name: f.name, screens: f.screenIds?.length ?? 0 })),
};

if (out) {
  await writeFile(out, JSON.stringify({ screens, flows }, null, 2));
  summary.out = out;
}
console.log(JSON.stringify(summary, null, 2));
