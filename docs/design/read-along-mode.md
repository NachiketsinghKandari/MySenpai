# Read-along mode — design

Status: design record, 13 Dec 2026. Not implemented. Product owner builds it; this is the seam map
and the rules that must not drift.

Today read-back exists only *after* a stall or a failed attempt. This adds the same mechanic
**before** an answer: for every question in a chapter or poem, the child can read the model answer
aloud with the text on screen, then answer from memory.

## 1. What already exists (reuse, do not rebuild)

| Piece | Where | What it gives us |
|---|---|---|
| Reveal + marks | `engine/reveal_playback.py:74` `begin_reveal` | plays the model answer, ships `marks` + `duration_ms` |
| Practice entry | `reveal_playback.py:233` `enter_practice` | picks `expected_answer`, enters read-back |
| Read-back phase | `reveal_playback.py:164` `_begin_readback_phase` | sets mode, target, echo expectation, cap |
| Settlement | `pedagogy/readback.py:28` `settle_readback` | practiced points, **never** mastery |
| Word clock | `app/src/lib/wordTiming.ts:71,104` | `resolveWordStarts`, `activeWordAt` |
| Alignment | `app/src/lib/readback.ts:81` | word LCS + `clean()` |
| Audio slices | `voice/speech_assets.py:214,233`; `voice/word_marks.py:61` | per-word byte ranges |
| Text helpers | `text_utils.normalize`, `content_words`, `same_word` | fillers, inflection, NFKC |

The model answer's audio is already compiled for the reveal at the same voice/pace cache key, so
read-along replays a **cache hit**. No new synthesis.

## 2. Trigger

A control on the question card — "Read with me" — sent as `{"type":"practice"}`, handled beside
`TutorReadbackFrame` (`session/control_frames.py:18`, `wire_serializer.py:89`).

Guards: session active, not `_assistant_speaking`, `pending_reveal() is None`, not already in
read-back. On start, clear `_echo_reference`, `_pending_stt`, `_last_interim`,
`_pending_speech_final`; cancel idle, nudge and pending timers. Same clears `_start_readback`
already performs (`tutor_processor.py:1632`).

Rejected: automatic read-along before every question. It adds latency and STT minutes to every
turn, and it destroys the independent-first-attempt signal mastery depends on.

## 3. Scoring

Two levels that must be documented as different:

- **Live underline (client, advisory):** existing LCS over `clean()` tokens, as the child speaks.
- **Pass (server, authoritative):** a new pure module `pedagogy/readalong.py`, using the server's
  own normalisation, not a second copy of `clean()`.

Rules:

1. **Fillers are not scored.** Drop them with `text_utils.content_words` (its `_FILLER` set covers
   `uh/um/hmm` and the Hindi/Marathi disfluencies). A child saying "um… it takes in… uh… carbon
   dioxide" must not lose coverage.
2. **Stutters collapse.** `the the`, `it it` → one token.
3. **Splits rejoin.** `photo synthesis` matches `photosynthesis` by joining adjacent heard tokens
   when they equal one target token.
4. **Inflection tolerated** via `text_utils.same_word` (`make`/`making`), the same helper
   `grading._lcs_length` already uses.
5. **Restarts need no special case** — the LCS skips the abandoned prefix.
6. **Word-level, not character-level.** Character LCS hides skipped words.
7. **Pass:** `coverage ≥ 0.80` of target content words **and** the first and last content word
   present (blocks reading only a long middle stretch).
8. **Attempts:** record all, score `max(coverage)`, cap rehearsal at 2. Attempts must **not** bump
   `progress.attempts` — that counter gates the coaching/advance policy.

Recorded per question, snake_case beside `chunk_states`:

```json
"readalong": {"attempts": 1, "best_coverage": 0.91, "last_coverage": 0.91,
              "wpm": 78, "missed": ["chlorophyll"], "passed": true, "duration_ms": 21400}
```

WPM is recorded, never used to gate.

**Mastery must not move.** `settle_readback` hard-codes `newly_landed=[]`, `complete=False`
(`readback.py:52`); `mark_practiced` never overwrites `correct`. The rehearsal path must **not**
call `_close_and_advance` — it marks practiced, saves `readalong`, re-asks with
`speak_question_prompt`, and re-arms idle. A later independent answer can still earn the point,
because `assess_chunks` upgrades `practiced` → `correct` on exact evidence.

## 4. Poems

Poems arrive only through uploads (`Chapter.content_kind='poem'`, `material_pipeline.recitation_units`
→ `Stanza N`). The same token LCS works, with two additions:

- **Per-stanza floor.** Every stanza ≥ 0.60 coverage *and* overall ≥ 0.80, so a child cannot read
  stanza 4 and skip the rest.
- **Line layout.** Split display on `\n`; feed a flat token list to the aligner. Refrains said once
  stay a miss — correct.

Rhythm is recorded (WPM), never graded.

## 5. Audio

- **Model line:** reuse the reveal clip. For line-by-line playback, slice the answer clip at line
  boundaries using token marks — no new synthesis.
- **Highlight as the child reads:** needs *child* timings, which the live path discards today
  (only transcript text is forwarded). Deepgram already returns `{word,start,end}`; surface them on
  `readback.result`, map to target tokens with the same LCS. When absent (browser STT), fall back to
  pacing per chunk.
- **Tap a word:** `/api/voice/word` exists but indexes the *prompt*. Add a `target=answer` mode so a
  tapped word slices the model answer.

## 6. Risks

| Risk | Handling |
|---|---|
| Echo of the tutor's own tail after playback | `_readback_grace_until = playback_end + echo_guard_ms`, plus a spoken count-in |
| 20 s cap too short for a poem | Scale: `max(20, content_words/2 + 10)`, still re-armed on activity |
| Cost of listening longer | STT minutes only; skip the semantic LLM entirely on a literal read |
| `RecitePage.tsx` frozen at 2346 lines | `ReadAlong.tsx` + `useReadAlong.ts`; the page gains a mount and one send |
| Green underline vs recorded miss | Document underline as advisory; the server score is authoritative |
| Design drift into a karaoke reader | Every element must serve the teacher's report line, not the child's animation |

## 7. Build order

1. `pedagogy/readalong.py` scorer + tests (pure, no DB/engine imports).
2. `QuestionProgress.readalong` column, migration, read model.
3. `{"type":"practice"}` frame → handler → `enter_practice`, intent flag, buffer clears.
4. Split settle: rehearse records and re-asks; settle keeps today's close.
5. Client transport + minimal page mount.
6. `ReadAlong.tsx`: question, model answer by line/stanza, playback, live underline, tap-a-word,
   retry, pass state. Copy in en/hi/hinglish/mr, Marigold & Ink tokens.
7. Answer-word slice endpoint; forward child word timings. Optional: "read with me" voice intent.

## 8. What we may claim

Safe: "every question can be rehearsed read-along first — the same cached audio, the same voice,
the child reads it, then answers with the book shut."

Not yet true until step 7: "we highlight each word *as your child says it*." Today the underline is
transcript-paced, not time-aligned. Until word timings are forwarded, say "we track every word they
read", not "in real time, word by word."

## 9. Cost

Read-along adds **listening seconds only** — the model audio is a cache hit and the read is graded
by alignment, not by the LLM. On the seed chapter (147 words of answer across 7 questions) that is
~1 minute of extra STT; on a normal chapter (60-word answers) ~4 minutes. See
`docs/design/research/voice-cost-model.md` for the vendor-priced table and the on-device case where
this cost goes to zero.
