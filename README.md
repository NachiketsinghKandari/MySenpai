# MySenpai

A voice-first recitation tutor for Indian school students in Classes 2–12. Students talk through a
chapter one question at a time; the tutor listens, helps them complete the answer, corrects
misconceptions, and saves a short learning summary.

The working product is split into:

- [`app/`](app/README.md) — Vite + React + TypeScript student and teacher surfaces
- [`api/`](api/README.md) — FastAPI + SQLite/Turso backend, auth, recitation WebSocket
  and Sarvam voice adapters

## Run it in one command (no keys needed)

```bash
docker compose up --build
```

Open <http://localhost:5173>. Log in with any demo account. The login screen
lists Aryan and Meera; Lata signs in with the same password.

| Role | Email | Password | Sees |
|---|---|---|---|
| Student | `aryan@mysenpai.app` | `mysenpai123` | both classes |
| Teacher (Science) | `meera@mysenpai.app` | `mysenpai123` | her class, her chapters |
| Teacher (Hindi / Marathi) | `lata@mysenpai.app` | `mysenpai123` | her class, her chapters |

This is the keyless path the submission rules ask for, and it is the path to
check after any change: the database seeds itself, the student can finish a
typed answer, and the teacher class view loads. No `.env` file and no account
setup are needed for the demo.

Demo accounts are local-only. The compose file sets `APP_ENV=dev` and
`SEED_DEMO=true`; outside dev and test the API refuses to seed, and a
production web build removes the demo buttons and prefilled credentials.

A teacher can make a class in the studio. The class page gives a short code and
an invite link; a student who opens the link, or types the code at `/join`,
joins that class and only then appears on the roster. A student can be in more
than one teacher's class, and each teacher sees only the recitations of chapters
she owns.

With no keys, voice falls back to the browser (`speechSynthesis` +
`SpeechRecognition`) and coaching falls back to the deterministic templates.
With keys, the same screens use Sarvam voice, Deepgram listening and the
LLM coach. Nothing else changes.

Requirements: Docker Compose 2.24 or newer (for the optional `env_file`). The
API container also runs Silero VAD locally, so the container is self-contained.

## What needs a key, and what does not

| Capability | No keys | With keys | Configuration |
|---|---|---|---|
| Login, chapters, sessions, progress, teacher view | works | works | none |
| Speech output | browser `speechSynthesis` | Sarvam Bulbul | `SARVAM_API_KEY`, `TTS_PROVIDER=auto` |
| Speech input | browser `SpeechRecognition` | Deepgram Nova-3 | `DEEPGRAM_API_KEY`, `STT_PROVIDER=auto` |
| Turn end / barge-in | browser's own end-of-speech | VAD + endpointing | `DEEPGRAM_ENDPOINTING_MS` |
| Grading | deterministic key-point matcher | + semantic coverage | `LLM_BASE_URL`, `LLM_API_KEY` |
| Coaching | template ladder | + live coach | same as grading |
| Answer extraction from photos | off | vision model | `LLM_VISION_MODEL` |
| Storage | local disk | S3/R2 | `OBJECT_STORAGE=auto` |

One rule to keep: a **forced** provider without its key stops the API on
purpose (`STT_PROVIDER=deepgram` with no key is an error, not a silent
downgrade). Keep `auto` in `.env.example` so a keyless clone still starts.

Browser speech is not offline — Chrome's recogniser is cloud-backed — and
Firefox/Brave may have no recogniser at all. The app detects that and asks the
child to type instead, which is the "key not set" behaviour the brief wants.
Voice also needs a secure context: `https://` or `localhost`, never a plain
`http://` IP address.

## The cost of a lesson

Every voice session writes a measured price to `learning_sessions.cost` and
logs one line when the socket closes:

```
Session ses-… cost: 0.34 INR (0.11 INR/min): tts 0.00 (saved 0.42),
stt 0.28 for 34.2s, llm 0.05 over 1 calls
```

`GET /api/sessions/{id}` returns the same object as `cost`. The useful number is
**₹/minute**, not ₹/question: a chapter with six short turns and one with two
long answers are only comparable that way. The rate card is in `.env.example`
(`*_INR_*`); override it when a provider contract changes.

Two things keep it low:

1. **Stored speech.** `python -m app.prewarm_audio` compiles every static line of the
   question bank — prompt, hint, full model answer, each model sentence, each
   recall chunk, each point's own words and the fixed verdicts — into one WAV
   per line, addressed by the hash of its text, voice and pace. A correction is
   one clip: a complete sentence from the model answer, never a bare label
   ("carbon dioxide") and never a cue question. The ladder ends on the full
   model answer, so a question never closes on a fragment. The only question
   the child hears is the authored prompt. A line is synthesized once for the
   whole product, not once per child. One line is not stored on its own, though: a continuation. When the
   child stops inside the model answer, the tutor echoes their last three words
   and gives the next two content words. The answer clip is already in the
   session cache with word marks, so this is a byte slice of that clip (from
   the first echoed word's `start_ms` to the last continuation word's `end_ms`), not a new
   synthesis and not a provider call inside the pause. If the clip is missing
   or its marks are the local envelope rather than the aligned pass, the same
   line falls back to live synthesis. The compiler also records word
   start/end times, so a stuck word is replayed by seeking inside the stored
   clip (`GET /api/voice/word?question_id=…&index=…`) instead of paying for
   another synthesis. Run it once a day; a second run in the same day
   synthesizes nothing:

   ```bash
   cd api && python -m app.prewarm_audio --dry-run   # what is missing, ₹0 spent
   cd api && python -m app.prewarm_audio             # compile the missing lines
   cd api && python -m app.prewarm_audio --prune --dry-run   # stale rows and bytes
   cd api && python -m app.prewarm_audio --prune             # delete them
   ```

   `--prune` deletes stored speech whose identity no longer matches the
   current settings — an old `ASSET_VERSION`, voice, model, pace or sample
   rate — together with its object. It compiles nothing and ignores
   `--chapter`. Content that left the question bank is not pruned here; that
   is a separate content-lifecycle job. Run the dry-run first.

   A line that is not compiled — a name, a number, a runtime coaching sentence —
   still falls through to Sarvam. The cache is a fast path, never a dependency.

   Word marks come from the clip itself. The compiler runs one Deepgram pass
   over each finished WAV and maps the recognized words back to the authored
   text by position, so a misspelt transcript word still takes its own slot.
   If that pass fails, the local PCM estimate is used instead. Existing clips
   can be upgraded without re-synthesizing them:

   ```bash
   cd api && python -m app.backfill_word_marks --dry-run          # rows and ₹ estimate
   cd api && python -m app.backfill_word_marks --concurrency 8    # backfill the marks
   ```

   `TTS_ALIGNMENT_ENABLED=false` skips the pass entirely. The row records
   `marks_source` (`stt-nova3-v1` or `envelope-v1`) so a backfill is idempotent.

2. **Speech-gated listening.** The microphone stays open for barge-in, but only
   the child's speech (plus a ~2.4 s endpointing tail) is forwarded to Deepgram
   or Sarvam. The tutor's own voice and the silence between turns are no longer
   billed, and the local Silero VAD still sees every frame, so interrupting the
   tutor works exactly as before. `STT_GATE_ENABLED=false` restores the old
   always-streaming behaviour. One pause number, 2.0 s, ends a turn for every
   provider and language. If the fragment is a continuation of the model answer,
   the tutor says the next few words instead of grading; a finished or off-track
   turn is graded.

**The end of a question.** When the child has said every point, the next
question follows; the model answer is not replayed and no fixed praise line is
added.
If half or fewer of the points are missing, or a point needed correction, Tara
says the full answer once and moves on. When more than half the points are
missing, or the child never got started, the answer card becomes a read-along:
the child says the answer once more, and an incomplete repeat closes the
question for practice. Coverage is measured on the authored key points, so a
short fluent answer is not punished for using fewer words than the model
sentence. A 20-second cap means a silent child never leaves the lesson sitting
on an open read-along. The policy is pure and lives in
`api/app/tutor/pedagogy/lesson_policy.py`; the tutor only executes it.

**Changing question content.** Authored questions carry `origin` and
`content_version`. `sync_authored_questions()` runs from `init_db()` and updates
only seed-owned rows below the current `QUESTION_CONTENT_VERSION`; a teacher edit
or an uploaded chapter is never overwritten. Bump that constant in
`api/app/seed.py` when a prompt, hint, answer or point's spoken form changes, then
run the prewarm dry-run and compile the new lines. Do not edit the production
database by hand.

Production cron (03:00 daily, one-shot container):

```cron
0 3 * * * cd /srv/mysenpai && docker compose run --rm api python -m app.prewarm_audio
```

## Verify it

```bash
python3 scripts/smoke.py --base http://127.0.0.1:8010
```

It checks, in order: API health, student login, seeded chapters, teacher login,
the teacher class view, session creation, and a real tutor reply to a typed
answer over the WebSocket. Each line prints PASS, FAIL or SKIP, and the exit
code is non-zero on failure. Add `--base http://localhost:5173` to test the
nginx proxy path as well. The last step needs `websockets` (already a
dependency of the API); without it that step is skipped and everything else
still runs.

The test creates one session and ends it, so run it before you record a demo,
not during one. `--keep` leaves the session open for inspection.

For the part typed transcripts cannot test, speak a real answer into the voice
socket at talking pace:

```bash
python3 api/scripts/stream_answer.py --text "plants use sunlight and water to make food"
python3 api/scripts/stream_answer.py --text "..." --wpm 60 --pause-at 3.0 --pause-ms 2000
python3 api/scripts/stream_answer.py --text "..." --barge-text "wait i have a question"
```

On macOS it synthesizes with `say` and streams 20 ms PCM frames in real time, so
VAD, endpointing, the confirmation window and barge-in all run as they would in
a lesson. It prints a timestamped timeline, the last speech end → final → reply
latencies, how many spoken words were recognised, and whether the same final was
graded twice. `--base` targets a deployed API; `--audio` takes a WAV (mono,
16-bit, 16 kHz) instead of synthesizing.

## Bring your own model

The reasoning layer is a plain OpenAI-compatible client, so any
`/chat/completions` endpoint and any model works:

```bash
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=...
LLM_MODEL=gpt-4.1-mini
LLM_VISION_MODEL=gpt-4.1-mini
# Extra headers, as a JSON object, when a gateway needs them:
# LLM_HEADERS={"Some-Provider-Header": "required"}
```

That covers answer extraction, semantic coverage and the live coach. Leave the
keys blank and those features turn off; grading and coaching fall back to the
deterministic ladder.

The voice layer is **not** a generic OpenAI client. There are three adapters —
Deepgram, Sarvam and the browser — and turn-taking depends on streaming
interim transcripts and endpointing, which a one-shot transcription endpoint
does not provide. Adding another vendor is one `api/app/providers/<vendor>/`
module implementing `api/app/providers/contracts.py` plus one entry in
`api/app/providers/registry.py`. The routers do not import vendor classes.

## Deploy on a VPS

The same compose file works behind a TLS proxy (Caddy, nginx, Cloudflare
Tunnel). Five things that are not optional:

1. **HTTPS.** `getUserMedia` and `SpeechRecognition` only run in a secure
   context. `http://<server-ip>:5173` shows no microphone prompt; the app now
   says so instead of blaming permissions.
2. **A real `JWT_SECRET`.** The value in the repo is public. Anyone who keeps
   it lets a stranger forge a sign-in token for any account. Generate one with
   `python3 -c "import secrets;print(secrets.token_urlsafe(48))"` and set it in
   `api/.env`. The API refuses to start on a public origin when the repo
   default is still in place.
3. **Origins.** Set `WEB_ORIGIN` and `ALLOWED_ORIGINS` to the real public
   origin, e.g. `https://demo.example.com`.
4. **Upload size.** `app/nginx.conf` caps a request at 180 MB, enough for
   twenty phone photos. Raise `client_max_body_size` if that is not enough.
5. **One volume, one seed.** Keep the `mysenpai-data` volume. Delete it only
   when you want a fresh database; the seed runs on an empty one.

Three limits are on by default: login allows 10 attempts per email + IP,
registration allows 30 per client IP, and class-code joining allows 10 per
account, each in 10 minutes (`LOGIN_RATE_LIMIT`, `REGISTER_RATE_LIMIT`,
`JOIN_RATE_LIMIT`, `RATE_LIMIT_WINDOW_SECONDS`). Login is keyed by email + IP
so one account cannot be sprayed and a shared classroom IP does not lock out
the rest of the class; joins are keyed by account for the same reason. The
counter lives in the API process, so it resets on restart and is per
container. That is enough for one API container; a multi-replica deployment
would need a shared store. Every response also carries
`Referrer-Policy: no-referrer`, so a class link's token is not handed to third
parties, and `X-Content-Type-Options: nosniff`.

Invite tokens travel in the URL path, which means a reverse proxy that logs
request paths will log them. Either keep access logs short-lived or move the
token to the URL fragment if that matters to you.

The bundled nginx already forwards `Upgrade` for `/ws/`, so a TLS proxy in
front only needs to pass WebSocket upgrades through (Caddy does by default).

### Automatic API deploys from `main`

`.github/workflows/deploy.yml` redeploys the API after the `gate` workflow
passes on `main` (and on demand from the Actions tab). It opens an SSH session
to the VPS and runs `scripts/deploy-api.sh`, which force-syncs the checkout to
`origin/main`, rebuilds the `api` image, recreates only that container, and
waits for `/api/health` before reporting success. Vercel already deploys the
frontend on its own, so this workflow owns only the API.

The SSH key is not a general login: its `authorized_keys` entry uses a forced
command pointing at `scripts/github-deploy-entry.sh`, so the key can start a
deploy of `origin/main` and nothing else.

One-time setup on the VPS:

1. Install the entry point outside the checkout, so the first deploy can
   update a tree that does not contain it yet:

   ```sh
   install -m 755 scripts/github-deploy-entry.sh ~/bin/mysenpai-deploy
   ```

2. Append the workflow's public key with the forced command (and no other
   permissions) to `~/.ssh/authorized_keys`:

   ```text
   restrict,command="/home/YOU/bin/mysenpai-deploy" ssh-ed25519 AAAA... github-actions@mysenpai-deploy
   ```

3. Add these repository secrets under **Settings → Secrets and variables →
   Actions**: `VPS_HOST`, `VPS_PORT`, `VPS_USER`, `VPS_SSH_KEY`, and
   `VPS_KNOWN_HOSTS` (the output of
   `ssh-keyscan -t rsa,ecdsa,ed25519 "$VPS_HOST"`).

Run the same deploy by hand on the VPS with `./scripts/deploy-api.sh`. It keeps
untracked files such as `api/.env` and `docker-compose.override.yml`, and
serialises concurrent runs with a lock file.

## Deploy the web app on Vercel

The frontend is a static Vite build, so Vercel can serve it as-is. The project
lives in `app/`, and `app/vercel.json` supplies the one thing a client-routed
app cannot live without: a rewrite of every path to `index.html`, so
`/recite/...`, `/learn/...` and `/teacher/...` survive a refresh or a direct
link.

| Vercel setting | Value |
|---|---|
| Root Directory | `app` |
| Framework Preset | Vite (detected) |
| Build Command | `npm run build` |
| Output Directory | `dist` |
| Environment variable | `VITE_API_BASE=https://<api-domain>` |

Add `VITE_API_BASE` to **both Production and Preview**. Use the API's stable host, not
the preview deployment's own host: the frontend preview URL changes on every push, but the
API URL does not. Changing the variable only takes effect on the next build, so redeploy
after saving it.

If the app shows `API address not configured`, the Preview environment is missing the
variable, or the last preview was built before it was added. Check the Vercel project's
Environment Variables, then redeploy the preview.

On the API side, allow the web origin:

```bash
ALLOWED_ORIGINS=https://mysenpai-tutor.vercel.app
# Every preview deploy gets a new host; this keeps previews working too:
ALLOWED_ORIGIN_REGEX=^https://mysenpai-[a-z0-9-]+\.vercel\.app$
```

Two things to know:

- `VITE_API_BASE` is baked into the bundle at build time. Changing it means a
  redeploy, not just an env edit. If it is missing, the app shows a banner instead of
  silently calling `127.0.0.1`.
- The API must be HTTPS/WSS (a Cloudflare tunnel or the VPS with TLS). A Vercel
  page is HTTPS, so an `http://` API is blocked as mixed content, and browsers
  only grant the microphone on `https://` or `localhost`.

Vercel does not proxy WebSockets, and it does not need to: the browser opens
the voice socket directly against `VITE_API_BASE`, upgrading `https` to `wss`.

## If you are an agent

Read this section first, then stop reading the rest of the file until you need
the prompt-lab history.

1. **Start keyless.** `docker compose up --build`, then
   `python3 scripts/smoke.py`. Do not create an `api/.env` to get started;
   the app must work without it.
2. **Run the smoke test after every change.** A UI change is not done because
   it compiles; the tutor must still reply to a typed answer.
3. **Only add keys to unlock a capability**, using the table above. Copy
   `api/.env.example` to `api/.env` and fill the specific block you need.
4. **Keep provider defaults on `auto`.** A forced provider without a key is a
   startup error by design.
5. **Where things live.** `api/app/tutor/engine/tutor_processor.py` is the turn
   loop, `api/app/tutor/pedagogy/grading.py` grades,
   `api/app/tutor/pedagogy/coaching.py` is the deterministic ladder and the
   continuation, `api/app/tutor/pedagogy/lesson_policy.py` closes a question,
   `api/app/tutor/language/` is the one language registry (one data module per
   language), `api/app/providers/contracts.py` defines the adapter boundary and
   `registry.py` selects a vendor, `api/app/voice/` owns `word_marks.py`,
   `speech_gate.py`, `voice_activity.py`, `voice_catalog.py`, `speech_assets.py`
   and `cached_speech.py`, `app/src/pages/RecitePage.tsx` is the student voice
   surface, `app/src/styles.css` and `app/src/learn.css` are the design system.
   The pipeline diagram and naming rules are in `docs/architecture.md`. UI
   changes follow `AGENTS.md`.
6. **Before calling it finished:** `./scripts/gate.sh` (pyflakes, backend
   tests with a timeout, `npm ci`, build and frontend tests), then
   `node .opencode/skills/interface-craft/scripts/audit-ui.mjs` and
   `python3 scripts/smoke.py`. CI runs the same gate on Python 3.11/3.13 and
   Node 22.

## Pull request notes

Every PR description starts with a **Change mix** table so a large diff does not
disguise a small change:

| Kind | Counts |
|---|---|
| Code | `app/`, `api/`, configs, tests |
| Docs / notes | README, `notes/`, research |
| Assets | screenshots, icons, fixtures |

Report approximate added lines for code vs docs/notes, and call out screenshots
separately because they are binary. Keep discovery notes out of a code PR unless
the notes are the change; put them in a separate docs PR. If a PR is mostly
notes, say so in the title or the first line.

## Local development without Docker

```bash
# terminal 1 — API
cd api
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,turso]"
uvicorn app.main:app --host 127.0.0.1 --port 8010
```

```bash
# terminal 2 — web
cd app
npm install
npm run dev
```

Open <http://localhost:5173>. The API also works with no `.env` here: the
defaults are SQLite, local disk, and browser voice. `docker-compose.yml` and
the Dockerfiles are the supported way to run both together.


### UI direction prototype

The Lamp & Leaf UI direction is the prototype itself: [`app/public/design/`](app/public/design/)
holds the tokens (`design.css` `:root`) and the screens, and
[`.opencode/skills/interface-craft/references/mysenpai.md`](.opencode/skills/interface-craft/references/mysenpai.md)
is the enforcement layer for roles, tokens and authored exceptions. The clickable prototype is a
static, no-dependency page served by Vite:

```text
http://localhost:5173/design/index.html
```

It is intentionally separate from the React app so the live screens stay coherent while the
direction is reviewed. See [`app/public/design/README.md`](app/public/design/README.md).

With no keys the app uses the browser's own speech support. Add
`SARVAM_API_KEY` for Bulbul v4 Flash voice and `DEEPGRAM_API_KEY` for Nova-3
listening, keeping both providers on `auto`; the routing lines in the API log
name the provider each language resolved to. See [`api/README.md`](api/README.md).

## History: the prompt lab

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
