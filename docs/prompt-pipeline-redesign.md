# Prompt Pipeline Redesign — per-language prompts, post-upload processing, edit-by-instruction

Status: research synthesis (2026-12-12), no code changed by this doc.
Inputs: prompt-inventory exploration, post-upload/edit exploration, desync catalog,
plus the earlier content-pipeline planner (Phases 0–3). Phase 0/1 of that planner
are already landed (`661b234`): `.env.example` corrections, mr terminals + glue,
LearnPage hinglish, browser-rate rule, `required_words` schema carriage,
unsupported-comparison fallback, fused-form bag exclusion, `cue`/`needs_question`/
`greet` deletion. Everything below is the remaining work.

## 0. TL;DR decisions this doc asks the user to ratify

1. **Prompts: hybrid, append-only.** One English core prompt per LLM task
   (schema, JSON keys, verbatim rules single-sourced); per-language *fragments*
   (1–3 sentences: script expectation, hi-vs-mr cues, `say`-script rule) live on
   `LanguageProfile` beside `COPY`; per-subject *style overlays* keyed by
   `Subject.code` attach only to extraction and trap/variant generation.
   Fully translated native prompts (16 strings) rejected: drift + weakest-model
   instruction-following in exactly mr/hinglish, and JSON keys stay English anyway.
2. **Single-funnel content writes.** Every mutation (seed sync, upload import,
   teacher PUT/PATCH, backfill, edit-by-instruction apply) goes through one
   function that takes the complete intended content and atomically recomputes
   the derived set (chunks, bag, traps/variants clearing, progress remap).
   Today there are four writers each writing a different subset — that is the
   desync root cause.
3. **Teachers cannot speak edits today** (verified: no mic/dictation/rewrite
   surface in teacher UI or API). Edit-by-instruction is new: LLM proposes
   *text only* → deterministic funnel re-derives grader fields → diff preview →
   teacher applies. Dictation reuses the existing browser recognizer into the
   same textarea; dictated text is never auto-applied.
4. **Enrichment at import, failure-isolated, post-commit.** One LLM call per
   question proposes traps / prompt variants / accepts augmentation / implied_by;
   deterministic validators admit or reject each item independently. Failures
   leave the baseline question fully usable. Cost ≈ ₹0.05/question at ledger rate
   (51 questions ≈ ₹2.55; max-size import 100q ≈ ₹5.00).
5. **Sequence:** deterministic funnel fixes first (no LLM), then edit-by-instruction
   (text), then enrichment (accepts + variants), then traps/implied_by behind
   per-language live eval fixtures.

## 1. Current state (verified)

### 1.1 Exactly four LLM prompt sites, one transport

All LLM traffic goes through `chat_json`/`vision_text`
(`api/app/platform/llm_client.py:146-224`), single model
(`settings.llm_model`, reasoning effort `none`), no retries, `{"…": …}` JSON
extraction tolerant of fences/prose. No prompt snapshot tests exist.

| Site | Prompt | Language handling today |
|---|---|---|
| Extraction | `EXTRACT_SYSTEM` (`content/ingestion.py:75-127`) | English instructions; copy rules script-aware (matras/nukta, never translate); chapter language **never passed in** (detected only at import) |
| Vision transcription | `VISION_SYSTEM` (`ingestion.py:129-143`) | English; verbatim rules; no language hint possible pre-transcription |
| Semantic coverage grader | `coverage._SYSTEM` (`tutor/pedagogy/coverage.py:27-39`) | **Dead in production** (no caller); names languages + "match meaning, not script"; example English-only |
| Comparison coach | `comparison._SYSTEM` (`tutor/pedagogy/comparison.py:26-35`) | Live on pause path for comparison questions; user block carries raw language code; `say` must be child's language; 0.9s cap, failure = silence |

Everything else that sounds like prompting is non-LLM: Deepgram keyterms
(en/hinglish only), word alignment, readback settlement, live Pipecat pipeline
(no LLM service in the loop; grading/coaching/slot are deterministic).

Key structural facts:

- JSON keys are English at every site; parsers hard-require them. Any native
  prompt design must keep keys English.
- Deterministic post-parse gates (verbatim support `_normalize_source`,
  `_answer_supported`, comparison support, bag sanitization) — not prompt
  wording — are what bound LLM error today. The redesign must preserve gates
  as the authority; prompts only *propose*.
- Coverage/comparison user blocks read canonical `question.prompt`, not
  `prompt_text(question, language)` — masked today because seed hi/mr canonical
  prompt *is* the chapter-language text.
- Subject never reaches any prompt: extract endpoint takes no subject
  (frontend already holds `subjectId` before extract), subject enters only at
  import, after the LLM ran.

### 1.2 Who writes question content today (the desync root)

Four independent writers, each writing a different field subset:

| Writer | Writes | Never writes |
|---|---|---|
| Seed `_apply_question_fields` (`seed.py:606-622`) | everything authored (variants, rich chunks, traps, follow_up), bag derived | — |
| Upload import via `question_rows` (`ingestion.py:884-914`) | prompt, answer, chunks from key_points (`accepts=[point]`, `cue=""` deleted in Phase 1), required_words (now carried) | traps (`[]`), follow_up, prompt variants, implied_by, accepts beyond point text |
| Teacher question PUT (`teacher.py:543-555`) | kind, prompt, answer, **rebuilt chunks**, key_points, required_words | traps/follow_up/variants (kept **stale** against new text); destroys authored accepts/spoken/implied_by even for typo fixes |
| Teacher chapter PATCH (`teacher.py:463-489`) | title/summary/language column only | canonical prompt re-canonicalization, subject, any content |

Plus `backfill_required_words.py` (fills NULL bags only, never refreshes).

Runtime fallback masks parts of this: missing prompt variant → canonical
`prompt` (`language/profile.py:48-53`); missing bag → runtime derivation
(`slot_correction.required_words_for`). Traps, accepts-augmentation,
implied_by, follow_up have **no** runtime fallback.

### 1.3 Teacher flows today

Upload (`UploadPage.tsx`): photos/text → `POST /api/materials/extract`
(vision transcribe → per-12k-chunk extraction, verbatim-validated) → review
screen (edit question/answer/key_points/comparison, remove items) →
`POST /api/materials/import` (chapter language = `detect_language` script
heuristic; subject client-chosen, unchecked) → rows via `question_rows`,
`origin="upload"`.

Chapter edit (`TeacherChapterPage.tsx`): drafts `{prompt, answer, keyPoints,
comparison}` → PATCH chapter if title/language changed → one PUT per dirty
question → refetch. **No mic, dictation, chat, rewrite, or LLM-edit surface
exists anywhere in teacher UI/API** (verified by grep; teacher router has 9
routes, none LLM). Browser recognizer exists student-side only
(`lib/speech.ts:141`); no one-shot transcribe endpoint.

Later jobs: TTS prewarm is a daily CLI (not triggered by import/edit); word-marks
backfill is manual CLI. No background-worker infrastructure exists.

## 2. Target design

### 2.1 Prompt parameterization (hybrid, append-only)

- **Fragments on the profile.** Extend `LanguageProfile` with `llm_label`
  (e.g. hi: `"Hindi (हिन्दी, Devanagari script)"`; hinglish:
  `"Hinglish (Roman script, Hindi-English mix — keep Roman script)"` — the
  Roman clause is load-bearing) and `prompt_fragments: dict[task, str]`
  (`extract`/`vision`/`coverage`/`comparison`), defined beside `COPY` in each
  `tutor/language/*.py`. English fragments may be empty; unknown language →
  English profile (existing fallback).
- **Composition stays in owning modules**: `extract_system_for(language,
  subject_code)` in `ingestion.py` returns core + fragment + overlay, keeping
  exported names. No new prompt registry — the language registry is one.
- **Subject overlays** in new `api/app/content/subject_prompts.py`, keyed by
  `Subject.code` (never generated id), miss → `""`. Appended only to extraction
  and trap/variant generation, framed "style only; verbatim rules above win".
  Highest-value use: trap taxonomy (science process confusions vs literature
  motive confusions) and key_points style (the one extraction field the parser
  does not verbatim-check).
- **Plumbing**: `extract_questions(text, *, language=None, subject_code=None)`;
  extract endpoint accepts optional `subject_id` (frontend already holds it);
  language resolution order: explicit upload language > language-subject hint
  (`Subject.is_language`) > `detect_language(full_text)` computed **before**
  chunking. Coverage/comparison: use `profile.llm_label` + `prompt_text()`
  instead of canonical prompt (closes a real gap). Comparison fragment ≤1
  sentence (0.9s cap).
- **Kill-switch**: `llm_prompt_fragments_enabled` in settings; off = today's
  exact strings byte-for-byte.
- **Rejected**: fully translated native prompts (16 strings, drift, weakest
  enforcement where it matters most, Hinglish transliteration hazard). Revisit
  only if live evals (§5 F1–F7) show English-core failures fragments can't fix.
  Per-language *model* routing is a separate lever if mr evals fail.

### 2.2 Single-funnel content writes

One function takes the complete intended content state and atomically
recomputes the derived set in the same transaction:

1. `prompt` mirrors the `chapter.language` variant when present; variants set
   from input or **nulled** — never carried stale across a canonical edit.
2. `recall_chunks` rebuilt with **preservation merge**: match old chunks by
   normalized label/spoken (comparisons by `(side, pair, label)`), union old
   accepts + new canonical forms (capped, deduped), preserve
   spoken/implied_by/group/side/pair when targets survive; new points via
   `chunk_for`. Chunk **labels are identity** (progress JSON is label-keyed) —
   never rename a label for an unchanged point.
3. `key_points` = chunk points in order (ends the seed duality where authored
   key_points ≠ labels); one cap rule.
4. `kind` derived solely from comparison presence; `group/side/pair` iff compare.
5. `required_words` = `merge_required_words(answer, key_points, extras,
   answer_language)`, one cap everywhere; `None` iff compare.
6. `traps`/`follow_up`: supplied explicitly, or **cleared** when prompt/answer
   changes (never silently stale). Trap validation: correction anchored to
   verified answer phrases; wrong_claim must **fail** verbatim support (a
   verbatim-supported "wrong claim" is a true statement — drop it).
7. **Progress reconciliation in the same transaction**: remap
   landed/missing/chunk_states/correction_tries through the preservation label
   map; prune orphan keys incl. `__trap__:` keys. (Without this, any rebuild
   orphans in-flight credit and corrupts reports/XP.)
8. Chapter-language PATCH gate: re-canonicalize prompts; script/content-language
   check against target (hi↔mr same-script handled explicitly); refuse or flag
   when target-language content is absent instead of silently crossing.
9. Enqueue/flag prewarm for the chapter (text-addressed cache makes stale clips
   orphan-not-wrong; nothing re-enqueues today).

Invariants to assert in funnel tests (from desync catalog):
I1 `prompt == prompt_<chapter.language>` when variant exists; missing variant
explicit, never stale. I2 Canonical-prompt write invalidates variants
atomically. I3 answer/chunk spoken+accepts/trap correction/follow_up share
answer language == chapter language (script-checked; hinglish-roman explicit).
I4 Labels unique/non-empty; key_points count == chunks (recall). I5
`implied_by ⊆ labels`; group/side/pair ⇔ compare. I6 Trap consistent with
current answer or dropped. I7 `required_words` == funnel derivation for current
answer/language; `None` ⇔ compare. I8 Progress keys ⊆ current labels after any
mutation. I9 `is_language` subject ⇒ subject code maps to chapter.language.
I10 Seed sync uses same funnel; version bump is the only seed-write trigger.
I11 Session language == chapter language (already true).

### 2.3 Enrichment pass (post-upload, failure-isolated)

Insertion point: **at import, post-commit**, per-question second transaction;
failure leaves baseline usable (`traps=[]` etc.). One LLM call per question
(failure isolation > batching savings); inputs `{prompt, expected_answer,
key_points, kind, comparison?, chapter_language, chunk_labels}`; may propose
**additive derived fields only** — never prompt/answer/key_points.

| Proposes | Deterministic validation |
|---|---|
| traps (≤2): wrong_claim / accepts / correction | wrong_claim **not** verbatim-supported by answer; correction contains ≥1 key-point phrase verbatim in answer (anchored); accepts ≤4 short; correction script matches chapter language (hinglish ⇒ roman) |
| prompt variants (only ≠ chapter language) | verbatim-exempt; numbers/proper nouns/entities preserved (containment vs prompt∪variant); ≤500 chars |
| accepts augmentation per chunk (romanizations hi/mr, synonyms/abbrev en) | keyed by exact label; dedup vs label/spoken/existing; cap ≈6; reject if canonical-match collides with another chunk; must share ≥1 content token or known synonym/abbrev relation (morphology already in `same_word` — don't buy inflections) |
| implied_by links | targets ⊆ labels, acyclic, ≤3, ≠ self |
| follow_up | **do not generate** — no live consumer (summary/report only) until designed |

Cost: ₹0.05/question ledger rate; 51 backlog ≈ ₹2.55; 100q import ≈ ₹5.00.
Bound with explicit timeout + `Semaphore(3)` parallelism (existing pattern).
Extraction-side is preferred for traps/variants in the earlier planner
(zero extra calls, rides extraction) vs import-time enrichment call here
(failure isolation, teacher-reviewed baseline first). **Open decision for
implementation**: generation-site choice (extraction-rides-along vs import
enrichment call) — either way the same validators apply. Backlog: CLI
enrich-backfill mirroring `backfill_required_words.py`/`prewarm_audio.py`.

### 2.4 Edit-by-instruction (teacher)

Per-question panel in existing chapter-edit mode:

1. Teacher types instruction, or dictates via browser recognizer
   (`createRecognizer(locale)`, en-IN/hi-IN/mr-IN) into the **same editable
   textarea** — dictated text never auto-applies; unsupported browser → typing.
2. `POST .../questions/{qid}/edit-by-instruction {instruction}` → **proposal
   only, no DB write**: `{prompt?, answer?, key_points?, comparison?}`
   (exactly `TeacherQuestionUpdate` shape). LLM system prompt forbids grader fields.
3. Server derives would-be row through the funnel (§2.2): `question_rows` →
   preservation merge → clearing rules → segment verbatim check (each proposed
   answer sentence must be supported by the *current* answer; new content
   fails closed into explicit **teacher-approved override** with warning chip
   + `answer_override` flag — mirrors today's silent trust of typed answers,
   but visible/auditable).
4. Diff preview (existing review-compare idiom) → apply via extended PUT path
   or discard. Audit row per apply: `question_edits{question_id, teacher_id,
   instruction, input_kind text|dictated, override, before JSON, after JSON}`.
   Owner-gated via `_editable_chapter` for propose and apply.

Grader fields are never LLM-authored: chunks/bag re-derived deterministically;
traps/variants/implied_by only kept/cleared/regenerated server-side.

### 2.5 Language detection upgrade (prerequisite for fragments to fire)

`detect_language` today: Devanagari threshold/markers only; roman always en;
hinglish undetectable; marker-less Marathi → hi. Target: scored markers
(hi set vs expanded mr set, tie → hi; threshold 20→8 Devanagari chars with
latin-dominance guard) + Roman branch: ≥3 distinct Hinglish function-word
markers (`hai, hain, ka, ki, ke, ko, mein, aur, ya, nahi, kya, kyun, hota,
tha, thi, yeh, woh…`) **and** ≥15% token share → `hinglish` (ratio guard keeps
English-with-quoted-Hindi at en). Move detection + chunk splitting to new
modules first (clarity headroom in baselined `ingestion.py`): pure move,
re-exports keep importers unchanged.

Also: chunk overlap 800 chars (word-boundary trimmed) in `split_source` —
duplicates absorbed by existing merge (now incl. required_words union);
log chars dropped by the 40k truncation; record failed-chunk count.

## 3. Ranked desync catalog (why §2.2 is shaped this way)

| # | Desync | Hits |
|---|---|---|
| 1 | Teacher PUT partial rebuild: accepts/spoken/implied_by destroyed; traps/variants/follow_up stale (`teacher.py:550-555`) | Every teacher edit on seed chapters; tutor speaks **old** hi/mr prompt while UI shows new answer |
| 2 | Chapter language PATCH without content funnel | Cross-script switch = wrong-voice TTS + STT grading wrong-language tokens |
| 3 | Uploads never create variants/traps/follow_up/implied_by; accepts=[point]; subject↔language unchecked | All uploaded chapters; roman Hinglish→en voice, marker-less Marathi→hi voice |
| 4 | Seed sync gating: no bump = silent no-op; bump = full overwrite of all seed rows; teacher-origin rows frozen forever | Content fixes absent in prod until bump; bump orphans progress labels |
| 5 | Progress label orphaning on any chunk rebuild (labels are FKs with no FK) | Child loses landed credit; reports/XP(finalize) incoherent |
| 6 | `expected_answer`/`model_answer` language-blind (no language param) | Reveal speaks stored answer in session voice regardless of script |
| 7 | Comparison silent downgrade to recall on unsupported parse; kind↔metadata dual truth | Uploaded tables graded as recall; slot pairing lost |
| 8 | Stored `required_words` staleness: language-blind stored-wins, backfill freeze, cap inconsistency (seed uncapped vs 15) | Slot nudge silently stops after PATCH/edits (narrow, silent) |
| 9 | Prewarm orphaning after edits (text-addressed ⇒ safe, but nothing re-enqueues; prune never reclaims) | Cost/latency until daily prewarm; storage leak |
| 10 | Stale `follow_up` + direct-`.prompt` readers (summary, transcripts, LLM prompts) | Old/wrong-language text in reports and grader prompts |
| 11 | `subject_id`↔language incoherence, unfixable via PATCH (no subject field) | Catalog misfiling only |

Phase 0/1 already closed: required_words carriage (upload), cue/greet/
needs_question deletion, unsupported-comparison fallback. Residual from that
pass: teacher PUT still has no required_words extras field (re-derives only).

## 4. Phased rollout

- **Phase A — deterministic funnel (no LLM, ship first):** extract
  `language_detect`/`source_split` modules (pure move); preservation merge +
  clearing rules in PUT path (§2.2 items 1–7 incl. progress remap); chapter
  PATCH gate; zero/duplicate key_points validation; direct-`.prompt` readers →
  `prompt_text(q, lang)`; backfill `--refresh` or deprecate stored bag to
  derive-at-read. Unit-testable offline. Fixes catalog #1/#2/#5/#7/#10.
- **Phase B — detection + plumbing:** scored detection incl. Roman Hinglish
  (§2.5); subject/language warning on import (`ImportOut.language`; `Subject.
  language` column deferred — warning-only first); chunk overlap + truncation
  logging. Fixes #3 detection half, #11 visibility half.
- **Phase C — prompt fragments (hybrid):** profile `llm_label` +
  `prompt_fragments`, builders per site, `prompt_text` in coverage/comparison,
  kill-switch setting; subject overlays for extraction. Gate: F1/F4/F5 evals.
- **Phase D — edit-by-instruction (text first):** propose endpoint + diff
  preview + segment check + override flag + audit table; dictation fast-follow
  in same panel. Depends on Phase A funnel.
- **Phase E — enrichment:** accepts augmentation + variants (validation-ready),
  then traps + implied_by behind per-language eval fixtures (F6); CLI backlog
  backfill (~₹2.55). Generation site decision (§2.3) taken here.
- **Deferred/human:** hi/mr seed trap authoring + mr seed terminal sweep under
  one `QUESTION_CONTENT_VERSION` 6→7 bump (native review); hinglish
  `recitationCopy` authoring (~170 lines); `Subject.language` column (expand-
  contract, bundle with any `follow_up` drop decision into one `0005`);
  prewarm multi-language per chapter (cost gate LIVE-7); legacy SarvamSTT
  adapter deletion (gate LIVE-8); Indic stopwords in `content_words` (V8 —
  deferred per planner D16 pending live hi/mr continuation evidence).

## 5. Live eval fixtures (gate for C/D/E claims; run as scripts, not CI)

Same photosynthesis source rendered EN/HI/MR/HINGLISH (fixtures in explorer
report): **F1** extraction equivalence per language (normalized equality,
needs_review rate, required_words verbatim-in-answer, hinglish must not emit
Devanagari); **F2** Devanagari comparison-table extraction; **F3** vision
transcription per script (± language hint); **F4** coverage cross-lingual
matrix (4 child languages × EN/HI labels); **F5** comparison coach per language
(script of `say`, ≤14-token trim safety, p95 vs 0.9s cap); **F6** Phase-E
traps/variants (trap fails verbatim yet retained + fires; variant accepts land
points; correction language correct); **F7** detection edges (marker-less
Marathi, Roman Hinglish paragraph).
Provider gates LIVE-1…8 from the config planner (8 STT combos, codemix script,
voice existence, endpointing per language, alignment counts, browser locales,
prewarm dry-run, legacy-adapter WS smoke) remain as listed there.

## 6. Open decisions for the user (post-compaction kickoff)

1. Generation site for traps/variants/accepts: ride extraction call (cheaper,
   teacher sees them in review) vs import-time enrichment call (failure-isolated,
   baseline-first). (§2.3)
2. `follow_up`: drop column+UI (migration `0005`) or wire a consumer first?
3. Chapter-language PATCH: hard-refuse cross-script switches without target
   content, or warn-and-allow? (§2.2 item 8)
4. Hinglish product commitment: author `recitationCopy` hinglish strings now
   (human content), or keep English chrome fallback until detection+prewarm land?
5. Super-wrong verdict line (separate track, eval done): implement
   "That is not the right answer." + answer opening on **second** consecutive
   super-wrong turn (coach_step==1), pre-generated fixed copy ×4 languages?
   Planner + implementation not yet run.
6. Docs commits: `key-terms.md`, `matching-and-grading.md`, this doc, and the
   older deferred docs edits — one docs commit, or fold into Phase A?
