// Save the 20 full-resolution images Pixlpin exposes in the page JSON-LD.
// Usage: node hires.mjs <saved-page.html> <out-dir>
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const [htmlPath, outArg] = process.argv.slice(2);
const html = await readFile(htmlPath, "utf8");
const block = html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/);
if (!block) throw new Error("no ld+json");
const data = JSON.parse(block[1]);

const lists = [];
const walk = (x) => {
  if (!x || typeof x !== "object") return;
  if (Array.isArray(x.itemListElement)) lists.push(x.itemListElement);
  for (const v of Object.values(x)) walk(v);
};
walk(data);
const items = lists.find((l) => l.some((i) => i.item?.contentUrl)) || [];

const slugify = (value = "", max = 60) =>
  value
    .toLowerCase()
    .replace(/['’]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, max)
    .replace(/-+$/g, "");
const hash = (v) => createHash("sha1").update(v).digest("hex").slice(0, 8);

const outDir = join(root, outArg || "_hires");
await mkdir(outDir, { recursive: true });
const manifest = [];

for (let i = 0; i < items.length; i += 1) {
  const item = items[i].item || {};
  if (!item.contentUrl) continue;
  const order = String(i + 1).padStart(2, "0");
  const label = slugify(item.name || "screen", 55) || "screen";
  const file = `${order}-${label}-${hash(item.contentUrl)}.webp`;
  const res = await fetch(item.contentUrl);
  if (!res.ok) throw new Error(`HTTP ${res.status} ${item.contentUrl}`);
  await writeFile(join(outDir, file), Buffer.from(await res.arrayBuffer()));
  manifest.push({
    order: i + 1,
    file,
    name: item.name || "",
    caption: item.caption || "",
    width: null,
    height: null,
    source: item.contentUrl,
    sourceFile: decodeURIComponent(item.contentUrl.split("/").pop()),
    credit: item.creditText || "Duolingo",
  });
  console.log(`${file}`);
}

await writeFile(
  join(outDir, "manifest.json"),
  JSON.stringify({ note: "Full-resolution (lg) images exposed in Pixlpin page JSON-LD", screens: manifest }, null, 2),
);
console.log(`${manifest.length} hi-res images`);
