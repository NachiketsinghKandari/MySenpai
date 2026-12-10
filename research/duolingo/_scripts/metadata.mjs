// Regenerate per-flow manifests + a ranked README for a downloaded platform.
// Usage: node metadata.mjs <ranked-flows.json> <platform-dir> <label>
import { readFile, writeFile, access, readdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");

const slugify = (value = "", max = 60) =>
  value
    .toLowerCase()
    .replace(/['’]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, max)
    .replace(/-+$/g, "");

const hash = (value) => createHash("sha1").update(value).digest("hex").slice(0, 8);

const [flowsPath, platformArg, label] = process.argv.slice(2);
const data = JSON.parse(await readFile(flowsPath, "utf8"));
const platformDir = join(root, platformArg);

const rows = [];
const index = [];

for (const flow of data.flows) {
  const rank = String(flow.rank ?? 999).padStart(3, "0");
  const flowSlug = `${rank}-${slugify(flow.name, 50) || "flow"}`;
  const flowDir = join(platformDir, flowSlug);

  let present = new Set();
  try {
    present = new Set(await readdir(flowDir));
  } catch {
    // folder missing
  }

  const manifest = [];
  const seen = new Set();
  (flow.screens || []).forEach((screen, i) => {
    if (!screen.src || seen.has(screen.src)) return;
    seen.add(screen.src);
    const order = String(i + 1).padStart(2, "0");
    const name = slugify(screen.alt || screen.screenId || "screen", 55) || "screen";
    const file = `${order}-${name}-${hash(screen.src)}.webp`;
    manifest.push({
      order: i + 1,
      file,
      present: present.has(file),
      name: (screen.alt || "").trim(),
      alt: screen.alt || "",
      screenId: screen.screenId || "",
      width: screen.width ?? null,
      height: screen.height ?? null,
      source: screen.src,
      sourceFile: screen.src ? decodeURIComponent(screen.src.split("/").pop()) : "",
    });
  });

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

  const missing = manifest.filter((s) => !s.present).length;
  rows.push(
    `| ${flow.rank} | ${flow.name.replace(/\|/g, "\\|")} | ${manifest.length} | ${missing ? `${missing} missing` : "ok"} | [\`${flowSlug}\`](./${flowSlug}) |`,
  );
  index.push({
    platform: platformArg,
    rank: flow.rank,
    tier: flow.tier ?? null,
    flow: flow.name,
    flowId: flow.id,
    folder: flowSlug,
    screens: manifest.length,
    missing,
  });
}

const readme = `# Duolingo ${label} — flows ranked for MySenpai

Source: <https://pixlpin.com/apps/${data.app}> (captured ${new Date().toISOString().slice(0, 10)}).
${data.flowCount} flows, ${data.totalPlacements} screenshot placements, ${data.uniqueScreens} unique screens.

Each folder holds the screens in flow order plus \`manifest.json\` (alt text, Pixlpin screen id,
dimensions, original URL and filename). Tier 1 = directly reusable in MySenpai's core loop;
tier 2 = supporting surfaces; tier 3 = settings, monetisation, social and edge cases.

| # | Flow | Screens | Files | Folder |
|---|------|---------|-------|--------|
${rows.join("\n")}
`;

await writeFile(join(platformDir, "README.md"), readme);
await writeFile(join(root, `_data/${platformArg}-index.json`), JSON.stringify(index, null, 2));
console.log(JSON.stringify({ platform: platformArg, flows: index.length, missing: index.reduce((n, i) => n + i.missing, 0) }, null, 2));
