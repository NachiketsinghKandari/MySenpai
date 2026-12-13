# MySenpai — living spec

## What the app is
Voice-first recitation tutor for Indian school students (grades 1–10). Students talk through a
chapter one question at a time; the tutor (Tara) listens, completes answers, corrects
misconceptions, and saves a summary. Teachers own chapters/classes and read every session.

## Stack
- `api/` — FastAPI + SQLAlchemy, SQLite locally / Turso in prod. Alembic migrations in
  `api/migrations/versions/` (head: `0012_review_chapter_nullable`). Voice vendors
  (Sarvam/Deepgram) behind `providers/registry.py`; browser TTS/STT is the keyless fallback.
- `app/` — React 19 + Vite + hand-written CSS. Design system: **Marigold & Ink** (locked register:
  `docs/design/DECISIONS.md`). Clarity ratchet: `scripts/check_code_clarity.py` (RecitePage.tsx
  frozen at 2379 lines, tutor_processor at 2295, etc. — never grow a baselined file/function).

## Auth / roles
- Email + password, JWT. No external auth provider.
- Seeded demo accounts (local & preview, password `mysenpai123`):
  - Student: `aryan@mysenpai.app` (both classes, streak 3)
  - Teacher (Science): `meera@mysenpai.app`
  - Teacher (Hindi/Marathi): `lata@mysenpai.app`
- Seeding: `APP_ENV=dev` + `SEED_DEMO=true` (compose sets both; prod refuses to seed).
  Demo buttons + prefilled credentials are dev-only.

## Data model (spaced repetition, migration 0011/0012)
- `question_review_states` — one row per (student, question): `next_due_at`, `interval_days`,
  `repetitions`, `lapses`, `last_practised_at`, `last_clean_at`, `last_outcome`
  (`clean|partial|practice`), `last_session_id`. Absence of a row = "not due".
- `learning_sessions.kind` (`chapter|review`), `review_scope` (`mix` for now), `review_scope_id`,
  `review_minutes`; `chapter_id` is NULL on review sessions.
- `question_progress.position` — 0-based order of a question inside its session (review sessions
  stamp it at creation; chapter sessions leave it NULL and fall back to `Question.number`).

## Spaced-review ladder (`api/app/tutor/pedagogy/review_state.py`)
- Outcome per practised question from its progress row: not complete → `practice`; complete with
  assisted/practiced points → `partial`; else `clean`. Questions never attempted (attempts == 0)
  get no schedule row.
- clean → repetitions+1, interval climbs `1, 3, 7, 16, 35` days (cap); partial → due today,
  repetitions kept; practice → due today, repetitions reset, +1 lapse (only if previously clean).
- The write happens once per finalized session, inside `finalize_lesson` **only when the finalize
  claim wins** (same race guard as XP).
- One review session speaks with ONE tutor voice, so the due set is one language:
  preferred = student's `primary_language`, else the language with the most due questions.
- Review set cap: `REVIEW_SET_LIMIT = 12`, longest-overdue first.

## Key flows
- Chapter recitation: home → `/recite/:chapterId` setup → Start practice → `POST /api/sessions` →
  WS `/ws/pipecat/sessions/{id}` drives questions; typed fallback and browser voice included;
  End → `/report/session/:id`; `finalize_lesson` closes, awards XP, writes review states.
- Review: home card (visible when `home.review.due_count > 0`) → `/recite/review` (reserved
  chapter id `review`) → `GET /api/review/due` for the count, `POST /api/review/sessions` to
  resume the open review session or snapshot a new set → the same tutor flow → report renders as
  the synthesized "Mixed review" card (`review_chapter_summary`). Ending a review re-runs the
  schedule write.
- Teacher: `teacher_can_read_session` bounds review sessions by enrollment (no chapter);
  `TeacherStudentDetail.review_due_count`; review sessions appear in teacher session lists as
  "Mixed review".

## API surface (spaced review)
- `GET /api/review/due` → `{due_count, language}` (language empty when nothing due).
- `POST /api/review/sessions` `{language?: str}` → `SessionCreated` (same contract as chapter
  sessions; `chapter.id == "review"`). 409 "Nothing is due for review yet." when empty.
- `GET /api/home` now carries `review: {due_count, language} | null`.

## Design rules that bite
- One amber primary action per view; the review card uses a quiet secondary button on purpose.
- Copy: plain Indian classroom English, no praise, no emoji, no aggregate percentage/rank/XP-new
  surfaces for children (D10/D18). Coverage counts and "points said exactly" are the allowed frames.
- States: loading/empty/error/disabled/focus/320px/reduced-motion are designed, not improvised.

## Tests & gates
- Backend: `cd api && python -m pytest` (996 passed at last run; review ladder + transport in
  `tests/test_review_state.py`).
- Frontend: `cd app && npm run typecheck && npm test` (vitest, 112 tests).
- Clarity ratchet: `python scripts/check_code_clarity.py` (must PASS).
- UI audit: `node .opencode/skills/interface-craft/scripts/audit-ui.mjs --all`.
- Keyless smoke: browser voice + typed answers; the public preview URL must serve both `/api` and
  `/ws` (Vite proxy; `allowedHosts` covers the emergent preview hosts).

## Environment notes (preview pod)
- The MySenpai stack is NOT supervisor-managed here; run manually:
  - API: `cd api && python -m uvicorn app.main:app --host 0.0.0.0 --port 8001`
    (`api/.env` carries the non-secret settings: dev + seeded SQLite, Sarvam TTS /
    Deepgram STT, Jev decisions; the seven secret keys live in Emergent's secrets
    store and are injected into the process env — they are never written to .env)
    - Keyless fallback: prepend `VOICE_PROVIDER=browser STT_PROVIDER=browser` to
      the launch command (explicit env vars beat .env); a forced provider without
      its key refuses to start, by design.
    - Prod Turso is deliberately NOT wired from the public preview (it must not
      write to prod data); `api/.env` documents the two lines that switch it on
      for a private run.
  - Web: `cd app && VITE_API_BASE="" VITE_PROXY_TARGET=http://127.0.0.1:8001 npx vite --port 3000 --host`
    (`VITE_API_BASE=""` is the deliberate same-origin build; it suppresses the "API address
    not configured" banner)
- The WS admission checks Origin — `ALLOWED_ORIGIN_REGEX` in `api/.env` covers the
  emergent preview hosts and ngrok; without it, sockets from the preview host are
  rejected and typed answers silently never grade.
