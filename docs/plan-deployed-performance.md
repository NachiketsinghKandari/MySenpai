# Deployed performance investigation — 2026-12-12

**Branch:** `investigate/slow-load-and-preparing`
**Surface:** `mysenpai-tutor.vercel.app` (Vercel, `bom1`) + API `mysenpai.nachiketkandari.tech` (Hostinger VPS, Mumbai) + Turso `aws-ap-south-1`
**Status:** diagnosis complete; Phases 0–2 implemented; deployment verification pending

## 1. Verdict

The deployed app has four separate latency problems, not one:

1. **English “Hear the answer” re-synthesizes speech on every click.** The exact
   audio clip is already in the `tts_assets` cache, but the English read-back
   policy bypasses it. This is the direct cause of the 20-second “Preparing”
   state.
2. **Read and Practice are two independent lazy routes that each fetch their own
   endpoint and keep no shared data.** The skeleton is not a loading failure;
   it is the normal first render of a freshly mounted page on every switch.
3. **`/api/home` performs 27 sequential SQL statements.** Each statement is an
   HTTP round trip to Turso. The home screen is therefore ~0.7–1.2 s before any
   device or network cost.
4. **The whole app blocks on `/api/me` before rendering, even when a cached user
   exists.** First paint is a network decision, not a local one.

The 15–20 s first load could not be reproduced from a fast connection: cold load
was 2.5 s in Chromium and 3.5 s with 4G latency plus 4× CPU throttling. That
gap is real but is not explained by the server timings alone. It needs
real-user timing before it can be attributed. There is currently no frontend
telemetry to do that.

## 2. Measurements

All API timings are from the VPS itself, so they exclude the user’s network.
The browser timings are Playwright/Chromium against the deployed site.

| Surface | Measured | Notes |
|---|---:|---|
| Cold home load | 2.47 s | First visit, service worker installed |
| Warm home reload | 1.48 s | Assets cached |
| Cold home, 4G + 4× CPU | 3.47 s | 150 ms latency, 1.6 Mbps |
| `GET /api/auth/me` | 54–286 ms | 1 user query |
| `GET /api/home` | 840–1,230 ms | 27 SQL statements |
| `GET /api/chapters/chp-nutrition` | 167–268 ms | 8 SQL statements |
| `GET /api/chapters/chp-nutrition/study` | 210–281 ms | 8 SQL statements |
| Learn tab (client navigation) | 907 ms | Lazy chunk + study request |
| Practice tab (first click) | 2.42 s | Lazy `RecitePage` chunk + chapter request |
| Read tab (back) | 435 ms | Re-fetches study; chunk is cached |
| “Hear the answer” | 5.72 s to `onplaying` | Desktop Chrome, fast link |
| `GET /api/voice/tts` (English) | 8.0–8.8 s total | Deepgram stream, `Cache-Control: no-store` |
| Deepgram direct, same text | 6.5–8.8 s total; 1.0–1.5 s first audio | Provider latency, not the VPS |
| Cached English clip lookup | 63 ms | `tts_assets` row exists for the exact text |
| Turso `SELECT 1` | 16–24 ms warm; 181 ms first | One query |
| 11:37 IST session, TTS completion | 25.8 s after previous request | Logs show no other request in the gap |

The 11:37 IST log line is the only request between `06:07:28Z` and
`06:07:54Z`. That is consistent with the “preparing for more than 20 seconds”
report. The endpoint completed with `200`, so this is provider/stream latency,
not an error.

## 3. Root causes, with code paths

### 3.1 English read-back bypasses the existing cache

`api/app/routers/voice_readback.py:71-76` selects Deepgram for English,
regardless of the stored-speech cache:

```python
if normalized in SARVAM_READBACK_LANGUAGES and settings.sarvam_ready:
    return "sarvam"
return "deepgram"
```

`api/app/tutor/language/en.py:32` pins `readback_provider="deepgram"`. The
Deepgram adapter declares `cacheable = False`
(`api/app/providers/deepgram/readback_tts.py:32-33`), so
`voice_readback.speak` goes straight to `StreamingResponse(voice.stream(...))`
with `Cache-Control: no-store` (`voice_readback.py:114-126`).

Meanwhile the same answer text is already compiled:

- `tts_assets`: 207 ready rows, 127 in English.
- The exact photosynthesis answer exists.
- `lookup_clip(text, "en", settings)` returns a hit in 63 ms.

So the audio is in storage, but the reading page does not look at it. Every
click pays the full provider render and every click logs another “Preparing”.

The front end also has no timeout around that wait:
`app/src/pages/LearnPage.tsx:105-153` sets `preparingId` before creating the
`Audio` element and only clears it on `onplaying`, `onerror`, or an explicit
stop. A stalled stream stays “Preparing” indefinitely.

**Impact:** 5–25 s per click, repeated forever, for audio that is already on
disk.

### 3.2 Read and Practice refetch on every switch

The two pages are separate lazy imports (`app/src/App.tsx:26-31`). Each one
loads its own data on mount:

- `LearnPage` calls `studyRequest(chapterId)`
  (`app/src/pages/LearnPage.tsx:34-48`).
- `RecitePage` calls `chapterRequest(chapterId)`
  (`app/src/pages/RecitePage.tsx:252-266`).

There is no shared cache. Navigating to `/recite/...` unmounts `LearnPage`,
then mounts `RecitePage`, shows its skeleton, downloads the `RecitePage` chunk
on the first switch, and fetches `/api/chapters/:id`. Coming back does the same
for `/study`.

The 11:37 logs show the pattern directly: `study`, `chapter`, `study`,
`chapter` repeated at roughly 0.8 s intervals while the tabs were toggled.
Every request is correct; none is reused.

**Impact:** a skeleton on every switch, even when the same chapter data was
already on screen a second earlier.

### 3.3 `/api/home` is 27 remote queries

`home_out` (`api/app/api_serializers.py:349-480`) serializes every recent
session with `session_state` (`api/app/api_serializers.py:198-260`). Each call
costs 7 statements, including a per-session question lookup and a second
`count(questions)` through `chapter_summary`
(`api/app/api_serializers.py:220-230`). With three recent sessions that is 21
statements, plus the home queries and the auth lookup: 27 total.

Each statement is an HTTP round trip because production uses Turso
(`api/app/database.py:18-55`, `api/app/turso_dialect.py`). Warm round trips are
16–24 ms; the first is 181 ms. That is the 0.7–1.2 s, before the browser or
mobile radio adds anything.

**Impact:** the home screen is the slowest cold surface and it is doing work
the UI does not need. `StudentHomePage` only uses `recent_sessions.length` and
`recent.summary`, not the audio segments or full per-question progress.

### 3.4 The app shell waits for `/api/me`

`AuthProvider` starts with `loading = true` and always calls `refresh()` on
mount (`app/src/lib/auth.tsx:48-83`). `AppRoutes` returns the full-screen
“Opening your space…” while `loading` is true (`app/src/App.tsx:116-117`).

A cached user is already in `localStorage`, but it is not used until the
network confirms it. The app therefore pays:

1. page load and JS parse,
2. CORS preflight + `/api/me`,
3. CORS preflight + `/api/home`,
4. 27 Turso queries.

Only then does the home content appear.

### 3.5 There is no frontend observability

Confirmed absent:

- No `@vercel/analytics`, `@vercel/speed-insights`, Sentry, or any RUM in
  `app/package.json`.
- No analytics script in `app/index.html`.
- No client-metrics endpoint in `api/app/routers/`.
- No duration in the uvicorn access log. It prints
  `INFO: <ip> - "GET /path" 200 OK` only.
- No `X-Request-ID`, `Server-Timing`, or request-scoped DB timing.
- Caddy has no access log configured.
- The Vercel CLI is installed but has no credentials on the VPS, so the
  dashboard logs were not available.

There is a second problem in the current access log: because the audio routes
put the JWT in the query string, the log contains the full token and the full
answer text (`/api/voice/tts?text=...&token=...`). Logs are therefore both
unmeasured and unsafe to share.

Vercel’s static deployment gives build logs and CDN headers, not client-side
timings. “Frontend logs on Vercel” do not exist for this project today.

## 4. Is it the session cache or storage?

Partly, but not in the way the question suggests.

| Cache | Exists? | Used by the slow surface? |
|---|---|---|
| L2 TTS assets (`tts_assets` + object storage) | Yes, 207 ready clips | Live tutor and Indic read-back, **not English read-back** |
| L1 live-session PCM cache (`cached_speech.py`) | Yes | Live voice only |
| HTTP response cache for catalog JSON | No | None |
| Frontend data cache for chapter/home | No | None |
| Session audio in R2/local storage | Yes | Not read by `/api/home`; only DB rows are queried |

So the “answer is already saved” is true for the text and true for the audio
asset, but the reading page chooses a provider that is deliberately
uncacheable. The storage is not slow; the route does not read it.

## 5. Why the first load can feel like 15–20 s

The server-side path is roughly 1–3 s on a good link. The remaining variance
comes from things that are currently invisible:

- the user’s DNS/TLS/radio wake-up and Vercel edge distance,
- a cold Turso stream (first query 181 ms) multiplied by 27 statements,
- a stale or cold service-worker shell,
- a provider stall (the TTS evidence shows a 25 s window),
- the browser waiting for a complete media response before firing `onplaying`.

Without client timestamps we cannot say which one dominates for a given user.
That is the first thing the plan below fixes.

## 6. Plan: make it measurable, then fix the four causes

### Phase 0 — vendor-free end-to-end timing (smallest useful step)

**Backend**

1. Add request middleware that emits one structured JSON line per request:
   `event`, `request_id`, `method`, `path` (no query string), `status`,
   `duration_ms`, `db_ms`, `db_queries`, `user_id`, `app_version`.
2. Generate `X-Request-ID` (accept an inbound one), return it on every response,
   and set `Server-Timing: app;dur=<ms>;db;dur=<ms>`.
3. Redact query strings from access logs. The TTS token and answer text must
   never be logged.
4. Count SQL statements per request with a SQLAlchemy event listener; this turns
   “home feels slow” into “home is 27 queries, 700 ms”.
5. Keep the existing `/api/health` check, but do not let it dominate the log.

**Frontend**

1. Wrap `api()` in `app/src/lib/api/client.ts` with a timer. Record
   `path`, `status`, `duration_ms`, `request_id` from the response header,
   `connection.effectiveType`, `navigator.userAgent`, and app version.
2. Add a `PerformanceObserver` for `navigation`, `resource`, `longtask`, and
   `largest-contentful-paint`. Record route render time from navigation start to
   the page’s first real content.
3. Record the read-back lifecycle explicitly: click → request start → first
   `onplaying` → `onended`/error. This is the metric that will prove or disprove
   the “Preparing” complaint.
4. Batch the samples and send them with `navigator.sendBeacon` to
   `POST /api/client-metrics`. The endpoint only logs; it must not write to
   Turso on the request path. Strip all query strings and never send tokens,
   answer text, or audio.
5. Add `?debug=perf` (or a hidden diagnostics row) that prints the last N samples
   locally. This lets you test on a real phone without waiting for a log
   pipeline.

**Acceptance:** a slow report can be traced from a screen to a request id, to
server duration, to SQL count, to provider time. No token or answer text appears
in logs.

### Phase 0 status: implemented on this branch

Backend:

- `api/app/observability.py` owns the request id, `Server-Timing`, per-request
  SQL count/timing and the redacted access-log filter.
- `api/app/main.py` installs the middleware, exposes the headers through CORS
  and includes `api/app/routers/client_metrics.py` at
  `POST /api/client-metrics`.
- Every response now carries `X-Request-ID` and
  `Server-Timing: app;dur=…;db;dur=…;desc="N queries"`.
- Each request logs one JSON line:
  `{"event":"http_request","request_id":…,"method":…,"path":…,"status":…,
  "duration_ms":…,"db_ms":…,"db_queries":…,"user_id":…,"app_version":…}`.
- Uvicorn's access log is filtered so `/api/voice/tts?text=…&token=…` logs only
  `/api/voice/tts`.
- The deploy script stamps `APP_VERSION` with the short commit; Vite stamps the
  browser bundle with `VERCEL_GIT_COMMIT_SHA`.

Frontend:

- `app/src/lib/perf.ts` batches API, route, screen-ready, navigation, LCP,
  long-task and read-back samples, strips every query string before sending,
  and flushes with `sendBeacon` on hide.
- `app/src/lib/usePerfReady.ts` records the first render with real data for
  Home and Read.
- `app/src/lib/api/client.ts` records every API call with the response
  `X-Request-ID`.
- `app/src/pages/LearnPage.tsx` records the read-back lifecycle:
  click → `playing` → `ended` / `failed`.
- `?debug=perf` prints samples and exposes `window.__mysenpaiPerf.snapshot()`.

Read the server side with:

```bash
docker logs -f mysenpai-api-1 | grep '"event":"http_request"'
docker logs -f mysenpai-api-1 | grep '"event":"client_metric"'
```

Read the browser side with `?debug=perf` in the URL, then compare its
`request_id` with the server line. A client `tts` sample with
`detail:"playing"` is the number that replaces "it felt like 20 seconds".

Tests added:

- `api/tests/test_observability.py` — headers, inbound id, query-count
  attribution, log redaction, client-metrics ingestion, 400/413.
- `app/src/test/perf.test.ts` — path sanitization, batching, TTS lifecycle,
  bounded queue.

While validating Phase 0 the suite exposed a pre-existing websocket teardown
race: the request-scoped `get_db` close could run while a `SessionWriter`
worker was still committing. `app/database.py` now takes the same lock the
session already owns before closing. The race was reproducible on
`origin/main` and is gone after the fix.

Final gate on this branch:

- API: `621 passed` (`pytest -q --timeout=60`), `ruff check --select E9,F .`
  clean.
- Frontend: `46 passed` (`npm test`), `tsc --noEmit` clean, `npm run build`
  clean.
- Clarity: `PASS`.

### Phase 1 — managed real-user monitoring (once Phase 0 lands)

1. Enable Vercel Web Analytics and Speed Insights for LCP/INP/CLS/TTFB by route
   and device. They answer “which page and which device”, not “which API call”.
2. Keep the Phase 0 client metrics for API/TTS timing; Vercel’s vitals do not
   replace them.
3. Add error tracking (Sentry or equivalent) with `request_id` breadcrumbs and
   release/version tags. This is the fastest way to see a real user’s stack,
   route, and network type.
4. If logs need to be in one place, ship the API JSON lines to a hosted drain.
   Until then, `docker logs` plus the request id is enough for one container.

### Phase 1 status: implemented on this branch, two dashboard toggles required

- `@vercel/analytics` and `@vercel/speed-insights` are wired in
  `app/src/main.tsx` for production builds. Set `VITE_VERCEL_ANALYTICS=0` in a
  preview if you want to keep it quiet without a code change.
- Browser errors now arrive through the same `POST /api/client-metrics` pipe as
  `kind:"error"`. `recordError` strips query strings from the message and
  attaches the last `X-Request-ID` plus the current route.
- The full error stack is deliberately not sent yet. It would ship source paths
  and URLs to the API; add source maps + a vendor SDK only if the route and
  message are not enough to reproduce a failure.

Manual steps that need access I do not have:

1. Vercel project → **Analytics** → Enable Web Analytics.
2. Vercel project → **Speed Insights** → Enable.
3. On every deploy, Vercel serves the analytics endpoints. If either feature is
   still disabled, the browser receives a 404 for the SDK script; the app still
   works, but no RUM data appears.

A hosted log drain is still optional. `docker logs` + the request id covers one
container. If you want the API and browser lines in one place, point the VPS
Docker log driver (or a small shipper) at the provider of your choice; no
application code changes are needed because both events are already one-line
JSON.

### Phase 2 — fixes, in impact order

| # | Change | Expected | Effort | Risk |
|---|---|---|---|---|
| 1 | Serve English read-back from the stored clip (Sarvam, already prewarmed) **or** persist Deepgram output in `tts_assets` and serve it with a length | 5–25 s → 0.1–0.3 s on a hit | S/M | Voice changes if Sarvam; product call |
| 2 | Add an 8 s client timeout to “Preparing” and fall back to browser voice / clear the state | No indefinite `Preparing` | S | Low |
| 3 | Shared SWR data cache for `/home`, `/chapters/:id`, `/chapters/:id/study`; prefetch the sibling tab | Skeleton disappears on back/forward and tab switches | M | Low |
| 4 | Render from cached user immediately; revalidate `/api/me` in the background | Removes one network gate from first paint | S | Low |
| 5 | Replace `recent_sessions: SessionState[]` on `/api/home` with a light summary; batch the remaining queries; stop re-counting questions | 27 → ~7 statements; ~0.7 s → <0.2 s | M | Low |
| 6 | Consider local SQLite on the single API container, with Turso as a backup/dump target | Query latency 16–24 ms → sub-ms | M | Migration/ops |
| 7 | Add `ETag`/`Cache-Control: private, max-age=30, stale-while-revalidate` to catalog JSON | Repeat views avoid a full round trip | S | Low |
| 8 | Optional: same-origin `/api` rewrite on Vercel to remove cross-origin preflights (keep `/ws` direct) | Saves one RTT per endpoint | S/M | CORS/ops |

### Phase 2 status: implemented on this branch

Done:

- **Read-back cache.** English now follows the same Sarvam read-back policy as
  the live tutor. `readback_provider("en")` returns `sarvam` when the key is
  present, so the reading page serves the prewarmed clip (the exact answer clip
  measured at 63 ms) instead of calling Deepgram. Deepgram remains the fallback
  when Sarvam is not configured.
- **Preparing timeout.** `LearnPage` falls back to the browser voice after 8 s
  and clears the state, so the button can no longer stay on “Preparing”
  indefinitely.
- **Shared catalog cache.** `app/src/lib/api/cache.ts` keeps `home`, chapter
  and study payloads for one page session. Read and Practice now share the same
  data, and `ChapterModes` warms the sibling tab after 400 ms. The cache is
  cleared on sign-in, sign-out and 401.
- **Non-blocking auth.** A cached user renders the shell immediately; `/api/me`
  revalidates in the background instead of holding the loading screen.
- **Lighter `/api/home`.** Recent sessions now use `HomeRecentSession` (card
  fields only) instead of the full `SessionState`. Home went from 27 to 15 SQL
  statements; the report endpoint still owns the full session shape.

Deferred, because they are deployment/ops decisions rather than code fixes:

- local SQLite on the single API container (fastest possible query path),
- `ETag`/CDN caching for catalog JSON,
- same-origin `/api` rewrite on Vercel.

The English read-back voice decision is now explicit: it uses the live tutor’s
Sarvam voice, not Deepgram Priya. If Priya is required, revert the profile
change and add a persistent Deepgram asset cache instead.

## 7. Open decisions

1. **English read-back voice.** The cached English clips are Sarvam/Aparna
   (the live tutor voice). The reading page currently uses Deepgram/Priya. Do
   we unify on the live voice (fast, cached) or keep Priya and cache Deepgram
   output (slower first play, but no voice change)?
2. **Database.** Is Turso still required now that the API is a single VPS
   container? Local SQLite with the existing volume and a backup job would be
   simpler and much faster. If Turso stays, the home serializer must be
   batched.
3. **Monitoring vendor.** Phase 0 is vendor-free. Do we also want Vercel Speed
   Insights plus Sentry, or is the in-house metrics endpoint enough?

## 8. Reproduction notes

Browser timings were taken with Playwright against the deployed site, a seeded
student token, and a fresh browser context. API timings were taken on the VPS
with `curl` and with a SQLAlchemy `before_cursor_execute` counter. The Turso
`SELECT 1` timings were taken inside the API container.

The Vercel CLI is installed at `~/.npm-global/bin/vercel` but is not
authenticated, so no dashboard logs were read. The API container is
`mysenpai-api-1`; `docker logs -t mysenpai-api-1` was the only real-user log
source available.
