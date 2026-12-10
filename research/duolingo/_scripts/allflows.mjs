// Build FLOWS.md (full ranked lists for both platforms) and _data/index.json.
import { readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const web = JSON.parse(await readFile(resolve(root, "_data/web-ranked.json"), "utf8"));
const mobile = JSON.parse(await readFile(resolve(root, "_data/mobile-ranked.json"), "utf8"));

const slugify = (value = "", max = 50) =>
  value
    .toLowerCase()
    .replace(/['’]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, max)
    .replace(/-+$/g, "");

const folder = (flow) => `${String(flow.rank).padStart(3, "0")}-${slugify(flow.name)}`;

const section = (title, data, platform) => {
  const rows = data.flows.map(
    (f) =>
      `| ${f.rank} | ${f.tier} | ${f.name.replace(/\|/g, "\\|")} | ${f.screens.length} | [\`${folder(f)}\`](./${platform}/${folder(f)}) |`,
  );
  return `## ${title}\n\n| # | Tier | Flow | Screens | Folder |\n|---|------|------|---------|--------|\n${rows.join("\n")}\n`;
};

const md = `# Duolingo flows, ranked for MySenpai

Ordered by how directly each flow maps to MySenpai's core loop: onboarding, placement,
home/path, starting and finishing a lesson, grading feedback, streak, hearts, guidebook.

- Tier 1: core learning loop
- Tier 2: supporting surfaces (profile, settings, auth, rewards, social)
- Tier 3: monetisation, other subjects, widgets, data controls

${section("Web app", web, "web")}
${section("Mobile app", mobile, "mobile")}
`;

await writeFile(resolve(root, "FLOWS.md"), md);
await writeFile(
  resolve(root, "_data/index.json"),
  JSON.stringify(
    {
      web: web.flows.map((f) => ({ rank: f.rank, tier: f.tier, flow: f.name, flowId: f.id, folder: folder(f), screens: f.screens.length })),
      mobile: mobile.flows.map((f) => ({ rank: f.rank, tier: f.tier, flow: f.name, flowId: f.id, folder: folder(f), screens: f.screens.length })),
    },
    null,
    2,
  ),
);
console.log("FLOWS.md + _data/index.json written");
