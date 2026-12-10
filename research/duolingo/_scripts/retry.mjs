// Retry only the URLs listed as failed in <platform>/_download-report.json.
// Usage: node retry.mjs <ranked-flows.json> <platform-dir>
import { readFile, writeFile, access } from "node:fs/promises";
import { createHash } from "node:crypto";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const [dataFile, platformArg] = process.argv.slice(2);
const data = JSON.parse(await readFile(resolve(process.cwd(), dataFile), "utf8"));
const reportPath = join(root, platformArg, "_download-report.json");
const report = JSON.parse(await readFile(reportPath, "utf8"));
const failed = new Set(report.failed.map((f) => f.src));

const slugify = (value = "", max = 60) =>
  value
    .toLowerCase()
    .replace(/['’]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, max)
    .replace(/-+$/g, "");
const hash = (v) => createHash("sha1").update(v).digest("hex").slice(0, 8);
const exists = async (p) => {
  try {
    await access(p);
    return true;
  } catch {
    return false;
  }
};

const tasks = [];
for (const flow of data.flows) {
  const folder = `${String(flow.rank).padStart(3, "0")}-${slugify(flow.name, 50)}`;
  (flow.screens || []).forEach((screen, i) => {
    if (!failed.has(screen.src)) return;
    const order = String(i + 1).padStart(2, "0");
    const label = slugify(screen.alt || screen.screenId, 55) || "screen";
    const target = join(root, platformArg, folder, `${order}-${label}-${hash(screen.src)}.webp`);
    tasks.push({ flow: flow.name, src: screen.src, target });
  });
}

let ok = 0;
const still = [];
const queue = tasks.filter(async (t) => !(await exists(t.target)));

const worker = async () => {
  while (queue.length) {
    const task = queue.shift();
    if (await exists(task.target)) {
      ok += 1;
      continue;
    }
    let done = false;
    for (let attempt = 1; attempt <= 4 && !done; attempt += 1) {
      try {
        const res = await fetch(task.src, { signal: AbortSignal.timeout(45000) });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        await writeFile(task.target, Buffer.from(await res.arrayBuffer()));
        done = true;
        ok += 1;
      } catch (error) {
        if (attempt === 4) still.push({ flow: task.flow, src: task.src, error: String(error) });
        else await new Promise((r) => setTimeout(r, 1000 * attempt));
      }
    }
  }
};
await Promise.all([worker(), worker()]);

report.failed = still;
report.downloaded = (report.downloaded || 0) + ok;
await writeFile(reportPath, JSON.stringify(report, null, 2));

console.log(JSON.stringify({ retried: tasks.length, recovered: ok, stillMissing: still.length, examples: still.slice(0, 5) }, null, 2));
