#!/usr/bin/env node
/**
 * One-shot experiment runner.
 *
 * Runs N isolated attempts of a prompt through the OpenCode CLI, in parallel.
 * Each attempt gets a clean directory (optionally seeded) and cannot see the
 * other attempts. Outputs are kept outside the attempt workspace so the agent
 * only sees its own product.
 *
 * Usage:
 *   node scripts/run.mjs --prompt prompts/v1.md
 *   node scripts/run.mjs --prompt prompts/v1.md --runs 2 --label baseline
 *   node scripts/run.mjs --prompt prompts/v1.md --seed seed/
 */

import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const ROOT = path.resolve(import.meta.dirname, "..");
const DEFAULTS = {
  prompt: "prompts/v0.md",
  runs: 1,
  concurrency: 1,
  model: "opencode-go/deepseek-v4.1-flash#max",
  timeout: 60,
  seed: "",
  label: "",
  message: "harness-message.txt",
};

function parseArgs(argv) {
  const out = { ...DEFAULTS };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (!arg.startsWith("--")) throw new Error(`Unexpected argument: ${arg}`);
    const key = arg.slice(2);
    if (!(key in DEFAULTS)) throw new Error(`Unknown flag: --${key}`);
    const value = argv[++i];
    if (value === undefined) throw new Error(`Missing value for --${key}`);
    out[key] = value;
  }
  out.runs = Number(out.runs);
  out.concurrency = Math.max(1, Number(out.concurrency));
  out.timeout = Number(out.timeout);
  if (!Number.isFinite(out.runs) || out.runs < 1) throw new Error("--runs must be >= 1");
  if (!Number.isFinite(out.timeout) || out.timeout < 1) throw new Error("--timeout must be >= 1 minute");
  return out;
}

const opts = parseArgs(process.argv.slice(2));
const promptPath = path.resolve(ROOT, opts.prompt);
const messagePath = path.resolve(ROOT, opts.message);

if (!fs.existsSync(promptPath)) {
  console.error(`Prompt not found: ${promptPath}`);
  console.error("Create it first, e.g. prompts/v0.md");
  process.exit(1);
}
if (!fs.existsSync(messagePath)) {
  console.error(`Harness message not found: ${messagePath}`);
  process.exit(1);
}

const prompt = fs.readFileSync(promptPath, "utf8").trim();
const message = fs.readFileSync(messagePath, "utf8").trim();
if (!prompt) {
  console.error("Prompt is empty.");
  process.exit(1);
}
if (/"/.test(promptPath) || /"/.test(message)) {
  console.error('Harness limitation: prompt path and harness message must not contain double quotes.');
  process.exit(1);
}

const label = opts.label || path.basename(promptPath, path.extname(promptPath));
const stamp = new Date()
  .toISOString()
  .replace(/[-:]/g, "")
  .replace("T", "-")
  .slice(0, 15);
const runDir = path.join(ROOT, "runs", `${stamp}-${label}`);
const logsDir = path.join(runDir, "logs");
fs.mkdirSync(logsDir, { recursive: true });

fs.copyFileSync(promptPath, path.join(runDir, "prompt.md"));
fs.copyFileSync(messagePath, path.join(runDir, "harness-message.txt"));

const manifest = {
  label,
  model: opts.model,
  startedAt: new Date().toISOString(),
  prompt: {
    file: path.relative(ROOT, promptPath),
    sha256: crypto.createHash("sha256").update(prompt).digest("hex"),
    chars: prompt.length,
  },
  harnessMessage: message,
  runs: opts.runs,
  concurrency: opts.concurrency,
  timeoutMinutes: opts.timeout,
  seed: opts.seed ? path.relative(ROOT, path.resolve(ROOT, opts.seed)) : null,
  node: process.version,
  platform: process.platform,
  attempts: [],
};
fs.writeFileSync(path.join(runDir, "manifest.json"), JSON.stringify(manifest, null, 2));

function copySeed(seedDir, dest) {
  fs.cpSync(seedDir, dest, {
    recursive: true,
    filter(src) {
      const base = path.basename(src);
      return ![
        ".git",
        "node_modules",
        ".next",
        "dist",
        "build",
        ".cache",
        "runs",
        ".turbo",
        "coverage",
      ].includes(base);
    },
  });
}

function killTree(pid) {
  try {
    spawnSync("taskkill", ["/pid", String(pid), "/T", "/F"], {
      stdio: "ignore",
      windowsHide: true,
    });
  } catch {
    try {
      process.kill(pid, "SIGKILL");
    } catch {
      /* already dead */
    }
  }
}

/**
 * Killing the CLI does not stop the server-side session: it can keep editing
 * files after the timeout. Export the transcript for the autopsy, then delete
 * the session so no orphan work lands in the attempt workspace.
 */
function cleanupSession(attemptDir, sessionID, logName) {
  const sessionPath = path.join(logsDir, `${logName}.session.json`);
  const quoted = `"${sessionPath}"`;
  const exported = spawnSync(
    `opencode session export ${sessionID} > ${quoted}`,
    {
      cwd: attemptDir,
      shell: true,
      windowsHide: true,
      stdio: ["ignore", "ignore", "pipe"],
      timeout: 30000,
    },
  );

  const deleted = spawnSync(`opencode session delete ${sessionID}`, {
    cwd: attemptDir,
    shell: true,
    windowsHide: true,
    stdio: ["ignore", "pipe", "pipe"],
    timeout: 30000,
  });

  return {
    sessionID,
    exported: exported.status === 0,
    exportFile: path.relative(ROOT, sessionPath),
    deleted: deleted.status === 0,
    deleteOutput: `${deleted.stdout || ""}${deleted.stderr || ""}`.trim().slice(0, 500),
  };
}

function analyzeStdout(raw) {
  const result = {
    sessionIDs: [],
    costUSD: 0,
    tokens: { input: 0, output: 0, reasoning: 0, cacheRead: 0, cacheWrite: 0 },
    toolCounts: {},
    toolErrors: [],
    messages: [],
    errors: [],
    steps: 0,
  };

  for (const line of raw.split(/\r?\n/)) {
    if (!line.trim().startsWith("{")) continue;
    let event;
    try {
      event = JSON.parse(line);
    } catch {
      continue;
    }
    const sid = event.sessionID || event.part?.sessionID;
    if (sid && !result.sessionIDs.includes(sid)) result.sessionIDs.push(sid);

    if (event.type === "step_finish" && event.part) {
      result.steps++;
      result.costUSD += Number(event.part.cost) || 0;
      const t = event.part.tokens || {};
      result.tokens.input += Number(t.input) || 0;
      result.tokens.output += Number(t.output) || 0;
      result.tokens.reasoning += Number(t.reasoning) || 0;
      result.tokens.cacheRead += Number(t.cache?.read) || 0;
      result.tokens.cacheWrite += Number(t.cache?.write) || 0;
    }

    if (event.type === "tool_use" && event.part) {
      const name = event.part.tool || "unknown";
      result.toolCounts[name] = (result.toolCounts[name] || 0) + 1;
      const status = event.part.state?.status;
      if (status === "error") {
        result.toolErrors.push({
          tool: name,
          error: event.part.state?.error || "tool failed",
        });
      }
    }

    if (event.type === "text" && event.part?.text) {
      result.messages.push(event.part.text);
    }

    if (event.type === "error") {
      result.errors.push(event.error?.message || JSON.stringify(event.error));
    }
  }

  return result;
}

function runAttempt(n) {
  const attemptName = `attempt-${String(n).padStart(2, "0")}`;
  const attemptDir = path.join(runDir, attemptName);
  fs.mkdirSync(attemptDir, { recursive: true });

  if (opts.seed) {
    const seedDir = path.resolve(ROOT, opts.seed);
    if (!fs.existsSync(seedDir)) {
      throw new Error(`Seed directory not found: ${seedDir}`);
    }
    copySeed(seedDir, attemptDir);
  }

  const stdoutPath = path.join(logsDir, `${attemptName}.stdout.ndjson`);
  const stderrPath = path.join(logsDir, `${attemptName}.stderr.log`);
  const resultPath = path.join(logsDir, `${attemptName}.result.json`);
  const stdout = fs.createWriteStream(stdoutPath);
  const stderr = fs.createWriteStream(stderrPath);

  const startedAt = new Date();
  const started = Date.now();
  const cmd = [
    "opencode",
    "run",
    // NOTE: do not use --standalone here. On OpenCode 2.0.18 the private
    // `serve --stdio` server hangs before creating a session. Single sequential
    // runs against the shared service work; parallel runs deadlock, so keep
    // concurrency at 1.
    "--auto",
    "--format",
    "json",
    "-m",
    `"${opts.model}"`,
    "--file",
    `"${promptPath}"`,
    `"${message}"`,
  ].join(" ");

  console.log(`[${attemptName}] start`);

  return new Promise((resolve) => {
    let timedOut = false;
    let stdoutRaw = "";

    const child = spawn(cmd, {
      cwd: attemptDir,
      shell: true,
      windowsHide: true,
      // Critical: leaving stdin as a pipe makes `opencode run` wait for input
      // forever. Ignore stdin so it proceeds with the message argument.
      stdio: ["ignore", "pipe", "pipe"],
    });

    const timer = setTimeout(() => {
      timedOut = true;
      console.log(`[${attemptName}] timeout after ${opts.timeout}m, killing`);
      killTree(child.pid);
    }, opts.timeout * 60 * 1000);

    child.stdout.on("data", (chunk) => {
      stdoutRaw += chunk.toString();
      stdout.write(chunk);
    });
    child.stderr.on("data", (chunk) => stderr.write(chunk));

    child.on("error", (error) => {
      stderr.write(`\nspawn error: ${error.stack || error.message}\n`);
    });

    child.on("close", (code, signal) => {
      clearTimeout(timer);
      stdout.end();
      stderr.end();

      const durationMs = Date.now() - started;
      const analysis = analyzeStdout(stdoutRaw);
      const result = {
        attempt: n,
        dir: path.relative(ROOT, attemptDir),
        model: opts.model,
        startedAt: startedAt.toISOString(),
        endedAt: new Date().toISOString(),
        durationMs,
        exitCode: code,
        signal,
        timedOut,
        ...analysis,
        finalMessage: analysis.messages.at(-1) || "",
      };

      if (timedOut && analysis.sessionIDs.length) {
        result.sessionCleanup = analysis.sessionIDs.map((sessionID) => {
          const cleanup = cleanupSession(attemptDir, sessionID, attemptName);
          console.log(
            `[${attemptName}] session cleanup ${sessionID}: export=${cleanup.exported} delete=${cleanup.deleted}`,
          );
          return cleanup;
        });
      }

      fs.writeFileSync(resultPath, JSON.stringify(result, null, 2));

      const mins = (durationMs / 60000).toFixed(1);
      const cost = analysis.costUSD.toFixed(4);
      const tools = Object.entries(analysis.toolCounts)
        .map(([k, v]) => `${k}:${v}`)
        .join(" ");
      console.log(
        `[${attemptName}] done exit=${code} time=${mins}m cost=$${cost} steps=${analysis.steps} tools=[${tools}]`,
      );
      if (analysis.errors.length) {
        console.log(`[${attemptName}] errors: ${analysis.errors.join(" | ")}`);
      }
      resolve(result);
    });
  });
}

const queue = Array.from({ length: opts.runs }, (_, i) => i + 1);
const results = [];

async function worker() {
  while (queue.length) {
    const n = queue.shift();
    results.push(await runAttempt(n));
  }
}

console.log(`Run dir: ${path.relative(ROOT, runDir)}`);
console.log(`Model:   ${opts.model}`);
console.log(`Prompt:  ${path.relative(ROOT, promptPath)} (${prompt.length} chars)`);
console.log(`Attempts: ${opts.runs} (concurrency ${opts.concurrency}, timeout ${opts.timeout}m)`);

await Promise.all(Array.from({ length: Math.min(opts.concurrency, opts.runs) }, worker));

results.sort((a, b) => a.attempt - b.attempt);
const summary = {
  ...manifest,
  finishedAt: new Date().toISOString(),
  attempts: results.map((r) => ({
    attempt: r.attempt,
    dir: r.dir,
    exitCode: r.exitCode,
    timedOut: r.timedOut,
    durationMs: r.durationMs,
    costUSD: Number(r.costUSD.toFixed(6)),
    steps: r.steps,
    toolCounts: r.toolCounts,
    toolErrors: r.toolErrors.length,
    errors: r.errors,
    sessionIDs: r.sessionIDs,
    finalMessage: r.finalMessage,
  })),
  totalCostUSD: Number(results.reduce((sum, r) => sum + r.costUSD, 0).toFixed(6)),
};
fs.writeFileSync(path.join(runDir, "summary.json"), JSON.stringify(summary, null, 2));

console.log(`\nTotal cost: $${summary.totalCostUSD.toFixed(4)}`);
console.log(`Summary: ${path.relative(ROOT, path.join(runDir, "summary.json"))}`);
