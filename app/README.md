# MySenpai — student and teacher web app

A mobile-first, voice-first recitation tutor for Indian school students and teachers,
Classes 3–10. The student talks through a chapter one idea at a time. The tutor listens,
helps them complete the answer with progressive recall, corrects misconceptions, and ends
with a short learning summary. Teachers create classes, assign chapters and review what
each student said.

This is the working product build. It started as the v2 one-shot prompt-lab attempt in
`runs/20261123-010837-v2/attempt-01`, then became the MySenpai app.

## Run it

The app needs the FastAPI server and the Vite frontend running together.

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

Open http://localhost:5173.

Demo accounts:

- Student: `aryan@mysenpai.app` / `mysenpai123`
- Teacher (Science): `meera@mysenpai.app` / `mysenpai123`
- Teacher (Hindi / Marathi): `lata@mysenpai.app` / `mysenpai123`

## Install as a web app

The app ships a manifest and a service worker, so students and teachers can install it
from the browser. The install row appears in two places, never both on one screen:

- Signed out: inside the login card, under `New here? Create an account`.
- Signed in: in the account menu, above `Sign out`.

Android and desktop Chrome show the native install prompt. iPhone and iPad use
Share → Add to Home Screen, with an in-app three-step sheet. The row disappears when the
app is already running from the home screen, when the browser cannot install it, or after
a dismissal (30-day snooze).

The installed iPhone app gets a fresh storage container, so it asks for one sign-in. That
is an iOS rule, not a bug; the sheet says so before the user installs.

Test installability only from a production build:

```powershell
cd app
npm run build
npm run preview
```

The dev server deliberately unregisters any stale worker. The manifest is
`public/manifest.webmanifest`, the worker is `public/sw.js`, and the cache headers live in
`vercel.json` and `nginx.conf`. Offline, the app opens the cached shell; API data and
audio are never cached.

## Voice modes

The default is the browser fallback, so the app works without any external key:

```env
VOICE_PROVIDER=browser
STT_PROVIDER=browser
```

To use Sarvam:

```env
VOICE_PROVIDER=sarvam
STT_PROVIDER=sarvam
SARVAM_API_KEY=your-key
```

The browser never receives the Sarvam key. FastAPI proxies Saaras v4 realtime PCM
audio and Bulbul v4 Flash text-to-speech. The initial English voice is
`aparna_en_edtech` at pace `0.9`.

## Database

Local development uses SQLite (`api/data/mysenpai.db`). Set `TURSO_DATABASE_URL` and
`TURSO_AUTH_TOKEN` to use Turso in deployment. The Turso path uses a small pure-Python
`turso_serverless` SQLAlchemy dialect, so native libsql wheels are not required on
Windows.

## Current screens

- `/login` — student/teacher sign-in and demo accounts
- `/signup` — open account creation for students and teachers
- `/join`, `/join/:token` — join a class by code or invite link
- `/` — student home: streak, XP, assigned chapter, recent summary
- `/upload` — add your own chapter from notes or photos
- `/learn/:chapterId` — read the answers first
- `/recite/:chapterId` — language setup and the live recitation conversation
- `/report/session/:sessionId` — what landed, what to revisit, next step
- `/teacher` — teacher studio: classes, roster, recent recitations
- `/teacher/classes/:classId` — invite link and code, roster, assignments
- `/teacher/students/:studentId` — one student's chapters and recitations
- `/teacher/sessions/:sessionId` — transcript, progress and audio review

The old `/practice`, `/exam` and `TeacherOverviewPage` implementation is still in
the tree for reference, but the routes above are the live product.

## What works

- Real PostgreSQL-free persistence in SQLite/Turso, with auth and session ownership.
- Seeded Class 7 Science chapter: Nutrition in Plants, 6 ideas.
- English, Hindi and Hinglish question text; answers accepted across languages.
- Progressive recall: partial answer → next phrase → complete answer → independent retell →
  follow-up.
- Misconception traps (stomata, chlorophyll, symbiosis, leaf food, insectivorous plants).
- Typed fallback when the mic is denied or unsupported.
- Manual barge-in: tapping the mic stops the tutor's voice and starts listening.
- Session summaries saved to the database and visible after reload/cross-device login.
- Backend tests for auth, chapter privacy, session lifecycle, WebSocket recitation and
  the dialogue engine.

## Not built yet

- OCR / notes upload in the new stack (the old client-side upload page is not wired)
- session audio recording and teacher playback
- teacher class creation, join-code flow and assignment review UI
- Google login and Google Classroom
- LLM-assisted follow-ups and summaries
- Sarvam production keys; the adapter is ready, the default is the honest browser path

## Structure

```
app/  Vite + React + TypeScript
api/  FastAPI + SQLite/Turso
```
