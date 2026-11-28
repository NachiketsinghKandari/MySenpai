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

- Teacher: `meera@mysenpai.app` / `mysenpai123`
- Student: `aryan@mysenpai.app` / `mysenpai123`
- Class: Meera ma'am's class, join code `SUN-7B-24`
- Chapter: Class 7 Science — Nutrition in Plants, 6 questions
- Assignment: Nutrition in Plants · recitation

## Voice providers

The default is the honest browser fallback (`VOICE_PROVIDER=browser`,
`STT_PROVIDER=browser`).

- `VOICE_PROVIDER=sarvam` uses Bulbul v4 Flash TTS for every language.
- `STT_PROVIDER=deepgram` uses Deepgram Nova-3 for English and falls back to
  Sarvam Saaras for Hindi, Hinglish and Marathi.
- `STT_PROVIDER=sarvam` uses Saaras v4 for all languages.

Required keys:

- `SARVAM_API_KEY` — TTS, and STT for Indic languages.
- `DEEPGRAM_API_KEY` — English STT when `STT_PROVIDER=deepgram`.

The browser never receives provider keys; FastAPI proxies audio.

Deepgram TTS (Aura) is intentionally not enabled yet: Aura has no Hindi or
Marathi voices, and Sarvam already covers TTS for every mode.

The app uses two WebSocket paths:

- `/ws/pipecat/sessions/{session_id}` — Pipecat orchestration
- `/ws/sessions/{session_id}` — legacy direct-Sarvam/browser fallback

The frontend automatically uses the legacy path when no realtime STT provider
is configured.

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

## Recitation WebSocket

Pipecat path: `ws://localhost:8010/ws/pipecat/sessions/{session_id}?token={jwt}`

Legacy path: `ws://localhost:8010/ws/sessions/{session_id}?token={jwt}`

The browser sends the same compact JSON on both paths:

- `{"type":"audio","data":"<base64 PCM16 16k mono>"}` when using Sarvam or Deepgram STT
- `{"type":"transcript","text":"...","final":true}` for browser STT or typed fallback
- `{"type":"silence"}` / `{"type":"interrupt"}` / `{"type":"end"}`

The Pipecat path emits `ready`, `question`, `assistant` (streaming text),
`assistant.start`, `assistant.audio` (base64 PCM), `assistant.end`,
`transcript.partial`, `transcript.final`, `progress`, `speech.start`,
`speech.stop`, `trap` and `summary`.

## Tests

```powershell
pytest
```
