# Key terms — MySenpai codebase glossary

Scope: terms **as used in this codebase** at HEAD `d5446f7` plus the uncommitted stall-ladder edit in `api/app/tutor/pedagogy/coaching.py` (`_answer_start_line` / `_stall_line`, step-keyed prompt → opening → prompt). Generic dictionary meanings are noted only where they differ from local use. Every `file:line` below was verified by grep/read at write time; refs give the defining site plus 1–3 key consumers, not every occurrence.

## Contents

- [Tokens & text units](#tokens--text-units)
- [Answer structure](#answer-structure)
- [Grading & runtime alignment](#grading--runtime-alignment)
- [Continuation (pause path)](#continuation-pause-path)
- [Marks & timing (server + browser)](#marks--timing-server--browser)
- [Turn machinery](#turn-machinery)
- [Tutor speech acts](#tutor-speech-acts)
- [Reveal lifecycle](#reveal-lifecycle)
- [Audio infra: clips, cache, storage](#audio-infra-clips-cache-storage)
- [Session & data](#session--data)
- [Inconsistent or legacy terms](#inconsistent-or-legacy-terms)

## Tokens & text units

**token (surface token)**
*Like slicing a sentence by spaces — every piece counts, even "the".*
A whitespace-split piece of the authored answer. In pedagogy code this is `normalize(text).split()` or raw `answer.split()`; indices into this list are the same indices word marks use, so a span can address stored audio.
Used in: `api/app/tutor/text_utils.py:141-142` (`tokens()`),
`api/app/tutor/pedagogy/continuation.py:147-154` (`_tokens`: surface + normalized lists), `api/app/voice/word_marks.py:119-125` (token list must agree with text or `MarksError`).

**content word / content token (`content_words`)**
*The words that carry the lesson, with the small glue words scooped out.*
`tokens()` minus `_FILLER` and one-letter tokens, order preserved. Counts built on it ("meaningful words said") ignore pronouns, auxiliaries and disfluencies. Note its exclusion set is `_FILLER`, **not** `STOPWORDS`.
Used in: `api/app/tutor/text_utils.py:145-147` (definition),
`api/app/tutor/pedagogy/continuation.py:97-100` (frontier matching), `api/app/tutor/pedagogy/coaching.py:266-268` (`is_too_short`: <3 content words).

**stopword (`STOPWORDS`)**
*The tiny glue words the grader skips when checking if a point was said.*
A deliberately small 21-word English set ("a, an, and, are, as, at, be, by, for, from, in, is, it, of, on, or, that, the, their, them, to, with"). Used for phrase matching only; adding words loosens the overlap test.
Used in: `api/app/tutor/text_utils.py:17-40` (definition + rationale),
`api/app/tutor/pedagogy/grading.py:170-174` (`_phrase_tokens` drops them), `api/app/tutor/pedagogy/slot_correction.py:47` (slot stops = glue ∪ STOPWORDS).

**filler (`_FILLER`) — and two look-alikes**
*Hesitations and pronouns like "uh", "I", "which" — present, but not content.*
`STOPWORDS` plus ~70 pronouns/auxiliaries/disfluencies (incl. "which", "uh", "म्हणजे"-class items in Devanagari). Passes differ: e.g. "which" is filler for `content_words` but a **content** word for `_phrase_tokens`, and it is `dangling_glue` in English profiles. Two unrelated sibling sets also exist: `_STOP_FILLER` (stop-request detection) and `_EN_SLOT_EXTRAS` (slot only).
Used in: `api/app/tutor/text_utils.py:44-117` (definition; comment 42-43),
`api/app/tutor/pedagogy/coaching.py:307-343` (`_STOP_FILLER`), `api/app/tutor/pedagogy/slot_correction.py:28-31` (`_EN_SLOT_EXTRAS`).

**normalize / `same_word` (morphology)**
*Lowercase, strip punctuation, then treat "makes/made/making" as one word.*
`normalize` is NFKC + casefold + punctuation→space (keeping Indic combining marks). `same_word(a,b)` is true on equality or intersecting small variant sets (suffix stripping + a hand-listed irregulars table); synonyms never match ("near" ≠ "attached").
Used in: `api/app/tutor/text_utils.py:132-138` (`normalize`),
`api/app/tutor/text_utils.py:223-271` (`_word_variants`, `same_word`), `api/app/tutor/pedagogy/grading.py:186-194` (ordered matching per token).

**dangling glue**
*Words like "in which" that sound unfinished with nothing after them.*
Profile-owned set of articles/postpositions/auxiliaries a continuation window must not end on. Also reused as slot-correction stopwords.
Used in: `api/app/tutor/language/profile.py:42-44` (field),
`api/app/tutor/language/en.py:38-98` (English set, incl. "which" at :91), `api/app/tutor/pedagogy/continuation.py:157-160` (`_is_dangling`).

**terminal token**
*A word wearing the end-of-sentence mark, like `Food.` or `…।`.*
A surface token whose trimmed form ends with `.`/`।`/`!`/`?`. Used as the sentence-boundary test everywhere segmentation is needed; distinct from the profile field `terminal` (the character itself) and from "terminal rung" (end of the coaching ladder — see audit).
Used in: `api/app/tutor/pedagogy/continuation.py:163-172`
(`_TERMINAL_PUNCT`, `_is_terminal`), `api/app/tutor/pedagogy/slot_correction.py:226-236` (`_sentences` ranges).

**sentence segmentation**
*Chopping the authored answer at its full stops, keeping pieces intact.*
Regex split after `[.!?।]` for picking "the sentence that carries a point"; index-range split (after terminal tokens) where token indices must survive.
Used in: `api/app/tutor/pedagogy/coaching.py:431-455` (`_SENTENCE_SPLIT`,
`model_sentence_for`), `api/app/tutor/pedagogy/slot_correction.py:226-236`, `api/app/voice/speech_assets.py:483-498` (compiles each sentence as a line).

## Answer structure

**expected_answer / model_answer**
*The answer key: the full correct answer the child should end up saying.*
`expected_answer` is the stored column (always present, may be easy to misread as per-child expectation). `model_answer(question)` is the derived view: the column if non-empty, else the points' spoken words joined.
Used in: `api/app/database_models.py:140` (column),
`api/app/tutor/pedagogy/question_content.py:106-118` (`model_answer()`), `api/app/tutor/pedagogy/grading.py:942` (explicit-help reveal text).

**recall_chunk (label / spoken / accepts / cue)**
*One idea in the answer, like a bead on a string, with the words to say it.*
A dict in `Question.recall_chunks`, keyed everywhere by its `label`. `spoken` = the point's own speakable words (≠ label, which may be a mere grader key). `accepts` = authored alternative phrasings credited as equal. `cue` = legacy authored question per point; stored but no longer spoken. Comparison chunks add `side`/`group`/`pair` (same dict shape).
Used in: `api/app/database_models.py:141`,
`api/app/tutor/pedagogy/question_content.py:24-54` (`chunk_index`, `spoken_of`), `api/app/seed.py:38-50` (tuple→dict incl. `cue`), `api/app/content/ingestion.py:829` (`"cue": ""` on ingest).

**key_points**
*The short checklist names of the beads, kept flat for tools that need it.*
Stored list of point strings parallel to `recall_chunks` labels. Its main runtime job now is feeding the required-word bag derivation (multi-word points stay whole in the bag), not grading — grading uses the chunks.
Used in: `api/app/database_models.py:142`,
`api/app/tutor/pedagogy/slot_correction.py:186-190` (`required_words_for` passes `key_points`), `api/app/routers/materials.py:109` (upload write).

**required_words bag**
*A bag of must-say words/phrases from the answer, for spotting one omission.*
Ordered, de-duplicated list: multi-word key points that occur verbatim in the answer become single entries, other content tokens join singly, capped at 15 when merged with suggestions. `None` in the DB means "derive at runtime"; spellings are answer-surface forms, matched via `same_word`.
Used in: `api/app/database_models.py:143-145` (column + comment),
`api/app/tutor/pedagogy/slot_correction.py:100-142` (`derive_required_words`), `api/app/tutor/pedagogy/slot_correction.py:145-190` (`merge_required_words`, `required_words_for`).

**trap (`wrong_claim` / `accepts` / `correction`)**
*A planted misconception: if the child says it, correct it, don't credit it.*
Authored dicts in `Question.traps`. Detection tries `wrong_claim` plus its `accepts` aliases; the trap clause is stripped from the heard text before grading so its words can't credit other points. `trap_chunk` picks the nearest point to paint "wrong".
Used in: `api/app/database_models.py:146`,
`api/app/seed.py:115-118` (example trap), `api/app/tutor/pedagogy/grading.py:617-666` (`_strip_trap`, `trap_chunk`), `api/app/tutor/pedagogy/grading.py:731-772` (`find_trap`, `_trap_phrase_present`).

**landed / missing**
*Gold ticks and gaps: points said correctly vs. still to say.*
`landed` = labels credited correct so far this question; `missing` = labels not (yet) correct. They travel in `DialogueResult`, `QuestionProgress` (`landed_labels`/`missing_labels`), and the wire `ProgressOut`. "Landed" points never reset the assistance budget.
Used in: `api/app/tutor/pedagogy/grading.py:775-789` (`DialogueResult`),
`api/app/database_models.py:244-248`, `api/app/api_schemas.py:241-249`.

**chunk states (correct / assisted / practiced / near / wrong / missing)**
*Colour of each bead: green independent, amber helped, red said-wrong.*
`assess_chunks` emits correct/near/wrong/missing; post-assistance new matches are relabelled `assisted` (covered, not mastery); read-back-only matches are `practiced`. Summary counts only states outside {assisted, practiced} as independent strengths. Wire type is a 6-way union.
Used in: `api/app/tutor/pedagogy/grading.py:669-721` (`assess_chunks`),
`api/app/tutor/pedagogy/grading.py:950-957` (assisted relabel), `api/app/tutor/pedagogy/readback.py:44-47` (practiced), `app/src/lib/api/types.ts:119-123` (union).

**progress**
*The per-question scoreboard the client renders as chips.*
Server-side `QuestionProgress` row (stage, attempts, landed/missing, chunk_states, correction_tries, complete), serialised as `ProgressOut`. Not the lesson summary — one question at a time.
Used in: `api/app/database_models.py:235-254`,
`api/app/api_serializers.py:100-126` (`progress_out`), `app/src/lib/api/types.ts:125-133`.

## Grading & runtime alignment

**grading / `evaluate_answer`**
*The marker: reads the child's turn, ticks points, picks the next line.*
Pure function of (question, text, landed, stage, attempts, coach_step, prior states/tries) → `DialogueResult` with landed/missing/stage/meta and an optional completion plan. Increments `attempts` itself; never spends assistance except via the coach step it returns (spending is the engine's).
Used in: `api/app/tutor/pedagogy/grading.py:905-925` (signature, `attempts+=1`),
`api/app/tutor/session/session_writer.py:205-228` (`_apply_student_turn`).

**`assess_chunks`**
*Sorting every point into correct / near / wrong / missing for this turn.*
Exact matches first (incl. umbrella points implied by others), then wrong (negation or wrong comparison column), then near. Prior correct sticks.
Used in: `api/app/tutor/pedagogy/grading.py:669-721`,
`api/app/tutor/pedagogy/grading.py:949` (call site in `evaluate_answer`).

**`phrase_present` / ordered subsequence**
*The point's content words appear in order — gaps between them are fine.*
Content words (`_phrase_tokens`, STOPWORDS dropped) found as an ordered subsequence via `same_word`; a negation in a gap or just before invalidates it. `accepts` variants must be listed; nothing fuzzy counts here.
Used in: `api/app/tutor/pedagogy/grading.py:177-243`
(`_ordered_spans`, `_ordered_positions`, `phrase_present`), `api/app/tutor/pedagogy/grading.py:399-467` (`matched_labels`).

**near-miss**
*Close to a point but worded differently — correct it in place, never tick it.*
Best-window word-level **Dice** ratio `2·LCS/(len+size)` ≥ 0.4 **and** set-overlap ≥ 0.5, only for points with ≥3 content words (short points get no near window: "uses water" vs "uses sunlight" are different points).
Used in: `api/app/tutor/pedagogy/grading.py:45-53` (thresholds),
`api/app/tutor/pedagogy/grading.py:498-545` (`_near_score`, `_chunk_near`).

**frontier + monotone matching**
*How far into the answer the child reliably got, never going backwards.*
`_frontier` finds the furthest expected content token matched by ≥2 heard content words in order, allowing ≤1 skipped expected and ≤1 substituted heard word between matches; bigger jumps break the chain (off-track→None). Its index anchors continuation spans and the pause "did they advance?" test.
Used in: `api/app/tutor/pedagogy/continuation.py:44-144`
(`_Frontier`, `_rank`, `_frontier`), `api/app/tutor/pedagogy/continuation.py:328-354` (`answer_position`, `advances_answer`).

**anchors / gap / skip (slot alignment sense)**
*Pinned matched word-pairs; the empty space between two pins is the gap.*
Greedy monotone alignment: earliest heard match per expected content token. A firing slot gap holds exactly one missing bag unit, no other content, no negation, inside one sentence. Beware: grading also has `_group_anchors` (comparison column headings) — a different "anchor".
Used in: `api/app/tutor/pedagogy/slot_correction.py:281-296` (`_anchors`),
`api/app/tutor/pedagogy/slot_correction.py:349-397` (`_first_firing_gap`), `api/app/tutor/pedagogy/grading.py:264-303` (`_group_anchors`, `_nearest_group`).

**slot correction (detector + fast path)**
*The child skipped exactly one required word — say that little phrase back.*
Pure detector: faithful in-order recitation, one missing bag unit between anchors, nothing substituted, no trap/negation/repeat/comparison. Engine fast path fires it ~0.35 s after VAD stop instead of waiting for the 2 s deadline, spending shared assistance; a fingerprint stops a re-grade.
Used in: `api/app/tutor/pedagogy/slot_correction.py:1-11,409-440` (docstring,
`detect_slot_correction`), `api/app/tutor/pedagogy/slot_correction.py:193-200` (`SlotCorrection`: span/line/`bag_token`/`sentence_index`), `api/app/tutor/engine/slot_turn.py:337-355` (`schedule_slot_correction`).

**`bag_token` / `sentence` (slot sense)**
*The one missing bag entry, and which sentence of the answer it sits in.*
`bag_token` is the bag entry string (word or phrase) that was omitted; `sentence_index` indexes `_sentences(answer)` so the recast span can be built inside that sentence only (≤7 surface tokens).
Used in: `api/app/tutor/pedagogy/slot_correction.py:194-210`,
`api/app/tutor/pedagogy/slot_correction.py:246-278` (`_slot_units`), `api/app/tutor/pedagogy/slot_correction.py:312-346` (`_recast_span`).

**word-marks alignment (TTS sense: aligned-version clips)**
*Audio slices only work if every mark lines up with the answer's words.*
`engine/continuation.play_continuation_span` requires: clip exists, `marks_source == ALIGNMENT_VERSION` (`stt-nova3-v1`), and `len(clip.words.words) == len(answer.split())` — else it returns False and the caller synthesises live. Slice bounds come from mark start/end ms.
Used in: `api/app/tutor/engine/continuation.py:21-76` (all three gates),
`api/app/voice/word_marks.py:25-26` (version constants).

**provider `word_alignment` (offline aligner)**
*Deepgram re-listens to the finished clip once and times each authored word.*
Compile-time only: maps recognized words to authored tokens **by position** (ordinal mapping survives spelling variants), interpolates dropped words between neighbours ("anchors" here too), emits `marks_source=stt-nova3-v1`. This is *not* runtime alignment of the child's speech (frontier/slot above).
Used in: `api/app/providers/deepgram/word_alignment.py:1-6,190-202`
(docstring, `map_words`), `api/app/voice/speech_assets.py:365-395` (`align_wav` in `ensure_asset`, envelope fallback).

## Continuation (pause path)

**continuation span / window**
*A few borrowed words plus the next few real ones, addressed by token index.*
`ContinuationSpan(start, end, text)`: surface-token indices into the model answer `[start, end)` plus the joined text. The "window" is the same span viewed as the speakable slice; it never crosses a sentence boundary.
Used in: `api/app/tutor/pedagogy/continuation.py:30-41` (dataclass),
`api/app/tutor/pedagogy/continuation.py:268-325` (`continuation_span`).

**overlap tokens / new tokens / max_new**
*Echo the last bit a little, then move forward a little — in two currencies.*
Overlap counts **surface tokens** (echo); new/max_new count **content tokens** with glue included in the span ("in which green plants", not "in which"). Defaults 2/2/4 from settings, overridable per call.
Used in: `api/app/tutor/pedagogy/continuation.py:21-27,191-215`
(`_DEFAULT_*`, `_window_sizes`), `api/app/settings.py:220-222`.

**`_window_end`**
*Grow the new-words window only while the phrase is unfinished.*
Extends from `new_tokens` toward `max_new_tokens` while the last token is dangling glue, or the next token closes a clause (comma/terminal), or the one after is the conjunction; stops at comma/sentence end; returns None if it would swallow the whole remaining answer or still end on glue at cap.
Used in: `api/app/tutor/pedagogy/continuation.py:218-265`,
`api/app/tutor/pedagogy/continuation.py:305-319` (call + sentence guard).

**recast / `build_recast`**
*Echo the child's words, then the correct next words — a gentle redo.*
Finds the divergence point (or prefix-stop), takes ≤3 overlap words from the expected surface, appends correct words through the 3rd content word (growing by 2 per retry). No clean anchor → None → caller models the point.
Used in: `api/app/tutor/pedagogy/recast.py:244-314` (`build_recast`),
`api/app/tutor/pedagogy/coaching.py:605-653` (`recast_chunk_message`).

**`_divergence`**
*The first expected content word the child didn't say in order.*
Walk expected tokens monotonically over heard tokens; at the first miss, return where correction starts (pulling in a possessive before it), where to resume in heard speech, and whether the child had simply stopped.
Used in: `api/app/tutor/pedagogy/recast.py:84-120`,
`api/app/tutor/pedagogy/recast.py:278-295` (consumed in `build_recast`).

## Marks & timing (server + browser)

**WordMarks (`words` / `marks` / `starts`)**
*Each word's start/end millisecond inside its clip — the karaoke timing sheet.*
Canonical v2 envelope: `schema/unit/epoch/duration_ms/text_sha256/ token_count/words[]` where each word is `{index,text,start_ms,end_ms}`. Server type `WordMarks.words` is a tuple of `WordMark`; client type mirrors it. `starts` alone = just the `start_ms` list for highlighting.
Used in: `api/app/voice/word_marks.py:19-88` (schema, envelope),
`app/src/lib/wordTiming.ts:15-24` (client interface), `api/app/voice/speech_assets.py:168-177` (`TTSClip.words`).

**`resolveWordStarts` fallback chain**
*Marks first, then listen to the PCM, then guess evenly — never no highlight.*
Valid server marks → PCM-derived starts (RMS voiced runs snapped to word boundaries) → duration-weighted estimate (`words×380ms` floor). Same algorithm exists server-side for building envelope marks.
Used in: `app/src/lib/wordTiming.ts:65-102` (`resolveWordStarts`),
`app/src/lib/wordTiming.ts:136-243` (`wordStartsFromPcm`), `api/app/voice/word_timing.py:79-181` (server twin).

**`marksInvalid`**
*Server sent marks, but they don't match these words — logged once, fallback used.*
True only when marks were present yet failed `marksForWords` validation (schema/unit/epoch/end, count, per-word text/index, sane times).
Used in: `app/src/lib/wordTiming.ts:58-101`,
`app/src/lib/recitationWire.ts:131-149` (wire→state), `app/src/pages/RecitePage.tsx:1598-1602` (log-once consumer).

**clip slice (PCM slicing by marks)**
*Cutting a bite out of the stored recording instead of re-recording it.*
`slice_pcm(start_ms,end_ms)` returns a new in-memory `TTSClip` (marks carried unchanged); `slice_wav` is the WAV twin with 90/120 ms air padding. Continuation/slot playback slices between mark times; single-word replay uses `slice_wav`.
Used in: `api/app/voice/speech_assets.py:191-252`,
`api/app/tutor/engine/continuation.py:65-68`, `api/app/routers/voice_readback.py:187-193`.

**jitter buffer (120 ms)**
*A small head-start cushion so downloaded audio chunks play without gaps.*
Reveal playback schedules each chunk at `max(now + 0.12s, streamCursor)` on the Web Audio clock; later chunks append contiguously. Browser-side only — not the server's 20 ms frames (see audio chunk).
Used in: `app/src/pages/RecitePage.tsx:681-684,690-702`.

**settle / epoch / fingerprint dedup**
*Don't answer the same buffer twice: remember (text, question, speech-epoch).*
`child_epoch` bumps on genuine new speech (VAD start / typed answer). `emit_assistance` stores `(normalize(text), qid, epoch)` after successful playback; `is_unchanged_buffer` then suppresses re-grade/re-continuation of that exact buffer. "Settle" here ≈ the buffer being declared handled.
Used in: `api/app/tutor/engine/assistance.py:56-89` (epoch + fingerprint),
`api/app/tutor/engine/assistance.py:92-122` (`emit_assistance` remembers), `api/app/tutor/engine/tutor_processor.py:383-386` (state field).

**`same_turn_text`**
*Same utterance arriving twice (interim final + polished final) counts once.*
Normalised equality or a ≥80%-similar word overlap means "same turn"; used to ignore a late provider final after the turn was already graded.
Used in: `api/app/tutor/engine/tutor_processor.py:105-117`,
`api/app/tutor/engine/tutor_processor.py:1225,1895`.

## Turn machinery

**turn**
*One child utterance the tutor treats as a unit — talk, pause, decide.*
A turn may arrive as several STT pieces (interims, segment finals) and is only graded/continued once, at the pause deadline or a committing final. Persisted student/assistant turns use kind `final` by default.
Used in: `api/app/tutor/engine/tutor_processor.py:2024-2060` (segment-final
handling), `api/app/tutor/session/session_writer.py:154-172` (`_turn`).

**attempt**
*Every graded student turn on this question, helpful or not.*
`evaluate_answer` increments it unconditionally (incl. explicit-help and trap turns). It is *not* the assistance count: attempts measure tries, `coach_step` measures help spent. See audit for where attempts proxy step.
Used in: `api/app/database_models.py:243`,
`api/app/tutor/pedagogy/grading.py:925,1074`, `api/app/tutor/pedagogy/coaching.py:393-400` (`silence_may_advance`).

**step / `coach_step` (assists spent)**
*How many helps already spent on this question. Three spends and it's over.*
`CoachDecision.step` = coaching turns given after this one; grading carries it as `coach_step`, the engine as per-question `_coach_steps`. Landed points never reset it; only a new question starts fresh. Rebuilt on reconnect by counting coach/pause/(legacy hint) observations.
Used in: `api/app/tutor/pedagogy/coaching.py:249-263,505-544`,
`api/app/tutor/engine/assistance.py:30-45` (`used`/`spent`), `api/app/tutor/session/session_writer.py:72-87` (`_load_coach_steps`).

**pending buffer (`_pending_stt` / `_last_interim` / `merge_transcript`)**
*The in-flight heard text, not yet a turn: committed pieces + live partial.*
`_pending_stt` accumulates provider finals via `append_segment`; `_last_interim` holds the latest partial; `merge_transcript` combines them without duplication (partial repeats/continues/older-copy cases).
Used in: `api/app/tutor/engine/tutor_processor.py:318-320,959,2047`,
`api/app/tutor/text_utils.py:286-310` (`merge_transcript`), `api/app/tutor/engine/slot_turn.py:120-124` (`_buffer`).

**interim/partial vs final transcript**
*Ghost words while speaking vs. the provider's settled words.*
Interims (`_last_interim`) are provisional and only merged in because a provider final can land late; finals append (`append_segment`, overlap-trimmed) and may commit the turn. Only the merged text is ever graded/heard-checked.
Used in: `api/app/tutor/text_utils.py:286-342`,
`api/app/tutor/engine/tutor_processor.py:1989-2052`.

**segment (STT segment)**
*One provider-finalised chunk of the utterance — not loads to the turn.*
Deepgram finalises at its own endpointing intervals, so a turn is several segments joined by `append_segment` (2+ word overlap trimmed, single-word repeats kept as real speech). Distinct from sentences and TTS segments.
Used in: `api/app/tutor/text_utils.py:313-342` (`append_segment`),
`api/app/tutor/engine/tutor_processor.py:2047,2024`.

**pause gate / deadline / grace**
*Wait 2 s of real silence, then give the provider 0.5 s to finish — decide once.*
`turn_silence_s` (2.0 s from actual speech end) arms `_pending_deadline`; at flush, `stt_final_grace_s` (0.5 s) holds for a trailing provider final; then `_decide_pending` chooses continuation vs grade exactly once.
Used in: `api/app/settings.py:132,136`,
`api/app/tutor/engine/tutor_processor.py:1819-1833,1872-1926`.

**idle coach**
*After playback ends and nobody speaks, check back in after ~6 s — once.*
`_arm_idle(idle_coach_s)` (default 6 s from settings) starts `_idle_timer`; a still-empty buffer with attempts>0 may advance, silence alone never does.
Used in: `api/app/settings.py:139`,
`api/app/tutor/engine/tutor_processor.py:1479-1519`, `api/app/tutor/pedagogy/coaching.py:393-400`.

**VAD `speech.start` / `speech.end`**
*Local voice-activity edges: the child started / stopped sounding.*
Silero (or TEN/FireRed) VAD frames drive barge-in, idle timing and the events sent to the client (`speech.start` on confirmed barge-in). Deepgram owns turn-finalising endpointing; local VAD stop never finalises it.
Used in: `api/app/voice/voice_activity.py:82-113` (`create_vad`),
`api/app/providers/deepgram/streaming_stt.py:71-73,94-100`, `api/app/tutor/engine/tutor_processor.py:839`.

**barge-in**
*The child talks over the tutor; the tutor stops and listens.*
Confirmed when live playback + VAD/interim evidence passes the guards (short-barge echo checks); speech gate treats over-tutor speech as barge-in, not echo. Playback cut short makes `speak` return False (no assist spent).
Used in: `api/app/tutor/engine/tutor_processor.py:801-845`,
`api/app/voice/speech_gate.py:115-120`, `api/app/voice/cached_speech.py:187-214`.

**endpointing**
*The provider's own "utterance over" decision (Deepgram `speech_final`).*
Deepgram: `deepgram_endpointing_ms` = 2000 (its silence trigger) paired with held `speech_final` while VAD still hears the child. Sarvam uses VAD-style endpointing with `sarvam_stt_silence_ms` = 2000. Server deadline is a backstop.
Used in: `api/app/settings.py:120,147`,
`api/app/providers/deepgram/streaming_stt.py:71-73,144`, `api/app/providers/sarvam/streaming_stt.py:34`.

**preroll / tail (speech gate)**
*Keep a little before the first word and after the last, for provider ears.*
Gate forwards to STT only: preroll ring (default 400 ms in class, **800 ms** wired from settings) replayed on VAD start, speech, and a 2.8 s tail (plus
0.8 s reopen after tutor playback) so provider endpointing still closes.
Used in: `api/app/voice/speech_gate.py:12-17,39-72,115-133`,
`api/app/routers/live_tutor_ws.py:162-164`, `api/app/settings.py:170`.

**echo guard / `echo_reference`**
*Don't grade the tutor's own voice ringing back through the mic.*
`_echo_reference` is the last line marked as reference (most assists set `echo_reference=False`); interim text matching it inside its window is dropped. Reveal/read-back lines opt out explicitly.
Used in: `api/app/tutor/engine/tutor_processor.py:368,446-462,769-772`,
`api/app/tutor/engine/reveal_playback.py:124-131`.

## Tutor speech acts

**nudge**
*A small spoken push to keep going — usually the pause-path continuation.*
Umbrella word in comments/copy for pause nudges, idle nudges and recast "nudge words". Not a distinct budget: every nudge spends the same assist.
Used in: `api/app/tutor/pedagogy/mastery.py:3-4`,
`api/app/tutor/session/session_writer.py:263-274` (`_record_pause_nudge`), `api/app/tutor/pedagogy/recast.py:214-220` (`_correction` "nudge").

**assist / assistance (`emit_assistance`, `ASSISTANCE_BUDGET=3`)**
*Any help spent on a question, funnelled through one locked door.*
Pause continuation, graded correction, silence/idle nudge, comparison and slot correction all call `emit_assistance`: check budget under a lock, play, only then step++, fingerprint, persist. At cap it returns False and the caller goes terminal-practice. Budget constant lives in mastery.
Used in: `api/app/tutor/pedagogy/mastery.py:9-10`,
`api/app/tutor/engine/assistance.py:1-9,92-122`, `api/app/tutor/pedagogy/coaching.py:42-44` (`nudge_budget` alias).

**coach decision / reason labels**
*The ladder's verdict: what to say, why, and whether the question ends.*
`CoachDecision(text, step, reason, awaiting_echo, advance, complete, chunk)`. Reasons seen in code: `complete`, `explicit_help`, `capped`, `repeated`, `correct_in_place`, `correction_capped`, `continuation`, `graded`, `slot_correction`, plus caller-passed `stalled`/`silence`. Terminal decisions (`advance=True`, full answer) spend no assist.
Used in: `api/app/tutor/pedagogy/coaching.py:249-263,505-544`,
`api/app/tutor/pedagogy/grading.py:943,1001,1021,1044`, `api/app/tutor/engine/graded_line.py:31-32,55,77`.

**continuation (pause) vs graded line**
*Pause = child stopped mid-answer, tutor supplies next words; graded = after a full turn.*
Pause path: `_decide_pending` → continuation span → `_speak_pause_nudge`. Graded path: `evaluate_answer` → possibly the same span via `speak_graded_line` (reason fallback `"graded"` vs `"continuation"`). Both slice audio identically; only the trigger and record kind differ.
Used in: `api/app/tutor/pedagogy/continuation.py:366-384`
(`expected_continuation`), `api/app/tutor/engine/graded_line.py:42-77`, `api/app/tutor/engine/tutor_processor.py:939-975`.

**prompt re-ask / stall ladder (step-keyed)**
*Off-track ladder: prompt → opening words → prompt again → (cap) full answer.*
`decide` (step = assists already spent): step 0 prompt, step 1 `_answer_start_line` (surface slice through 2nd content token, 3rd if >4), step ≥2 prompt again; cap (`step ≥ 3`) checked before any continuation and returns terminal practice. `remaining_message` approximates this with attempts as proxy (see audit).
Used in: `api/app/tutor/pedagogy/coaching.py:477-502,505-565` (uncommitted
stall-ladder edit at `d5446f7+`).

**explicit help**
*The child plainly asks for help — show the answer, don't ask again.*
First-person phrases in en/hi/mr ("I forgot", "मुझे नहीं पता", "मला माहीत नाही") or whole-turn bare forms (particles stripped). In grading it jumps straight to terminal practice with prior correct points preserved.
Used in: `api/app/tutor/pedagogy/coaching.py:64-135,271-281`,
`api/app/tutor/pedagogy/grading.py:932-945`.

**stop**
*"Can we stop?" ends the session — a tight vocabulary so science answers pass.*
Whole turn must be stop-verbs + fillers only; "plants stop growing" is content, not a request. Next/skip is a separate tight phrase check.
Used in: `api/app/tutor/pedagogy/coaching.py:286-351` (`is_stop_request`),
`api/app/tutor/pedagogy/coaching.py:356-390` (`is_next_request`).

## Reveal lifecycle

**reveal (`answer.reveal`)**
*Show the answer on screen, then speak it — text first, audio second.*
`begin_reveal` sends `{type:"answer.reveal", question_id, reveal_id, answer, points, mode, …marks}` **before** `speak(..., reveal=True)`, and records the answer as an assistant turn under its own question.
Used in: `api/app/tutor/engine/reveal_playback.py:75-134`,
`api/app/tutor/engine/tutor_processor.py:535,557` (show/say call sites).

**mode `show` vs `say`**
*Show = look and move on. Say = look, listen, then read it back yourself.*
`show`/`action=advance` (clean success) vs `say`/`action=readback` (practice). Client coerces anything non-`say` to `show`; the phase inside `say` (`read`→`say`) tracks whether read-back listening has begun.
Used in: `api/app/tutor/engine/reveal_playback.py:1-8,80-113`,
`app/src/lib/recitationWire.ts:34,72,158`, `app/src/pages/RecitePage.tsx:443-459`.

**`reveal_id` / `playback.done`**
*A receipt: this exact reveal finished playing — idempotent, stale-proof.*
Unique `rev-<uuid>` per reveal; client acks `{question_id, reveal_id, reason: ended|skipped}`. `complete_reveal` fires once (completed-set + pending match), else a bounded fallback timer (≥15 s / clip+8 s) stops audio first. Generic TTS-end never advances a reveal.
Used in: `api/app/tutor/engine/reveal_playback.py:26-29,85,137-231`.

**read-back (practice, no credit)**
*Child reads the shown answer aloud — practised, never mastered.*
`settle_readback` returns prior landed/missing unchanged, lists newly matched points as `practiced`, `complete=False` always. Turn kind is `readback` so transcripts/wire can tell it apart from a graded turn.
Used in: `api/app/tutor/pedagogy/readback.py:1-54`,
`api/app/tutor/engine/tutor_processor.py:1621`, `api/app/tutor/session/wire_serializer.py:119`.

**completion plan reasons (`complete` / `practice`)**
*Two endings only: success-show, or model-it-for-practice.*
`plan_completion(clean=True)` → reason `complete` (show once, advance); anything else (capped budget, explicit help, corrections exhausted) → `practice` (reveal in say mode + read-back). No answer → no plan (None).
Used in: `api/app/tutor/pedagogy/lesson_policy.py:1-11,55-75`,
`api/app/tutor/pedagogy/grading.py:864,891,1062-1064`.

**`enter_practice`**
*The practice door: reveal the whole answer in say mode, wait for the ack.*
Falls back to joined spoken points when no `expected_answer` exists; returns False (nothing to practise) if both are empty.
Used in: `api/app/tutor/engine/reveal_playback.py:234-242`.

**summary / `completed_questions`**
*End-of-lesson report card; completed = independently covered questions.*
`build_summary` counts covered questions (complete flag or all points independently landed), splits strengths vs grow (assisted/practiced points go to grow), names one next step. Persisted once at finalize.
Used in: `api/app/tutor/pedagogy/grading.py:1125-1213`,
`api/app/api_schemas.py:364,450` (wire fields).

**XP (recitation points)**
*Points for landing questions: 10 first time, 5 on a repeat, up to 5 for a partial.*
Awarded per question: 10 XP on its first completion, 5 XP on a repeat completion, and proportional partial XP up to 5 for an incomplete-but-landed question. Shown on home, the report, and the account. XP carries no rank — no percentile, league, or podium attaches to it (`docs/design/DECISIONS.md` D10).
Used in: `api/app/tutor/pedagogy/completion.py:30-92`.

**activity_days / weeks in a row (streak)**
*Days practised, counted by weeks — weekends rest.*
One row per child per active day, keyed by `activity_days.local_date` in the app timezone (`Asia/Kolkata` default). Weeks in a row = consecutive ISO weeks with activity; the this-week count = lit days this week. Source table for the home week strip (`docs/design/stitch/student-screens.md` S6); shipped in migration 0014 on `feat/streak-weeks-xp-tiers`. The flame counts weeks, not days (D11); no loss framing, freeze, or reset copy.

## Audio infra: clips, cache, storage

**TTS clip / cache (`cached_speech`, `tts_assets`)**
*Pre-recorded tutor lines: synthesise once, play the recording forever.*
Two layers share the name: the `tts_assets` DB row + object (canonical, content-addressed by text+voice+model+pace) and the live process L1 PCM cache (64 MB / 128 clips, LRU). `TTSClip` is the in-memory decoded form.
Used in: `api/app/database_models.py:158-198`,
`api/app/voice/speech_assets.py:168-177,297-322`, `api/app/voice/cached_speech.py:34-40,92-124`.

**prewarm / `spoken_lines`**
*Compile every line a question could need before any child hears it.*
`spoken_lines` = prompt parts, answer + its sentences, model fallback, point labels, spoken points + sentence-finished forms, fixed copy. `prewarm_chapter` compiles missing ones (or `--dry-run` reports); CLI in `prewarm_audio.py`.
Used in: `api/app/voice/speech_assets.py:466-559`,
`api/app/prewarm_audio.py:5-9,59`.

**live synth fallback**
*No stored clip? Say it with live TTS and don't block the lesson.*
`CachedSpeechMixin` misses fall through to the underlying Sarvam service; continuation/slot slice failures return False and the caller speaks the line normally (live, counted uncached).
Used in: `api/app/voice/cached_speech.py:69-86`,
`api/app/tutor/engine/continuation.py:24-54`.

**exact-line clip**
*Cache key is the exact string (after whitespace normalisation) — "Food." ≠ "food".*
Hence the compiler stores both point and finished-sentence forms. Lookup misses (or invalid marks, strict mode) are misses, never fuzzy matches.
Used in: `api/app/voice/speech_assets.py:297-322,499-510`,
`api/app/voice/cached_speech.py:92-93` (stripped-text key).

**slice**
*One verb, two audio encodings — check which one your call site uses.*
`slice_pcm` (live playback, no padding by default) vs `slice_wav` (one-word replay, +90/+120 ms air). Both clamp to real PCM length; the PCM — not the DB duration — is the authority.
Used in: `api/app/voice/speech_assets.py:191-252`,
`api/app/tutor/engine/continuation.py:65-68`, `api/app/routers/voice_readback.py:193`.

**audio chunk (20 ms streaming chunks)**
*⚠️ Not a recall_chunk: 20 ms of raw sound frames pushed in real time.*
`CHUNK_MS=20`; `_play` walks the PCM in `sample_rate×20ms` samples, emitting `TTSAudioRawFrame` paced to the wall clock so barge-in can cut mid-word. The browser's reveal chunks are downloads, unrelated.
Used in: `api/app/voice/cached_speech.py:34,187-214`,
`app/src/pages/RecitePage.tsx:681-684` (browser chunk, for contrast).

**envelope marks (`envelope-v1`)**
*Fallback timing guessed from the recording itself when alignment failed.*
Local RMS/syllable-weight estimate (`word_spans` → `WordMarks` with source `envelope-v1`); good to tens of ms, but continuation slicing *requires* aligned marks and falls back to live speech without them.
Used in: `api/app/voice/word_marks.py:25-26`,
`api/app/voice/word_timing.py:184-227`, `api/app/voice/speech_assets.py:385-395`.

## Session & data

**observation (kinds: coach / pause / hint-legacy / landed / misconception …)**
*A timestamped note that help or evidence happened — also the budget ledger.*
Rows written by `_record_coach` (kind `coach`, label=reason), `_record_pause_nudge` (kind `pause`, label `pause:<ms>`), landed-point and misconception writers. On reconnect, coach+pause (+legacy `hint`) rows are counted back into `coach_step`s. No new `hint` rows are ever written.
Used in: `api/app/tutor/session/session_writer.py:82-85,230-287`,
`api/app/tutor/session/transcripts.py:85` (pause-kind consumer).

**`session_writer` buffered writes**
*Batch DB writes; commit at question boundaries, not per exchange.*
Turns/observations queue in `_pending_turns`/`_pending_obs` and flush as
**two** bulk INSERTs (`_flush_pending`) — one Turso round trip per paid
line was the audio-path cost being avoided. All DB work runs off-loop under a threading lock.
Used in: `api/app/tutor/session/session_writer.py:38-70,89-122,174-189`,
`docs/architecture.md:116-117`.

**stage (values actually emitted)**
*Question lifecycle on the wire: `ask` → `collect` → `complete`.*
Server emits only these three: `ask` at creation, `collect` for correction turns, `complete` for success/practice closes. Legacy `retell` input is normalised to `collect` inside grading. The TS union still lists dead members — see audit.
Used in: `api/app/database_models.py:242` (`# ask | collect | complete`),
`api/app/routers/sessions.py:38` (`stage="ask"`), `api/app/tutor/pedagogy/grading.py:835,867,923,1067`.

**profile / language (`LanguageProfile`)**
*One frozen data record per language: voice, codes, marks — no subclasses.*
Fields: `code/label`, Sarvam `tts_voice/tts_code/indic`, `stt_sarvam/ stt_deepgram/stt_mode`, `align_code`, `readback_provider/voice`, `prompt_field` (authored column name), `terminal` (sentence char — **not** `terminal_punct`), `conjunction`, `dangling_glue`, `copy`. There is no `hint_field` in code (docs lag — see audit).
Used in: `api/app/tutor/language/profile.py:16-45`,
`api/app/tutor/language/en.py:20-100` (example incl. `terminal="."`), `api/app/tutor/language/registry.py:38` (`prompt_text` via `prompt_field`).

**Turso / R2 / object storage**
*Turso = hosted SQLite over HTTP; R2 = Canonical file store; local = hot cache.*
One-liners: DB dialect is Turso's serverless HTTP driver (`api/app/turso_dialect.py:1-5,49-56`); objects (WAVs, recordings, uploads) live in Cloudflare R2 via S3 (`api/app/platform/object_storage.py:142-150`), with `AutoObjectStorage` mirroring `tts/` locally, read-local-first (`api/app/platform/object_storage.py:367-368,486-514`).

## Inconsistent or legacy terms

Recommendations only — no code was changed for this audit.

1. **"chunk" = recall point vs 20 ms audio frames.** `recall_chunks` are authored points (`api/app/database_models.py:141`); `CHUNK_MS=20` PCM frames in `api/app/voice/cached_speech.py:34,191-204` and browser download chunks (`app/src/pages/RecitePage.tsx:681-684`) share the word. *Why it confuses:* "chunk" in a bug report is unsearchable. *Rec:* rename audio units to `frame` in docs/comments (document-only now); keep `recall_chunk` as the sole "chunk" in pedagogy prose.

2. **"token" = surface token vs counted content token.** Surface tokens are `answer.split()` (`api/app/tutor/pedagogy/continuation.py:147-154`), but settings/params named `*_new_tokens` actually count **content** words (`api/app/settings.py:221-222`; doc admits it at `api/app/tutor/pedagogy/continuation.py:229-231`). `overlap_tokens` is surface; `new_tokens` is content — same suffix, opposite units. *Rec:* rename settings to `continuation_new_content` etc. when touched; until then this glossary's usage rule applies.

3. **architecture.md constants that don't exist.** Docs claim `CONTINUATION_OVERLAP_TOKENS = 3` / `CONTINUATION_CONTENT_WORDS = 2` (`docs/architecture.md:193-194`); code has settings 2/2/4 (`api/app/settings.py:220-222`) and `_DEFAULT_*` at `api/app/tutor/pedagogy/continuation.py:24-26`. *Rec:* fix docs (2/2/4, overlap=surface 2, new=content 2 extendable to 4).

4. **`stage` union has dead members.** TS: `'ask'|'collect'|'confirm'| 'retell'|'followup'|'complete'` (`app/src/lib/api/types.ts:127`). Server only emits ask/collect/complete (`api/app/database_models.py:242`, `api/app/tutor/pedagogy/grading.py:835,867,1067`); `retell` is normalised away (`grading.py:922-923`). Yet the client still branches on dead `followup`: `app/src/lib/recitationWire.ts:198`, `app/src/lib/recitePresentation.ts:27` (+ test at `app/src/test/recitePresentation.test.ts:39`). *Rec:* shrink the union to ask/collect/complete and delete the followup branches; keep the authored `follow_up` *content field* (`grading.py:1158`), which is a different thing.

5. **nudge / assist / coach / correction for one spend.** All spend `ASSISTANCE_BUDGET=3` (`api/app/tutor/pedagogy/mastery.py:9-10`) via `emit_assistance` (`api/app/tutor/engine/assistance.py:3-5`), but prose rotates: mastery docstring says "silence/idle nudges and hints" (`mastery.py:3-4` — hints are gone), `nudge_budget` is a kept alias (`coaching.py:42-44`), pause spends record kind `pause` while graded spends record kind `coach` — both counted identically (`session_writer.py:85`), and trap-recast increments the same `coach_step` (`grading.py:971,1000`). *Rec:* document-only glossary rule — *assist* = the spend; *nudge* = pause/idle surface line; *coach* = observation kind/reason namespace; *correction* = graded in-place fix. Fix the mastery docstring's "hints".

6. **STOPWORDS vs _FILLER vs dangling_glue vs _STOP_FILLER.** Four "small words" sets: phrase-grading (`text_utils.py:17-40`), content words (`text_utils.py:44-117`, own comment says "Used only by content_words"), continuation glue (`en.py:38-98`, contains "which" at :91), stop-request filler (`coaching.py:307-343`). "which" is content for the grader, filler for `content_words`, glue for windows/slots. Comments never conflate them, but names invite it. *Rec:* rename `_FILLER` → `_NOT_CONTENT` and `_STOP_FILLER` → `_STOP_REQUEST_FILLER` next touch; document the "which" row (this file) meanwhile.

7. **`attempts` proxies `step` in one place only.** `decide` is step-keyed (prompt@0 → launch@1 → prompt@2+, `coaching.py:498-502`), but `remaining_message` has no step param: "attempts is its proxy" (`coaching.py:562-565`) — so attempts≥1 *always* launches, never re-prompts, while attempts increments every graded turn (`grading.py:925`) and step only on emitted assists (`assistance.py:115`). The pause ladder and graded ladder can disagree. *Rec:* pass `coach_step` into `remaining_message` (preferred) or document the divergence at both sites.

8. **"marks" / "epoch" overload.** WordMarks envelope (`word_marks.py:19-26`, `epoch="clip"`) vs tutor `child_epoch` (`assistance.py:56-64`) vs settle-readback's "settle" verb (`readback.py:28-34`). Also `marks_source` (`speech_assets.py:177`) vs `WordMarks.source` (`word_marks.py:66`) name the same provenance two ways. *Rec:* in prose always qualify: *clip epoch* / *speech epoch*; prefer `marks_source` in new code.

9. **"segment" ×4.** STT segment (`text_utils.py:313`), TTS speak segments (`tutor_processor.py:499-512`), recording segments (`tutor_processor.py:740-741`), sentence segments (asset compilation, `speech_assets.py:483-498`). *Rec:* qualify in comments (`stt_segment`/`tts_segment`/`recording_segment`); no renames needed.

10. **slice / span / clip for related audio.** `ContinuationSpan` = index range (`continuation.py:30-41`); a *slice* = PCM cut from it (`speech_assets.py:212-252`); the *clip* = whole stored line. But `word_alignment.Alignment.spans` (`word_alignment.py:46-49`) and `voice_readback.py:187-193` use "span" for a single `WordMark`, and `slice_wav` pads ±90/120 ms while `slice_pcm` pads 0 — same verb, different default air. *Rec:* document-only; rename the readback local `span` → `mark` next touch.

11. **frontier** — clearer than feared: `_Frontier.frontier` is just the furthest matched surface index (`continuation.py:45-54`), returned as `answer_position` (`:328-334`). Keep, but note slot matching says "anchors" for the same job (`slot_correction.py:281-296`) — two names for monotone alignment. *Rec:* document-only cross-reference (done here).

12. **landed** — one idiomatic straggler: "detector not landed yet" (`slot_turn.py:88`, landed=shipped) vs landed *points* everywhere else (`grading.py:779`, `session_writer.py:238`). Harmless; leave.

13. **Legacy hint/cue/followup vocabulary still live in text.** - `kind="hint"` loader: counted on reconnect, never written (`session_writer.py:82-85`) — correct legacy compat, keep. - "launch hint" = the new stall-ladder opening line, reusing the deleted hint concept (`coaching.py:478,499`). - `cue` field: stored by seed (`seed.py:39-50`), written as `""` by ingestion (`ingestion.py:829`), "no longer compiled" (`coaching.py:587-588`) — yet `speech_assets.py:482` still says "A cue speaks the authored sentence…". *Rec:* deprecate `cue` in schema docs; fix the stale comment. - architecture.md still documents `hint_field`/`hint_mr` columns and a compiler-stored "hint" line (`docs/architecture.md:90,159,168,174,232`); code has only `prompt_field` (`profile.py:38`, grep: zero `hint_field` hits in `api/app`). *Rec:* update architecture.md; `hint_field` is retired. - Summary/report "follow-up" copy (`SessionReportPage.tsx:376-377`, `grading.py:1158` `follow_up`) is authored content, not the dead `followup` *stage* — keep the field, kill the stage (finding 4).

14. **"terminal" ×3.** Profile sentence char (`profile.py:39`, `en.py:37`), terminal *token* predicate (`continuation.py:170-172`), and terminal *rung* of the ladder (`terminal.py:1-8`, `coaching.py:458-474`). Also the task-listed name `terminal_punct` exists nowhere — the field is `terminal`. *Rec:* document-only; prefer "final rung" in new prose.

15. **Docs vs code on "tokens" (design sense).** `docs/design/DECISIONS.md` "token gate"/Lamp-&-Leaf tokens (`DECISIONS.md:64,83`) are CSS design tokens, unrelated to text tokens — worth one line for newcomers grepping "token" (this file, §Tokens, is the text-token sense).

Not verified / could not confirm: none of the file:line refs above are guessed — all were grep/read-checked at write time. Behavioural claims (e.g. stall-ladder order) reflect the uncommitted `coaching.py` edit, not HEAD `d5446f7` alone.
