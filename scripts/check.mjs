#!/usr/bin/env node
/**
 * Generic post-run checker for generated products.
 *
 * - Detects the stack and package manager.
 * - Installs dependencies, then runs typecheck/build/test scripts.
 * - Collects static signals (size, TODOs, placeholders, secrets, console logs).
 * - Writes checks/summary.json and checks/summary.md per attempt.
 *
 * Usage:
 *   node scripts/check.mjs runs/<run-dir>
 *   node scripts/check.mjs runs/<run-dir>/attempt-01
 */

import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const TARGET = process.argv[2];
if (!TARGET) {
  console.error("Usage: node scripts/check.mjs runs/<run-dir>");
  process.exit(1);
}

const targetPath = path.resolve(ROOT, TARGET);
if (!fs.existsSync(targetPath)) {
  console.error(`Not found: ${targetPath}`);
  process.exit(1);
}

const IGNORED_DIRS = new Set([
  "node_modules",
  ".git",
  ".next",
  "dist",
  "build",
  "out",
  ".cache",
  ".turbo",
  "coverage",
  ".vercel",
  ".output",
]);

function attemptsUnder(p) {
  const entries = fs.readdirSync(p, { withFileTypes: true });
  const dirs = entries
    .filter((e) => e.isDirectory() && /^attempt-\d+$/.test(e.name))
    .map((e) => path.join(p, e.name))
    .sort();
  return dirs.length ? dirs : [p];
}

function walk(dir, files = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (!IGNORED_DIRS.has(entry.name)) walk(path.join(dir, entry.name), files);
    } else if (entry.isFile()) {
      files.push(path.join(dir, entry.name));
    }
  }
  return files;
}

function which(cmd) {
  const r = spawnSync("where", [cmd], { encoding: "utf8", windowsHide: true });
  return r.status === 0;
}

function detectPM(dir) {
  if (fs.existsSync(path.join(dir, "pnpm-lock.yaml"))) return "pnpm";
  if (fs.existsSync(path.join(dir, "yarn.lock"))) return "yarn";
  if (fs.existsSync(path.join(dir, "bun.lockb")) || fs.existsSync(path.join(dir, "bun.lock"))) return "bun";
  return "npm";
}

function pmCommand(pm) {
  if (pm === "pnpm" && !which("pnpm")) return "npm";
  if (pm === "yarn" && !which("yarn")) return "npm";
  if (pm === "bun" && !which("bun")) return "npm";
  return pm;
}

function runStep(name, cmd, cwd, logPath, timeoutMinutes) {
  return new Promise((resolve) => {
    const started = Date.now();
    const stream = fs.createWriteStream(logPath);
    stream.write(`$ ${cmd}\n\n`);
    console.log(`  [${name}] $ ${cmd}`);
    const child = spawn(cmd, { cwd, shell: true, windowsHide: true });
    let tail = "";
    let timedOut = false;

    const timer = setTimeout(() => {
      timedOut = true;
      try {
        spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], {
          stdio: "ignore",
          windowsHide: true,
        });
      } catch {
        child.kill();
      }
    }, timeoutMinutes * 60 * 1000);

    const onData = (chunk) => {
      stream.write(chunk);
      tail = (tail + chunk.toString()).slice(-4000);
    };
    child.stdout.on("data", onData);
    child.stderr.on("data", onData);
    child.on("close", (code, signal) => {
      clearTimeout(timer);
      stream.end();
      const result = {
        name,
        cmd,
        exitCode: code,
        signal,
        timedOut,
        durationMs: Date.now() - started,
        log: path.basename(logPath),
        tail,
      };
      console.log(
        `  [${name}] exit=${code}${timedOut ? " TIMEOUT" : ""} ${(result.durationMs / 1000).toFixed(1)}s`,
      );
      resolve(result);
    });
  });
}

function staticAnalysis(dir) {
  const files = walk(dir);
  const skipExt = new Set([
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".woff", ".woff2",
    ".ttf", ".otf", ".mp3", ".wav", ".mp4", ".webm", ".zip", ".lock", ".map",
  ]);
  const textFiles = files.filter((f) => !skipExt.has(path.extname(f).toLowerCase()));
  let bytes = 0;
  for (const f of files) bytes += fs.statSync(f).size;

  const patterns = {
    todo: /\b(TODO|FIXME|XXX|HACK)\b/g,
    placeholder: /\b(placeholder|lorem ipsum|coming soon|not implemented)\b/gi,
    consoleLog: /\bconsole\.(log|debug)\s*\(/g,
    anyType: /:\s*any\b/g,
    mock: /\b(mock|fake|stub|hardcoded|demo data)\b/gi,
  };
  const counts = Object.fromEntries(Object.keys(patterns).map((k) => [k, 0]));
  const hits = {};
  const secretPatterns = [
    /sk-[A-Za-z0-9]{20,}/g,
    /AKIA[0-9A-Z]{16}/g,
    /(?:api[_-]?key|secret|token)\s*[:=]\s*["'][^"']{16,}["']/gi,
  ];
  const secrets = [];

  for (const f of textFiles) {
    if (fs.statSync(f).size > 1024 * 1024) continue;
    let text;
    try {
      text = fs.readFileSync(f, "utf8");
    } catch {
      continue;
    }
    for (const [key, re] of Object.entries(patterns)) {
      const matches = text.match(re);
      if (matches) {
        counts[key] += matches.length;
        hits[key] ??= [];
        if (hits[key].length < 8) {
          const idx = text.search(re);
          const line = text.slice(0, idx).split(/\r?\n/).length;
          hits[key].push(`${path.relative(dir, f)}:${line}`);
        }
      }
    }
    for (const re of secretPatterns) {
      const matches = text.match(re);
      if (matches) secrets.push(`${path.relative(dir, f)}: ${matches[0].slice(0, 12)}...`);
    }
  }

  const topLevel = fs
    .readdirSync(dir, { withFileTypes: true })
    .map((e) => `${e.isDirectory() ? "d" : "f"} ${e.name}`)
    .sort();

  let pkg = null;
  if (fs.existsSync(path.join(dir, "package.json"))) {
    try {
      pkg = JSON.parse(fs.readFileSync(path.join(dir, "package.json"), "utf8"));
    } catch {
      /* malformed */
    }
  }

  const entryCandidates = [
    "index.html", "src/main.tsx", "src/main.jsx", "src/App.tsx", "src/App.jsx",
    "app/page.tsx", "pages/index.tsx", "src/index.tsx",
  ].filter((f) => fs.existsSync(path.join(dir, f)));

  return {
    fileCount: files.length,
    textFileCount: textFiles.length,
    totalKB: Math.round((bytes / 1024) * 10) / 10,
    topLevel,
    entryCandidates,
    packageManager: pkg ? detectPM(dir) : null,
    scripts: pkg?.scripts || {},
    dependencies: Object.keys(pkg?.dependencies || {}).sort(),
    devDependencies: Object.keys(pkg?.devDependencies || {}).sort(),
    counts,
    hits,
    secrets,
  };
}

async function checkAttempt(attemptDir) {
  const name = path.basename(attemptDir);
  const checksDir = path.join(attemptDir, "..", "checks", name);
  fs.mkdirSync(checksDir, { recursive: true });
  console.log(`\n${name}: ${path.relative(ROOT, attemptDir)}`);

  const stat = staticAnalysis(attemptDir);
  const result = {
    attempt: name,
    dir: path.relative(ROOT, attemptDir),
    static: stat,
    steps: [],
    stack: {
      framework: stat.dependencies.includes("next")
        ? "next"
        : stat.dependencies.includes("vite") || stat.devDependencies.includes("vite")
          ? "vite"
          : stat.dependencies.includes("react")
            ? "react"
            : stat.entryCandidates.includes("index.html")
              ? "static-html"
              : "unknown",
      hasPackageJson: Boolean(stat.scripts && Object.keys(stat.scripts).length),
    },
  };

  if (stat.scripts && Object.keys(stat.scripts).length) {
    const pm = pmCommand(stat.packageManager || "npm");
    const installCmd =
      pm === "npm"
        ? "npm install --no-audit --no-fund"
        : pm === "yarn"
          ? "yarn install"
          : `${pm} install`;

    const install = await runStep(
      "install",
      installCmd,
      attemptDir,
      path.join(checksDir, "install.log"),
      12,
    );
    result.steps.push(install);

    const scriptOrder = ["typecheck", "lint", "build", "test"];
    for (const script of scriptOrder) {
      if (!stat.scripts[script]) continue;
      const body = String(stat.scripts[script]).toLowerCase();
      if (script === "test" && /no test|echo/.test(body)) continue;
      const cmd = pm === "npm" ? `npm run ${script}` : `${pm} run ${script}`;
      const step = await runStep(
        script,
        cmd,
        attemptDir,
        path.join(checksDir, `${script}.log`),
        script === "test" ? 5 : 12,
      );
      result.steps.push(step);
    }
  } else if (stat.entryCandidates.includes("index.html")) {
    result.steps.push({
      name: "static",
      cmd: "n/a",
      exitCode: 0,
      note: "plain HTML, no build step",
    });
  } else {
    result.steps.push({
      name: "detect",
      cmd: "n/a",
      exitCode: null,
      note: "no package.json or index.html found",
    });
  }

  const failed = result.steps.filter(
    (s) => s.exitCode !== null && s.exitCode !== undefined && s.exitCode !== 0,
  );
  result.ok = failed.length === 0;
  result.failedSteps = failed.map((s) => s.name);

  fs.writeFileSync(path.join(checksDir, "summary.json"), JSON.stringify(result, null, 2));

  const md = [
    `# Checks: ${name}`,
    "",
    `- Framework: **${result.stack.framework}**`,
    `- Files: ${stat.fileCount} (${stat.totalKB} KB)`,
    `- Package manager: ${stat.packageManager || "none"}`,
    `- OK: **${result.ok}**${failed.length ? ` (failed: ${failed.map((f) => f.name).join(", ")})` : ""}`,
    "",
    "## Steps",
    "",
    "| step | exit | time | log |",
    "|---|---|---|---|",
    ...result.steps.map(
      (s) =>
        `| ${s.name} | ${s.exitCode ?? "-"}${s.timedOut ? " timeout" : ""} | ${s.durationMs ? (s.durationMs / 1000).toFixed(1) + "s" : "-"} | ${s.log || s.note || ""} |`,
    ),
    "",
    "## Static signals",
    "",
    `- TODOs: ${stat.counts.todo} (${(stat.hits.todo || []).join(", ")})`,
    `- Placeholders: ${stat.counts.placeholder}`,
    `- console.log: ${stat.counts.consoleLog}`,
    `- "any": ${stat.counts.anyType}`,
    `- Mock/fake/hardcoded mentions: ${stat.counts.mock}`,
    `- Secrets: ${stat.secrets.length ? stat.secrets.join("; ") : "none"}`,
    "",
    "## Dependencies",
    "",
    stat.dependencies.length ? stat.dependencies.map((d) => `- ${d}`).join("\n") : "- none",
  ].join("\n");
  fs.writeFileSync(path.join(checksDir, "summary.md"), md);

  return result;
}

const attempts = attemptsUnder(targetPath);
const results = [];
for (const attempt of attempts) {
  results.push(await checkAttempt(attempt));
}

const aggregatePath = path.join(targetPath, "checks", "aggregate.json");
fs.mkdirSync(path.dirname(aggregatePath), { recursive: true });
fs.writeFileSync(aggregatePath, JSON.stringify(results, null, 2));
console.log(`\nAggregate: ${path.relative(ROOT, aggregatePath)}`);
