// Verify downloaded flow folders: manifest present, files exist, WebP magic bytes, alt text.
// Usage: node verify.mjs <platform-dir>
import { readFile, readdir, stat } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const platformDir = join(root, process.argv[2] || "web");
const folders = (await readdir(platformDir, { withFileTypes: true }))
  .filter((d) => d.isDirectory())
  .map((d) => d.name);

const problems = [];
let files = 0;
let bytes = 0;
let missingAlt = 0;
const names = new Set();

for (const folder of folders) {
  const dir = join(platformDir, folder);
  let manifest;
  try {
    manifest = JSON.parse(await readFile(join(dir, "manifest.json"), "utf8"));
  } catch (error) {
    problems.push(`${folder}: missing manifest (${error.message})`);
    continue;
  }
  for (const screen of manifest.screens || []) {
    files += 1;
    if (!screen.alt) missingAlt += 1;
    if (names.has(`${folder}/${screen.file}`)) problems.push(`${folder}: duplicate name ${screen.file}`);
    names.add(`${folder}/${screen.file}`);
    const target = join(dir, screen.file);
    try {
      const info = await stat(target);
      bytes += info.size;
      const head = (await readFile(target)).subarray(0, 12);
      if (head.toString("ascii", 0, 4) !== "RIFF" || head.toString("ascii", 8, 12) !== "WEBP") {
        problems.push(`${folder}/${screen.file}: not a WebP`);
      }
    } catch {
      problems.push(`${folder}/${screen.file}: missing`);
    }
  }
}

console.log(
  JSON.stringify(
    {
      platform: process.argv[2] || "web",
      flows: folders.length,
      files,
      megabytes: +(bytes / 1024 / 1024).toFixed(2),
      missingAlt,
      problems: problems.slice(0, 25),
      problemCount: problems.length,
    },
    null,
    2,
  ),
);
