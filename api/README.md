# MySenpai API

FastAPI + SQLite/Turso backend for the voice recitation slice.

## Local setup

```powershell
cd api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env
uvicorn app.main:app --reload --port 8010
```

The API creates `api/data/mysenpai.db` on first start and seeds:

- Teacher: `meera@mysenpai.app` / `mysenpai123` (Science, owns Nutrition in Plants)
- Teacher: `lata@mysenpai.app` / `mysenpai123` (Hindi / Marathi, owns those chapters)
- Student: `aryan@mysenpai.app` / `mysenpai123` (enrolled in both classes)
- Class: Meera ma'am's class, join code `SUN-7B-24`
- Class: Lata ma'am's language class, join code `LANG-7B-24`
- Chapter: Class 7 Science — Nutrition in Plants, 6 questions
- Assignment: Nutrition in Plants · recitation

## Voice providers

Both providers default to `auto`, which is the honest behaviour: with keys,
English uses Deepgram and other languages use Sarvam; with no keys, the app
falls back to the browser's own speech support instead of failing to start.
A *forced* provider without its key is a startup error.

- `VOICE_PROVIDER=sarvam` uses Bulbul v4 Flash TTS for every language.
- `STT_PROVIDER=deepgram` uses Deepgram Nova-3 for English and falls back to
  Sarvam Saaras for Hindi, Hinglish and Marathi.
- `STT_PROVIDER=sarvam` uses Saaras v4 for all languages.

Required keys (only for the paid providers):

- `SARVAM_API_KEY` — TTS, and STT for Indic languages.
- `DEEPGRAM_API_KEY` — English STT.

The browser never receives provider keys; FastAPI proxies audio. To check the
whole loop from another shell, run `python3 scripts/smoke.py` from the repo
root; it also verifies the keyless path.

Deepgram TTS (Aura) is intentionally not enabled yet: Aura has no Hindi or
Marathi voices, and Sarvam already covers TTS for every mode.

The app uses one WebSocket path: `/ws/pipecat/sessions/{session_id}`. When no
realtime STT/TTS provider is configured, the same route runs the keyless
browser fallback: the browser sends `transcript` frames and receives text for
its own speech synthesis. There is no second tutor runtime.

On Windows, Pipecat's Silero VAD needs a known-good ONNX Runtime build; the
project pins `onnxruntime==1.20.1` for Windows. Linux deployments can use the
current ONNX Runtime.

### VAD alternatives

`VAD_PROVIDER` selects the frame-level detector:

- `silero` (default) — MIT, no API key, 8/16 kHz.
- `ten` — install `pip install ten-vad`; no API key, but Apache-2.0 with
  additional Agora conditions. Review the licence before shipping.
- `firered` — install `pip install -e ".[vad-firered]"`, download the model, and
  set `FIRERED_VAD_MODEL_DIR`; Apache-2.0, no API key, 16 kHz, needs torch.

None of the VAD choices require an API key. Sarvam remains required for TTS,
and Deepgram is optional for English STT.

## Schema migrations

The schema is owned by Alembic. `init_db()` runs `alembic upgrade head` on
startup. A database created before migrations existed is adopted once: the
app creates any missing tables, applies the old additive column upgrades, and
stamps `0001_baseline`. After that stamp, only migration files change the
schema; the legacy helpers do not run again.

Add a migration whenever a model changes:

```powershell
cd api
alembic revision --autogenerate -m "what changed"
alembic upgrade head
```

`tests/test_schema_migrations.py` builds a fresh database from the baseline and
fails if the migration and `Base.metadata` drift apart. Do not edit a revision
that has already shipped; add a new one.

## Turso

Set `TURSO_DATABASE_URL` to the database's `libsql://` URL and
`TURSO_AUTH_TOKEN` to a **database** auth token (not the platform API token),
then install the extra:

```powershell
pip install -e ".[dev,turso]"
```

`db.py` switches to a small SQLAlchemy dialect backed by `turso_serverless`
(pure-Python HTTP), so the native libsql extension is not required on Windows.
Local development still uses the standard SQLite driver when
`TURSO_DATABASE_URL` is absent.

The dialect overrides pysqlite's connect hook because `turso_serverless` does
not expose `create_function()`; MySenpai does not use SQLite's `regexp()` or
`floor()` helpers. This has been verified against a live Turso database:
schema creation, demo seeding, session writes, summaries, and a second login
all persist.

## Object storage (Cloudflare R2)

R2 is the storage system for every artifact the product keeps: session audio,
student notes, teacher exports and future attachments. The layer is generic;
`object_storage.py` exposes `put_file`, `delete`, `presigned_get_url` and
`local_path`, with a key prefix per feature:

```text
audio/sessions/2026/11/ses-.../aud-....wav
notes/usr-.../note-....md
exports/classrooms/cls-.../2026-11.pdf
```

Configuration:

```env
OBJECT_STORAGE=auto          # auto | r2 | local | off
R2_ACCOUNT_ID=
R2_ACCESS_KEY_ID=
R2_SECRET_ACCESS_KEY=
R2_BUCKET=mysenpai-storage
# R2_ENDPOINT=https://<account>.r2.cloudflarestorage.com
# R2_PUBLIC_BASE_URL=
```

`auto` uses R2 when all R2 values are present and falls back to
`STORAGE_LOCAL_DIR` (default `./data/storage`) for development. `local` forces
disk, `off` disables writes. The API logs the active backend at startup.
`presigned_put_url()` mints a short-lived URL so a browser can upload notes or
attachments directly to R2 without proxying bytes through the API.

Session microphone audio is written to `data/storage/spool/` while the child
speaks, then uploaded when the pipeline stops. It is never buffered in memory.
A failed upload stays in `data/storage/pending/` and is retried at the next
startup. Metadata lives in the `session_audio` table; `GET
/api/sessions/{id}/audio` redirects to a presigned R2 URL (or streams the local
file in development). Recordings expire after `AUDIO_RETENTION_DAYS`.

Before production: enable R2 in the Cloudflare dashboard, create a bucket and
an S3 API token scoped to it, configure CORS for browser playback, and add a
lifecycle rule as a backstop to the application-level retention job.

## Recitation WebSocket

Path: `ws://localhost:8010/ws/pipecat/sessions/{session_id}?token={jwt}`

The browser sends compact JSON:

- `{"type":"audio","data":"<base64 PCM16 16k mono>"}` when using Sarvam or Deepgram STT
- `{"type":"transcript","text":"...","final":true}` for browser STT or typed fallback
- `{"type":"silence"}` / `{"type":"interrupt"}` / `{"type":"end"}`

The socket emits `ready`, `question`, `assistant` (streaming text),
`assistant.start`, `assistant.audio` (base64 PCM), `assistant.end`,
`transcript.partial`, `transcript.final`, `progress`, `speech.start`,
`speech.stop`, `trap` and `summary`. In browser-TTS mode, `assistant` carries
the text with no audio and the client speaks it.

## Meaning before words

`services/coverage.py` maps a spoken answer onto the question's own key points
with one small model call. It never invents a point or writes a line; the
deterministic matcher in `services/dialogue.py` stays as the fallback when the
LLM is off or slow. Set `SEMANTIC_GRADER_ENABLED=false` to use words only.

The reading view is a separate payload on purpose:

- `GET /api/chapters/{id}/study` returns each question with its model answer
  and key points.
- `GET /api/chapters/{id}` never carries the answer key.

## Uploads

A chapter accepts up to `CHAPTER_MAX_PAGES` photographed pages (default 20,
capped at 50). The web app reads the same number from
`GET /api/materials/limits`, so the UI and the server cannot drift.

## Tests

```powershell
pytest
```
