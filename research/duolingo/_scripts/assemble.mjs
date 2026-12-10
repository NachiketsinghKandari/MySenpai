// Join flow definitions with collected screen metadata.
// Usage: node assemble.mjs <raw-flows.json> <screens.json> <out.json>
import { readFile, writeFile } from "node:fs/promises";

const [rawPath, screensPath, outPath] = process.argv.slice(2);
const raw = JSON.parse(await readFile(rawPath, "utf8"));
const compact = JSON.parse(await readFile(screensPath, "utf8"));

const screens = new Map();
for (const [id, src, alt, width, height] of compact.screens || []) {
  screens.set(id, { screenId: id, src, alt, width, height });
}

const flows = (raw.flows || []).map((flow) => ({
  id: flow.id,
  name: flow.name,
  parent: flow.parent ?? null,
  screenIds: flow.screenIds || [],
  screens: (flow.screenIds || [])
    .map((id) => screens.get(id))
    .filter(Boolean)
    .map((s) => ({ screenId: s.screenId, src: s.src, alt: s.alt, width: s.width, height: s.height })),
}));

const allIds = new Set(flows.flatMap((f) => f.screenIds));
const unresolved = [...allIds].filter((id) => !screens.has(id));
const totalScreens = flows.reduce((n, f) => n + f.screens.length, 0);

await writeFile(
  outPath,
  JSON.stringify(
    { app: compact.slug, flowCount: flows.length, uniqueScreens: allIds.size, totalPlacements: totalScreens, unresolved, flows },
    null,
    2,
  ),
);
console.log(
  JSON.stringify(
    {
      app: compact.slug,
      flows: flows.length,
      uniqueScreens: allIds.size,
      totalPlacements: totalScreens,
      unresolved: unresolved.length,
      incompleteFlows: flows.filter((f) => f.screens.length !== f.screenIds.length).length,
    },
    null,
    2,
  ),
);
