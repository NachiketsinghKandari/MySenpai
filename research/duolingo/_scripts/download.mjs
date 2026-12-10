#!/usr/bin/env node
// Download Pixlpin WebP screens into research/duolingo/<platform>/<rank>-<flow>/.
// Usage: node download.mjs <ranked-flows.json> <platform-dir>
import { mkdir, readFile, writeFile, access } from "node:fs/promises";
import { createHash } from "node:crypto";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "..");
const CONCURRENCY = 8;

const slugify = (value = "", max = 60) =>
  value
    .toLowerCase()
    .replace(/['’]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, max)
    .replace(/-+$/g, "");

const exists = async (p) => {
  try {
    await access(p);
    return true;
  } catch {
    return false;
  }
};

const hash = (value) => createHash("sha1").update(value).digest("hex").slice(0, 8);

const fetchWebp = async (url) => {
  const res = await fetch(url, {
    headers: { accept: "image/webp,image/*" },
    signal: AbortSignal.timeout(15000),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const buf = Buffer.from(await res.arrayBuffer());
  const type = res.headers.get("content-type") || "";
  if (!type.includes("webp") && !url.endsWith(".webp")) throw new Error(`content-type ${type}`);
  return buf;
};

const withRetry = async (url, attempts = 2) => {
  let last;
  for (let i = 1; i <= attempts; i += 1) {
    try {
      return await fetchWebp(url);
    } catch (error) {
      last = error;
      await new Promise((r) => setTimeout(r, 300 * i));
    }
  }
  throw last;
};

const pool = async (tasks, limit) => {
  const queue = [...tasks];
  const worker = async () => {
    while (queue.length) {
      const task = queue.shift();
      await task();
    }
  };
  await Promise.all(Array.from({ length: Math.min(limit, tasks.length) }, worker));
};

const main = async () => {
  const [dataFile, platformArg] = process.argv.slice(2);
  if (!dataFile || !platformArg) {
    console.error("usage: node download.mjs <ranked-flows.json> <platform-dir>");
    process.exit(1);
  }
  const data = JSON.parse(await readFile(resolve(process.cwd(), dataFile), "utf8"));
  const platformDir = join(root, platformArg);
  await mkdir(platformDir, { recursive: true });

  const report = { platform: platformArg, downloaded: 0, skipped: 0, failed: [], flows: [] };

  for (const flow of data.flows) {
    const rank = String(flow.rank ?? 999).padStart(3, "0");
    const flowSlug = `${rank}-${slugify(flow.name, 50) || "flow"}`;
    const flowDir = join(platformDir, flowSlug);
    await mkdir(flowDir, { recursive: true });

    const manifest = [];
    const seen = new Set();
    const tasks = [];

    (flow.screens || []).forEach((screen, i) => {
      if (!screen.src || seen.has(screen.src)) return;
      seen.add(screen.src);
      const order = String(i + 1).padStart(2, "0");
      const label = slugify(screen.alt || screen.screenId || "screen", 55) || "screen";
      const fileName = `${order}-${label}-${hash(screen.src)}.webp`;
      const target = join(flowDir, fileName);
      manifest.push({
        order: i + 1,
        file: fileName,
        name: (screen.alt || "").trim(),
        alt: screen.alt || "",
        screenId: screen.screenId || "",
        width: screen.width ?? null,
        height: screen.height ?? null,
        source: screen.src,
        sourceFile: screen.src ? decodeURIComponent(screen.src.split("/").pop()) : "",
      });

      tasks.push(async () => {
        if (await exists(target)) {
          report.skipped += 1;
          return;
        }
        try {
          await writeFile(target, await withRetry(screen.src));
          report.downloaded += 1;
        } catch (error) {
          report.failed.push({ flow: flow.name, src: screen.src, error: String(error) });
        }
      });
    });

    await pool(tasks, CONCURRENCY);
    await writeFile(
      join(flowDir, "manifest.json"),
      JSON.stringify(
        {
          app: data.app,
          platform: platformArg,
          flow: { id: flow.id, name: flow.name, rank: flow.rank, tier: flow.tier ?? null, parent: flow.parent ?? null },
          screens: manifest,
        },
        null,
        2,
      ),
    );
    report.flows.push({ rank: flow.rank, name: flow.name, dir: flowSlug, screens: manifest.length });
    console.log(`[${flowSlug}] ${manifest.length} screens`);
  }

  await writeFile(join(platformDir, "_download-report.json"), JSON.stringify(report, null, 2));
  console.log(`done: ${report.downloaded} downloaded, ${report.skipped} present, ${report.failed.length} failed`);
};

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
