// Regenerate the top-level research/duolingo README from ranked data.
import { readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const web = JSON.parse(await readFile(resolve(root, "_data/web-ranked.json"), "utf8"));
const mobile = JSON.parse(await readFile(resolve(root, "_data/mobile-ranked.json"), "utf8"));

const table = (data, limit = 30) =>
  [
    "| # | Flow | Screens | Folder |",
    "|---|------|---------|--------|",
    ...data.flows.slice(0, limit).map((f) => {
      const rank = String(f.rank).padStart(3, "0");
      const slug = `${rank}-${f.name
        .toLowerCase()
        .replace(/['’]/g, "")
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "")
        .slice(0, 50)
        .replace(/-+$/g, "")}`;
      return `| ${f.rank} | ${f.name.replace(/\|/g, "\\|")} | ${f.screens.length} | [\`${slug}\`](./${slug}) |`;
    }),
  ].join("\n");

const md = `# Duolingo research (Pixlpin scrape)

Reference library of real Duolingo screens grouped by Pixlpin's own flows, ranked by how
directly each flow maps to MySenpai (voice tutor / recitation device).

- Source, web: <https://pixlpin.com/apps/duolingo> — ${web.flowCount} flows, ${web.uniqueScreens} unique screens
- Source, mobile: <https://pixlpin.com/apps/duolingo-sk95> — ${mobile.flowCount} flows, ${mobile.uniqueScreens} unique screens
- Captured: 2026-12-09/10

## Layout

\`\`\`
research/duolingo/
  _html/            served HTML for both apps (flows + screens tabs)
  _data/            raw payloads, collected screen metadata, ranked flow JSON, indexes
  _scripts/         capture, rank, download and metadata tools
  _hires/           the 20 full-resolution images Pixlpin exposes in page metadata
  web/              web app, one folder per flow, ranked
  mobile/           iOS app, one folder per flow, ranked
  analysis/         flow-by-flow design notes and MySenpai reuse mapping
\`\`\`

Every flow folder holds the screens in flow order plus \`manifest.json\` with: order, file,
alt text / name, Pixlpin screen id, width and height, original URL and original filename.
\`README.md\` inside \`web/\` and \`mobile/\` lists every flow with a file check.

## Ranking

Tier 1 is the core loop MySenpai actually needs: onboarding, placement, home/learn path,
starting and finishing a lesson, quiz feedback ("explain my answer", correct/incorrect),
streak, hearts/energy, guidebook and section progress.

Tier 2 is supporting surfaces: profile, avatars, achievements, leaderboards, quests, shop,
settings, dark mode, notifications, language/course changes, account and auth.

Tier 3 is monetisation, social, other subjects (chess/math/music), widgets and data controls.

## Web — top 30

${table(web)}

## Mobile — top 30

${table(mobile)}

## Resolution note

Pixlpin serves 480px-wide WebP previews to the page. The full-resolution \`-lg-\` files only
come from the per-account download endpoint, capped at 20/day, so \`web/\` and \`mobile/\` use the
480px previews. \`_hires/\` contains the 20 originals that the page metadata exposes publicly
(onboarding + start of the placement quiz).

## Rebuild

\`\`\`
node _scripts/probe.mjs <app-page-url> _data/<app>-raw.json      # flows + screen ids
node _scripts/capture-html.mjs <app-page-url> _html/<app>-flows.html
node _scripts/assemble.mjs _data/<app>-raw.json _data/<app>-screens.json _data/<app>-flows.json
node _scripts/rank.mjs _data/<app>-flows.json web|mobile _data/<app>-ranked.json
node _scripts/download.mjs _data/<app>-ranked.json web|mobile
node _scripts/metadata.mjs _data/<app>-ranked.json web|mobile "<Label>"
\`\`\`

Screenshots are Duolingo's; this folder is internal design reference only.
`;

await writeFile(resolve(root, "README.md"), md);
console.log("README.md written");
