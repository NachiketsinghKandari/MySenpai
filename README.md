# MySenpai

A voice-first recitation tutor for Indian school students. Students talk through a
chapter one question at a time; the tutor listens, helps them complete the answer, corrects
misconceptions, and saves a short learning summary.

The working product is split into:

- [`app/`](app/README.md) — Vite + React + TypeScript student and teacher surfaces
- [`api/`](api/README.md) — FastAPI + SQLite/Turso backend, auth, recitation WebSocket
  and Sarvam voice adapters

## Run it

```powershell
# terminal 1
cd api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,turso]"
uvicorn app.main:app --host 127.0.0.1 --port 8010
```

```powershell
# terminal 2
cd app
npm install
npm run dev
```

Open http://localhost:5173 and use the Aryan demo account.

### UI direction prototype

The Lamp & Leaf UI direction, boot.dev teardown and mobile QA contract live in
[`docs/research/ui-direction.md`](docs/research/ui-direction.md). The clickable prototype is a
static, no-dependency page served by Vite:

```text
http://localhost:5173/design/index.html
```

It is intentionally separate from the React app so the live screens stay coherent while the
direction is reviewed. See [`app/public/design/README.md`](app/public/design/README.md).

The default voice mode is the browser fallback. Set `VOICE_PROVIDER=sarvam`,
`STT_PROVIDER=sarvam` and `SARVAM_API_KEY` in `api/.env` for Saaras v4 streaming STT
and Bulbul v4 Flash TTS. See [`api/README.md`](api/README.md).

## Prompt lab

The product started as a one-shot prompt experiment. The lab's product was **the
prompt**, not the app it generated. The loop was:

1. Write a prompt in `prompts/`.
2. Run it N times in clean, isolated directories with `deepseek-v4.1-flash#max`.
3. Inspect what it built, how it got there, and where it failed.
4. Change one or two things in the prompt.
5. Re-run and compare. Keep the version that survives more attempts.

## Why the harness is opinionated

A one-shot prompt is only as good as its worst plausible attempt. A single
successful run proves almost nothing: the model may have guessed well. We run
multiple attempts because the failure modes (invented APIs, skipped states,
broken build, decorative-only UI) are stochastic. Every attempt must stand on
its own, so:

- Each attempt gets a fresh directory and never sees the other attempts.
- The prompt is attached as a file, not typed into a shell command.
- Logs live outside the workspace so the generated product stays clean.
- The harness message (`harness-message.txt`) is fixed and versioned. It is part
  of the experiment, not a hidden nudge.
- No follow-up messages, hints, or manual fixes. If it does not finish, that is
  data.

## Layout

```
app/               working MySenpai frontend
api/               working MySenpai FastAPI backend
prompts/           prompt versions under test (v0, v1, ...)
seed/              optional starter files copied into every attempt
scripts/run.mjs    isolated one-shot runner
scripts/check.mjs  generic install/build/test/static checks
runs/<stamp>-<label>/
  prompt.md        exact prompt used
  manifest.json    model, hash, config
  summary.json     exit codes, cost, tokens, tool calls
  logs/            raw NDJSON + per-attempt result
  attempt-01/      the generated product
  attempt-02/
  attempt-03/
  report.md        written after review
```

## Commands

```powershell
# one attempt per prompt version (the default)
node scripts/run.mjs --prompt prompts/v1.md

# optional: extra attempts when we want a convergence check
node scripts/run.mjs --prompt prompts/v1.md --runs 3 --concurrency 1

# with a starter scaffold
node scripts/run.mjs --prompt prompts/v1.md --seed seed/
```

Keep concurrency at 1: multiple OpenCode servers contend for the same local
database and can hang before creating a session. Sequential extra attempts are
fine; parallel ones are not.

Runs default to a 60-minute timeout. On timeout the runner exports the session
transcript and deletes the server-side session. Killing the CLI alone is not
enough: the session can keep editing the workspace afterwards.

Then check what was built:

```powershell
node scripts/check.mjs runs/<run-dir>
```

## Evaluation

Read `rubric.md`. For every attempt record:

- did it finish without asking a question?
- did install/build/typecheck/test pass?
- does the app actually run and do the core loop?
- which explicit requirements are missing or invented?
- what did the prompt leave ambiguous, and what did the model guess?
- time, cost, tool calls, and late-session thrash

Then write `runs/<run-dir>/report.md` with a failure-mode table, a prompt
autopsy, and a concrete diff for the next prompt version. Change one variable at
a time when possible.

## Rules of thumb for the prompt itself

- Define the product's **core loop** and the **done state**, not just the vibe.
- Name the stack only when the choice matters for evaluation.
- Pin the data model and the non-negotiable screens.
- State what "finished" means: builds, runs, no TODOs, no placeholder buttons.
- Include the unhappy paths and the empty state; one-shot models default to the
  happy path.
- Give a verification recipe the agent must execute before stopping.
- Do not over-specify visual details; leave room for taste. Do specify
  hierarchy, density, and responsive behavior.
- Keep the prompt short enough that every line is load-bearing.
