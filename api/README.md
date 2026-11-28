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
`STT_PROVIDER=browser`). Set both to `sarvam` and provide `SARVAM_API_KEY` to use
Saaras v4 realtime STT and Bulbul v4 Flash TTS through the official `sarvamai`
Python SDK. The browser never receives the Sarvam key; the FastAPI WebSocket
proxies audio.

## Turso

Set `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` in `.env`, and install the extra:

```powershell
pip install -e ".[dev,turso]"
```

`db.py` switches to a small SQLAlchemy dialect backed by `turso_serverless`
(pure-Python HTTP), so the native libsql extension is not required on Windows.
Local development still uses the standard SQLite driver.

## Recitation WebSocket

`ws://localhost:8010/ws/sessions/{session_id}?token={jwt}`

Client sends:

- `{"type":"audio","data":"<base64 PCM16 16k mono>"}` when using Sarvam STT
- `{"type":"transcript","text":"...","final":true}` for browser STT or typed fallback
- `{"type":"silence"}` / `{"type":"interrupt"}` / `{"type":"end"}`

Server sends `ready`, `question`, `assistant`, `transcript.partial`,
`transcript.final`, `progress`, `speech.start`, `speech.stop`, `summary`.

## Tests

```powershell
pytest
```
