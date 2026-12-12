# Matching and grading: every mechanism that decides what the tutor says or what credit a child gets

Scope: the voice tutor at HEAD `ca65d2e` (`fix(tutor): prompt once, then answer opening,
on off-track stalls`). This note was produced by reading the code and running the
deterministic functions on the worked examples in §11; nothing here is inferred from
tests alone. Citations are `path:line` relative to `api/app/` unless stated otherwise —
so `tutor/pedagogy/grading.py:170` means `api/app/tutor/pedagogy/grading.py:170`.
Where a line range is given it covers the whole function or block discussed.

The short version: **only chunk grading awards credit**, and it is the only matcher that
ever marks a point landed. Everything else — frontier continuation, slot correction,
recast selection, the stall ladder, the comparison LLM, read-back settlement — either
chooses a spoken line, spends (or refuses to spend) from one shared assistance budget,
or decides whether a transcript is even a turn. Those non-credit matchers use *different
vocabularies* from the grader and from each other (§1.5, §10), and two of them can speak
for an utterance that grading would have handled differently (§10, fault F1/F5).

Mechanism index (19 live, 1 dormant — §2.6, F6):

| # | Mechanism | Decides |
|---|---|---|
| M1 | `normalize`/`tokens`/`content_words`/`count_words` | what a "word" is everywhere |
| M2 | `STOPWORDS` phrase tokens + `_ordered_spans` | exact chunk credit core |
| M3 | `matched_labels` (+`accepts`, `implied_by`, comparison anchors) | credit |
| M4 | `assess_chunks` near/wrong states | credit-adjacent state (never credit) |
| M5 | Trap detection + `_strip_trap` | credit protection + correction line |
| M6 | Comparison deterministic anchors + LLM `check_comparison_mistake` | comparison credit (deterministic) / pause line (LLM) |
| M7 | Frontier DP + continuation window | spoken next-words line |
| M8 | `advances_answer`/`_pending_armed_text` | whether filler restarts the turn timer |
| M9 | Slot detector (`detect_slot_correction`) | spoken recast span for one dropped word |
| M10 | Slot triggers (VAD fast path, pause deadline, graded line) | when M9 may speak/spend |
| M11 | Recast builder (`build_recast`, `recast_chunk_message`) | spoken correction for near/wrong points |
| M12 | Stall ladder `decide`/`decide_with_terminal` | spoken prompt/opening/practice line |
| M13 | `is_explicit_help` / `is_stop_request` / `is_next_request` | help→practice, stop→end, next→close-as-practice (F3) |
| M14 | `find_repetition` | ladder reason + slot suppression |
| M15 | Echo guard, barge-in set, `_belongs_to_graded_turn`, `same_turn_text` | whether transcript is a turn at all |
| M16 | Assistance budget + buffer fingerprint + `_said_lines` | spend accounting; double-speak prevention |
| M17 | Read-back settlement (`settle_readback`) | practice marking; never credit |
| M18 | `live_heard` partial chips | screen display only |
| M19 | `merge_transcript`/`append_segment` | transcript assembly before any matcher sees it |
| — | `coverage.check_coverage` | **dormant**: no production caller (§2.6); `semantic_landed` param removed (F6) |

---

## 1. Text primitives and the five "small word" vocabularies

### 1.1 `normalize`, `tokens`, `content_words`, `count_words`

- **What it decides:** the token alphabet every other matcher compares. `normalize`
  (`tutor/text_utils.py:132-138`) applies `unicodedata.normalize("NFKC", …).casefold()`,
  rewrites `"co 2"→"co2"` and `"o 2"→"o2"` (`tutor/text_utils.py:134`), replaces every
  non-word character with a space, and collapses whitespace. A "word character" is a
  letter, mark, or number category (`tutor/text_utils.py:120-129`) — combining marks are
  kept so Indic matras/viramas survive (the comment at `tutor/text_utils.py:123-125`
  names the failure this prevents), and ZWNJ/ZWJ (`\u200c`/`\u200d`) count as spaces
  (`tutor/text_utils.py:127`). Punctuation is dropped, so `normalize("CO 2 and O 2!")`
  is `"co2 and o2"` (verified by running it).
- `tokens(text)` is `normalize(text).split()` (`tutor/text_utils.py:141-142`).
- `content_words(text)` drops tokens in `_FILLER` and tokens of length ≤ 1
  (`tutor/text_utils.py:145-147`). This is the frontier's and slot detector's notion of
  "word that counts"; it is **not** the grader's (see §1.5).
- `count_words(text)` is deliberately dumber: `len(text.split())` on the raw string
  (`tutor/text_utils.py:274-275`). The pause gate (`tutor/engine/tutor_processor.py:998`)
  and the slot detector's minimum (`tutor/pedagogy/slot_correction.py:423`) use this raw
  count, so `"I am still thinking"` (4 raw words) passes a gate that the content count
  (2: `still`, `thinking`) would fail. `coaching.is_too_short` (`tutor/pedagogy/coaching.py:266-268`,
  content words < 3) exists but is never called in `app/` — see fault F2.

### 1.2 `STOPWORDS` vs `_FILLER`

- `STOPWORDS` (21 words: `a an and are as at be by for from in is it of on or that the
  their them to with`) is the grader's drop-list, with an explicit warning that growing
  it loosens what counts as landed (`tutor/text_utils.py:15-17`, set at
  `tutor/text_utils.py:17-40`).
- `_FILLER = STOPWORDS | {…}` adds 68 words: pronouns, auxiliaries, wh-words
  (`which/where/when/what/who/why/how`), discourse markers, disfluencies
  (`uh um erm hmm mm ah eh oh`), and five Devanagari fillers (`मतलब अरे अं उम हं`)
  (`tutor/text_utils.py:42-117`). Its stated job is only `content_words` — "did the
  child say enough for this to be a stall rather than a cough?"
  (`tutor/text_utils.py:42-43`). Every `STOPWORDS` word is also a filler
  (`STOPWORDS - _FILLER` is empty, verified), so the grader's drop-list is a strict
  subset of the frontier's.

### 1.3 `same_word` / `_word_variants` — inflection only, never synonyms

- `same_word(a, b)` is exact equality or a non-empty intersection of variant sets
  (`tutor/text_utils.py:263-271`). `_word_variants` (`tutor/text_utils.py:223-260`)
  adds an irregular-lemma map (`leaves→leaf`, `used→use`, … `tutor/text_utils.py:153-220`)
  and suffix rules for `ies/ied/es/s/ed/ing/e` with doubled-consonant handling.
- The early return is load-bearing: `if len(word) < 3 or not word.isascii() or not
  word.isalpha(): return {word}` (`tutor/text_utils.py:237-238`). Non-ASCII tokens
  (all Devanagari) and non-alpha tokens (`co2`, `o2`) therefore match **only exactly**
  — no inflection recovery in Hindi/Marathi, ever. Verified: `same_word("leaves","leaf")`
  is true, `same_word("near","attached")` and `same_word("khaana","food")` are false.
- Consequence filed for §10: cross-language credit can *only* come from authored
  `accepts` (§2.2); no token matcher bridges scripts.

### 1.4 Transcript assembly (M19) — runs before every matcher

- `merge_transcript(committed, interim)` (`tutor/text_utils.py:286-310`): if the live
  partial starts with the committed text, the partial wins; if the partial is contained
  in (or ends) the committed text, committed wins; otherwise space-join. This is how
  `_pending_stt` + `_last_interim` become the `heard` string at every deadline
  (e.g. `tutor/engine/tutor_processor.py:959`, `:1055`, `:1803`).
- `append_segment(committed, segment, min_overlap=2)` (`tutor/text_utils.py:313-342`):
  finds the longest suffix/prefix overlap under `same_word` per token and trims it when
  ≥ 2 words; a segment already contained in the committed text is dropped. Used when a
  provider final arrives (`tutor/engine/tutor_processor.py:2047`). A one-word overlap
  is explicitly *not* trimmed ("a repeated 'and' is real speech",
  `tutor/text_utils.py:318-320`).

### 1.5 Language profiles: `dangling_glue`, `conjunction`, `terminal`

Each profile is frozen data (`tutor/language/profile.py:16-45`); `profile_for` falls
back to English (`tutor/language/registry.py:25-27`).

- `dangling_glue`: words a continuation window must not end on
  (`tutor/language/profile.py:42-44`). English: 57 words incl. `which`, `their`, `this`,
  `these/those`, `than`, but **not** `it`, `them`, `where`, `when`, `what`, `own`
  (`tutor/language/en.py:38-98`). Hindi/Marathi: Devanagari postpositions/auxiliaries
  (`tutor/language/hi.py:35-68`, `tutor/language/mr.py:35-68`). Hinglish: Roman Hindi
  glue plus an English subset — at HEAD it **does** include `into its may might must
  over shall should through` (verified against `profile_for("hinglish").dangling_glue`)
  (`tutor/language/hinglish.py:36-126`).
- `conjunction`: `and` (en), `और` (hi), `आणि` (mr), `aur` (hinglish)
  (`tutor/language/profile.py:41`; `tutor/language/hi.py:34`; `tutor/language/mr.py:34`;
  `tutor/language/hinglish.py:35`). Used only by the continuation window's
  extension rule (§3) and by `natural_list` (`tutor/text_utils.py:345-354`).
- `terminal`: `.` (en/hinglish), `।` (hi/mr) (`tutor/language/en.py:37`,
  `tutor/language/hi.py:33`, `tutor/language/mr.py:33`, `tutor/language/hinglish.py:34`).
  Used for recast sentence stops (`tutor/pedagogy/recast.py:232-241`) and display copy.
  Note the continuation/slot sentence guards use their own hard-coded punctuation set
  `(".", "।", "!", "?")` (`tutor/pedagogy/continuation.py:163`), not `profile.terminal`.

### 1.6 Slot stopwords

`slot_stopwords_for(language)` = `profile.dangling_glue ∪ STOPWORDS`, plus — for
Latin-script (non-Indic) profiles only — `_EN_SLOT_EXTRAS = {"own", "them", "when",
"where"}` (`tutor/pedagogy/slot_correction.py:28-50`). The comment states the intent
for `own`: dropping it "has not lost a required word"
(`tutor/pedagogy/slot_correction.py:29-31`). With no language argument, Devanagari text
detected by regex gets Hindi∪Marathi glue, Latin text gets English
(`tutor/pedagogy/slot_correction.py:53-66`). A fresh set is built per call; `STOPWORDS`
itself is never mutated (pinned by `api/tests/test_slot_correction.py:213-227`).

### 1.7 The contested words — one table, five answers

Classification of the words the brief names (plus neighbours), verified by running the
sets. `STOP` = in `STOPWORDS` (grader drops); `FILLER` = dropped by `content_words`
(frontier/slot anchors); `GLUE` = en `dangling_glue`; `SLOT` = en slot stops;
`RECAST-stop` = `recast._stop` (`STOPWORDS` or len ≤ 1, `tutor/pedagogy/recast.py:73-74`).

| word | STOP | FILLER | GLUE-en | SLOT-en | Recast-stop | Other sets |
|---|---|---|---|---|---|---|
| `which` | ✗ | ✓ | ✓ | ✓ | ✗ | — |
| `where` | ✗ | ✓ | ✗ | ✓ | ✗ | slot extra |
| `when` | ✗ | ✓ | ✗ | ✓ | ✗ | slot extra |
| `what` | ✗ | ✓ | ✗ | ✗ | ✗ | filler only |
| `in` | ✓ | ✓ | ✓ | ✓ | ✓ | the only unanimous one |
| `their` | ✓ | ✓ | ✓ | ✓ | ✓ | recast `_POSSESSIVES` (`recast.py:25`) |
| `own` | ✗ | ✗ | ✗ | ✓ | ✗ | **content everywhere except slot** |
| `them` | ✓ | ✓ | ✗ | ✓ | ✓ | slot extra (redundant via STOP) |
| `this/these/those` | ✗ | ✓ | ✓ | ✓ | ✗ | grader tokens, frontier filler |
| `not` / `no` | ✗ | ✓ | ✗ | ✗ | ✗ | `_NEGATORS` (grading.py:29-43) |
| `still` | ✗ | ✗ | ✗ | ✗ | ✗ | content everywhere |
| `into its over through been being may might must shall should` | ✗ | ✗ | ✓ | ✓ | ✗ | **content for grader+frontier, glue for slot/window** |
| `it` | ✓ | ✓ | ✗ | ✓ | ✓ | slot-stop but **not** glue-en |
| `than` | ✗ | ✓ | ✓ | ✓ | ✗ | grader token, frontier filler |

Traced consequences are in §10.2.3 and §11; the sharpest: `which/where` are
grader-required-if-labelled but frontier-invisible and slot-impossible; `own` is
grader-required but slot-impossible; `not` is frontier-blind but grader-invalidating
and slot-blocking.

---

## 2. Chunk grading — the only credit mechanism (`tutor/pedagogy/grading.py`)

Authored shape: each point is a chunk dict `{label, spoken?, accepts?, implied_by?,
group?, side?, pair?}` (`api/app/seed.py:35-55` builds these). `label` is the grader
key; `spoken` is the short phrase the tutor itself says; `accepts` are authored
alternative wordings (including Hinglish aliases, e.g.
`api/app/seed.py:77-103`).

### 2.1 Ordered subsequence matching and negation

- `_phrase_tokens(phrase)` keeps normalized tokens not in `STOPWORDS` with len > 1, in
  order (`tutor/pedagogy/grading.py:170-174`). Note this is **not** `content_words`:
  `which/where/what/this/not/no/own/into…` all survive as required phrase tokens (§1.7).
- `_ordered_spans(normalized_text, phrase)` (`tutor/pedagogy/grading.py:177-212`) finds
  every span where the phrase's content tokens occur **in order** (`same_word` per
  token), allowing arbitrary other tokens between them (greedy earliest match per
  token, `tutor/pedagogy/grading.py:191-201`). A span is invalidated if any negator
  (`_NEGATORS`, `tutor/pedagogy/grading.py:29-43`) appears in the 4 tokens before the
  span or in any interior gap, unless that negator is itself a phrase token
  (`tutor/pedagogy/grading.py:204-210`). Gaps may otherwise contain any content words —
  this is a subsequence test, not a substring test, and not a bag test.
- `phrase_present(text, phrase)` (`tutor/pedagogy/grading.py:231-243`) wraps the above
  plus the `_extra_negation` re-check (`tutor/pedagogy/grading.py:224-228`). Verified:
  reversed-within-chunk (`"plants food make own"` for `"plants make their own food"`)
  is `False`.
- **Where it runs:** inside `matched_labels` (credit), `_strip_trap` (M5), and the
  comparison fuzzy lane (§2.5). It never speaks by itself.

### 2.2 `matched_labels` — credit lanes, in order

`tutor/pedagogy/grading.py:399-467`. For non-comparison chunks:

1. **Canonical lane:** `_ordered_spans` for `label` then `spoken`
   (`tutor/pedagogy/grading.py:432-441`). Any hit credits the label.
2. **Accepts lane:** `_ordered_spans` for each `accepts` entry
   (`tutor/pedagogy/grading.py:442-447`), collected as hits, then a suppression pass:
   a **≤1-token** accepts hit contained inside another label's canonical span is
   discarded (`tutor/pedagogy/grading.py:448-461`) — "food" inside "make their own
   food" credits the food-making point, not the glucose point. Longer aliases
   credit normally wherever they occur.
3. Result is reordered to authored chunk order (`tutor/pedagogy/grading.py:462-467`).

Deliberate consequence: cross-point order is free. Each point is tested independently,
so a fully reversed recitation credits every point (§11.vii). Within a point, order is
strict.

`implied_by` is **not** in `matched_labels`; it is a closure in `assess_chunks` (§2.3):
a chunk whose `implied_by` labels are all `correct` becomes `correct`
(`tutor/pedagogy/grading.py:697-704`, iterated to a fixed point at `:688-704`). Seed
example: "gas exchange" implied by the two gas directions
(`api/app/seed.py:39-42`).

### 2.3 `assess_chunks` — correct / near / wrong / missing

`tutor/pedagogy/grading.py:669-721`, four passes in fixed order:

1. **Correct:** `matched_labels` exact hits + `implied_by` closure (above). A label
   already `correct` in `prior_states` is seeded correct and stays correct
   (`tutor/pedagogy/grading.py:678-684`).
2. **Wrong:** `_chunk_is_wrong` (`tutor/pedagogy/grading.py:591-614`) — either
   `_negated_chunk` (phrase present in order but an extra negator sits before it
   (3-token window) or in a gap, `tutor/pedagogy/grading.py:548-588`, requiring a
   ≥2-token phrase) or a comparison point stated under the wrong group heading
   (exact-phrase positions only, §2.5).
3. **Near:** `_chunk_near` (`tutor/pedagogy/grading.py:542-545`) via `_near_score`
   (`tutor/pedagogy/grading.py:498-522`): best word-level **Dice coefficient over a
   sliding window** of `_phrase_tokens`, windows sized from `len(expected)-2` to
   `len(expected)+2` (min size `NEAR_MIN_CONTENT-1 = 2`), requiring LCS ≥ 2 shared
   words, Dice ≥ `NEAR_RATIO = 0.4` (`tutor/pedagogy/grading.py:48-53`), and set
   overlap ≥ `NEAR_OVERLAP = 0.5`. Short points (< 3 content tokens, e.g. "uses
   water") can never be near — design intent stated at
   `tutor/pedagogy/grading.py:45-47`. Near **never credits** (`:501-503`); it only
   routes to a recast (§5) and holds the turn in `collect`.
4. Everything else stays `missing`.

Verified boundary: `"objects which glow and produce light"` scores 0.444 against the
full label `"objects that give out light"` (near — this is the pinned test at
`api/tests/test_grading.py:171-196`), but **0.0** against the short label
`"give out light"` (only `light` shared; LCS < 2). The `NEAR_RATIO` comment's example
(`tutor/pedagogy/grading.py:50-51`) is only true for the long label form.

Assisted downgrade lives in `evaluate_answer`, not `assess_chunks`
(`tutor/pedagogy/grading.py:950-957`): when `coach_step > 0`, a newly-`correct` label
is relabelled `assisted`. On full coverage within budget the assisted labels are
upgraded back to `correct` in the persisted states
(`tutor/pedagogy/grading.py:1023-1031`); at/over budget the turn goes to practice and
only pre-assist `correct` labels keep credit (`tutor/pedagogy/grading.py:1010-1022`).
`build_summary` excludes `assisted`/`practiced` from independent strengths
(`tutor/pedagogy/grading.py:1131-1133`) — which only bites on paths where the
`assisted` marker survives to persistence (the capped/practice paths).

### 2.4 Traps — strict-order detection, strip-before-grade

- `find_trap(traps, text)` (`tutor/pedagogy/grading.py:731-742`) fires when the trap's
  `wrong_claim` **or any `accepts` alias** matches under `_trap_phrase_present`
  (`tutor/pedagogy/grading.py:745-772`): verbatim substring, else phrase tokens
  (`STOPWORDS`-filtered, len ≥ 2) in order with **stopword-only gaps** — any content
  word in a gap, or any negator in a gap, breaks the match. Verified: `"plants get
  ready food from soil"` does **not** fire (content word `ready` in gap), while
  `"plants get their food from the soil"` does. This is strictly tighter than chunk
  matching (§2.1), whose gaps may hold arbitrary content.
- `_strip_trap(text, trap)` (`tutor/pedagogy/grading.py:617-633`) removes the tightest
  `_ordered_spans` occurrence of the wrong claim/aliases from the normalized text, so
  trap words cannot credit other points. Verified end-to-end in §11.v: stripping
  `"Plants get their food from the soil and use sunlight"` leaves `"and use sunlight"`,
  and the `food` token no longer credits the glucose point.
- `trap_chunk` (`tutor/pedagogy/grading.py:636-666`) picks the authored chunk whose
  phrase tokens overlap the trap text most (≥ 0.5), for the red `wrong` state.
- **Where it runs:** only inside `evaluate_answer`
  (`tutor/pedagogy/grading.py:947-972`) and as a suppressor in the slot detector
  (§4). The pause-deadline continuation has **no** trap check — fault F1.

### 2.5 Comparison questions — deterministic anchors + the one live LLM

Detection: `kind == "compare"` **or** any chunk with `side`/`group`
(`tutor/pedagogy/grading.py:107-117`). Credit is per-point with column discipline:

- `_comparison_chunk_matches` (`tutor/pedagogy/grading.py:361-396`): exact phrase
  positions are attributed to the nearest preceding group heading (else nearest
  following, `_nearest_group` `:295-303`); with no heading, an ambiguous point (≥ 0.75
  content overlap with an opposite-side twin, `_point_is_ambiguous` `:337-358`) does
  not credit. The fuzzy lane requires `phrase_present` **and** that every heading
  named in the utterance is this point's group (`:391-396`).
- Wrong-side statement → `wrong` via `_chunk_is_wrong` (§2.3); a bare ambiguous point
  stated on the far side scores `near` for the twin (verified in §11 notes:
  `"Secondary industry employs many people"` → employs=`wrong`, uses=`near`).
- **LLM lane (pause only):** `check_comparison_mistake`
  (`tutor/pedagogy/comparison.py:136-218`) is the only LLM call reachable from the turn
  flow. Module contract: "never grades, advances or reveals"
  (`tutor/pedagogy/comparison.py:5-6`). It asks only *correct-vs-listen* (missing is
  not wrong, `:28-31`), gates on `llm_ready` + `semantic_grader_enabled`, ≥ 3 words,
  ≥ 2 labels (`:149-161`), caps the correction at 14 words, and rejects giveaways,
  questions, banned phrases and point-echoes (`:198-218`). Caller:
  `_check_comparison_pause` (`tutor/engine/tutor_processor.py:862-920`), timeout
  `min(0.9, semantic_grader_timeout_s)` (`tutor/engine/tutor_processor.py:880-883`,
  setting default 1.2 s at `api/app/settings.py:236`). Any failure/timeout → `None` →
  silence; the deterministic grade still runs later. Precedence is §9(f).

### 2.6 The dead semantic lane — resolved (F6)

- `semantic_landed` is **removed**: `evaluate_answer` no longer accepts it
  (`tutor/pedagogy/grading.py:914-927` now ends `correction_tries`, `force_practice`),
  and the inertness-pin tests that passed it are deleted. There is no semantic
  credit path to wire accidentally.
- `coverage.check_coverage` (`tutor/pedagogy/coverage.py:125-168`) is
  **dormant-definitive**: the module docstring now says so, it has **no
  production caller** (only `api/tests/`), and it must not be wired into
  grading without a live evaluation against the deterministic matcher first.
  The settings comment says the same: "The recitation grader does not credit a
  point through the model" (`api/app/settings.py:231-234`).

---

## 3. Frontier and continuation — "where is the child in the answer?" (`tutor/pedagogy/continuation.py`)

- **What it decides:** only a spoken line (the next few authored words) and, via
  `answer_position`, whether new speech moved forward. It never writes credit:
  `_run_pause_nudge_body` folds `matched_labels` into a *local* landed list for its
  missing-check (`tutor/engine/tutor_processor.py:960-964`) but persists nothing; the
  grade later recomputes from scratch.
- `_frontier(expected, heard)` (`tutor/pedagogy/continuation.py:89-144`) is a DP over
  content-word positions (`content_words` on both sides, so `_FILLER` words — incl.
  `which/where/not/their` — are invisible; §1.7). Rules between consecutive matches:
  at most **1 expected content word skipped** and at most **1 heard content word
  substituted** (`tutor/pedagogy/continuation.py:92-95`, loops at `:120-121`).
  A chain needs ≥ 2 matches (`_MIN_MATCHED_CONTENT_WORDS`, `:27`, `:140`). The child
  need not start at the answer's opening (`:95`). Ranking: furthest frontier, then
  most matches, then least expected gap, then latest heard end, then least heard gap
  (`_rank`, `:57-67`). Verified: `"green houses use sunlight"` still frontiers to
  `sunlight` (1 substitution tolerated; pinned at
  `api/tests/test_continuation_windows.py:94-99`), while `"Photosynthesis oxygen"`
  (a jump of many expected words) returns `None` (`api/tests/test_continuation_windows.py:125-126`).
- `continuation_span` (`tutor/pedagogy/continuation.py:268-325`): span starts
  `overlap_tokens-1` surface tokens before the frontier (default overlap 2,
  `tutor/pedagogy/continuation.py:24` — overlap tokens are **surface** tokens, glue
  included), then speaks `new_tokens` new **content** tokens with their glue
  (default 2, max 4; settings `api/app/settings.py:220-222`). The v2 window-end rule
  (`_window_end`, `tutor/pedagogy/continuation.py:218-265`) extends past the default
  while the last token is dangling glue (`profile.dangling_glue`), or the next token
  closes the clause (comma/terminal), or the token after next is the profile
  conjunction; it stops at a comma or sentence end inside the window, and returns
  `None` if the window would consume every remaining token or still ends on glue at
  the cap. Sentence guard: the span never echoes across a sentence boundary and
  stops at the first sentence end strictly inside (`:298-319`). A span equal to the
  whole answer is refused (`:321-324`).
- `expected_continuation` (`tutor/pedagogy/continuation.py:366-384`) is the text-only
  wrapper used by the ladder (§6). `starts_answer` (`:357-363`, first two content
  words match) is exported but has no caller in `app/`.
- **Negation blindness (load-bearing for F1):** the frontier sees `content_words`,
  and `not/no` are `_FILLER` (§1.7), so `"Plants do not use sunlight"` frontiers to
  `sunlight` exactly like the affirmative (verified, §11.v/notes). The frontier also
  has no trap or help check. Every caller that speaks its output before grading
  inherits that blindness unless it guards (§9a vs §9b).
- `advances_answer` (M8, `tutor/pedagogy/continuation.py:337-354`): true iff
  `answer_position` strictly increases. The turn timer consults it through
  `_transcript_advanced`/`_pending_armed_text`
  (`tutor/engine/tutor_processor.py:1790-1800`, `:1802-1820`, `:1855-1870`): a final
  or interim that only adds fillers/repeats does **not** restart the 2 s deadline,
  and the deadline itself re-checks (`:1911-1912`). Verified:
  `advances_answer(q, "Photosynthesis is the process", "…, uh, in which")` is `False`;
  adding `green plants` is `True`.

---

## 4. Slot correction — one dropped word in an otherwise faithful recitation (`tutor/pedagogy/slot_correction.py`)

- **What it decides:** one spoken line (a slice of the model answer around the gap)
  and one assistance spend. It never marks anything landed: the detector is pure
  (`detect_slot_correction` returns a `SlotCorrection` or `None`,
  `tutor/pedagogy/slot_correction.py:409-440`), and persistence is a coach observation
  with reason `slot_correction` (`tutor/engine/slot_turn.py:170-175`).
- **The bag.** `derive_required_words(answer, key_points, language)`
  (`tutor/pedagogy/slot_correction.py:100-142`): multi-word key points occurring
  verbatim become single bag entries (longest first, tokens covered once); every other
  token joins iff it is `_is_content` (content word **or digit-bearing**, `:69-75`) and
  not a slot stop (§1.6). First-occurrence order; no cap. `merge_required_words`
  (`:145-176`, ingestion-time) unions derivation with suggested phrases that occur
  verbatim and contain no slot stop, capped at 15. `required_words_for`
  (`:179-190`): stored `question.required_words` wins when a non-empty list; else
  derive from `model_answer`. Verified Q1 bag (en): `[photosynthesis, process, green,
  plants, use, sunlight, "carbon dioxide", water, make, food, glucose, release,
  oxygen]` — `which/their/own/the/is` excluded, as pinned at
  `api/tests/test_slot_correction.py:189-195`. Note the bag is derived from the
  **surface answer**, never from chunk `accepts`: Hinglish aliases are not bag entries
  and not anchorable (§10).
- **Anchors.** `_anchors` (`tutor/pedagogy/slot_correction.py:281-296`): greedy
  monotone scan — each expected content token takes the earliest `same_word` heard
  token at/after the cursor. Bag occurrences per sentence are unitised longest-first
  (`_slot_units`, `:246-278`).
- **Firing rule** (`_first_firing_gap`, `:349-397`), for consecutive anchors in the
  **same sentence**: exactly one slot unit strictly between them (`:365-372`); **zero**
  substituted content words in the expected gap outside the slot (`:374-378`) and in
  the heard gap (`:379-381`); no negator in the heard gap (`:382-383`) or in the two
  heard tokens before the after-anchor (`:384-385`); ≥ 2 anchors before the slot in
  the sentence (`:387-388`); ≥ 1 anchor after it (`:389-390`); slot absent from the
  whole heard buffer (`_present_in_heard`, `:391-392`, `:299-304`). Entry guards
  (`detect_slot_correction`, `:417-426`): non-empty heard, not comparison, not
  explicit help, **no trap present**, raw word count ≥ `max(3, pause_nudge_min_words)`,
  and not a repetition of the previous turn (`find_repetition`, §6).
- **Recast span** (`_recast_span`, `:312-346`): starts at the previous anchor (pulled
  one token earlier if that token ends on profile glue), ends just past the next
  content word after the after-anchor, hard-capped at 7 surface tokens
  (`_MAX_SPAN_TOKENS`, `:36`) without ever cutting the after-anchor. The line *is* the
  span text (`SlotCorrection.line`, `:396`). Verified literals:
  missing `green` → `(2, 9, "the process in which green plants use")`
  (`api/tests/test_slot_correction.py:59-76`); missing `"carbon dioxide"` →
  `(9, 16, "sunlight, carbon dioxide and water to make")` (`:79-95`).
- **Tolerance contrast (for §10):** frontier allows ≤1 substitution between matches;
  slot allows **0**. `"…tall plants…"` for `green`: frontier continues, slot silent
  (pinned `api/tests/test_slot_correction.py:117-124`), grading unaffected (no chunk
  requires `green`).
- **Call sites (M10):** (i) VAD-stop fast path, 0.35 s after speech ends
  (`tutor/engine/slot_turn.py:337-355`, scheduled at
  `tutor/engine/tutor_processor.py:2169`); gates at `tutor/engine/slot_turn.py:206-227`
  (epoch + snapshot unchanged, budget-used ≤ `slot_correction_max_budget_used`
  (default 1, `api/app/settings.py:229`)), single-fire per `(question, bag_token)`
  (`tutor/engine/slot_turn.py:94-102`, `:296-298`). (ii) Pause deadline, before the
  continuation (`tutor/engine/tutor_processor.py:987-988`). (iii) Graded line, after
  grading, only when the result has no trap / no pending label / reason ≠
  `correct_in_place` (`tutor/engine/graded_line.py:114-126`). All three spend through
  `emit_assistance` (§7) and obey `slot_correction_enabled` (default on,
  `api/app/settings.py:226-229`); shadow mode logs instead of speaking
  (`tutor/engine/slot_turn.py:299-303`).

---

## 5. Recast path — correcting one near/wrong point in place (`tutor/pedagogy/recast.py`)

- **What it decides:** the spoken line for a `near`/`wrong` point. Selection is
  `evaluate_answer`'s: first near/wrong label in authored order with tries <
  `MAX_CORRECTION_ASKS = 3` (`tutor/pedagogy/grading.py:58`, `:976-1003`). Tries are
  incremented when the same pending label repeats, else initialised to 1; at 3 the
  point is forced `wrong` and the turn falls through to practice/advance handling
  (`:984-1005`). Trap asks share the same per-label counter (trap key = the trap's
  chunk label when found, `:963-964`).
- `_divergence` (`tutor/pedagogy/recast.py:84-120`) walks expected tokens in order;
  stopwords (`_stop` = `STOPWORDS` ∪ len ≤ 1, `:73-74`) are skipped opportunistically
  (consumed if found, ignored if absent), but the first missing **content** token is
  the divergence. Two details matter: the walk-back over `_POSSESSIVES`
  (`their/its/his/her/our/your/my`, `:22-25`) pulls a possessive into the correction
  start (`:108-113`) — this is why `their`, dropped by every other matcher, reappears
  in recasts; and `stopped` (child ran out of words) restarts the correction after
  the last matched token so unsaid glue survives (`:114-116`).
- `build_recast` (`tutor/pedagogy/recast.py:244-314`): if the child recited the point
  from its start and stopped (`_prefix_end`, `:123-141`), echo the stopping word and
  continue (whole point echoed when ≤ 6 tokens, `:262-277`); else overlap = last ≤ 3
  matched words before divergence (`_overlap`, `:144-211`, with conjunction-trimming
  `:182-191` and bad-start subject pull-back `:197-210`), correction = next
  `nudge_words` (default 3) content words with glue (`_correction`, `:214-229`).
  `None` (no clean anchor) → caller models the full point.
- `coaching.recast_chunk_message` (`tutor/pedagogy/coaching.py:605-653`): Indic short
  points (hi/mr, ≤ 6 words) always speak whole (no safe partial echo); retries lengthen
  the nudge by `RETRY_NUDGE_STEP = 2` (`tutor/pedagogy/recast.py:20`,
  `build_recast` call at `coaching.py:640-646`), then fall back to the full point so
  the repeated-line guard never answers with silence (`coaching.py:651-653`).
  Boundary verified in the test-suite: `"glow and produce light"` for
  `"objects that give out light"` recasts to `"Objects give out light."`
  (`api/tests/test_grading.py:183-185`) — full-point form, because the divergence is
  at the first content word after the shared subject and there is no safe partial.
- **Vocabulary note:** `_stop` uses `STOPWORDS` only, so `which/where/not/own` are
  *content* for divergence purposes (§1.7) — the recast may diverge at a word the
  frontier ignores and the slot never requires.

---

## 6. The stall ladder and the coaching text matchers (`tutor/pedagogy/coaching.py`)

- `decide` (`tutor/pedagogy/coaching.py:505-544`): no missing → empty/"complete";
  explicit-help reason → terminal; `step >= ASSISTANCE_BUDGET` (3,
  `tutor/pedagogy/mastery.py:10`) → terminal full answer (`advance=True`, no assist
  spent); else if `heard` given and not repeated, try `expected_continuation` (the
  frontier line, §3) and spend `step+1`; else the stall line — prompt, except step 1
  which gives the answer's opening words (`_answer_start_line` `:477-495`,
  `_stall_line` `:498-502`). `decide_with_terminal`
  (`tutor/pedagogy/terminal.py:22-44`) wraps this: if the decision text *is* the whole
  model answer (single-sentence answers), no label is already `wrong`, and the turn
  is not a repetition, it upgrades to `advance` practice. `remaining_message`
  (`coaching.py:547-565`) is the same ladder without a step (attempts as proxy) for
  pause callers.
- `is_explicit_help` (`tutor/pedagogy/coaching.py:271-281`): first-person help phrases
  match anywhere (regex word-boundary list `:67-135`); bare forms (`forgot`, `pata
  nahi`, `माहित नाही`, … `:141-209`) match only as the *whole turn* modulo discourse
  particles (`:216-242`) — so `"she forgot the keys"` is graded as content (verified),
  while `"forgot"` alone fires. In the turn flow it is checked **first** inside
  `evaluate_answer` (`tutor/pedagogy/grading.py:932-945` → practice plan), never as a
  pre-grade intercept in the engine.
- `is_stop_request` (`tutor/pedagogy/coaching.py:346-351`): a `_STOP_VERBS` token
  (`stop/end/finish/quit/exit/bye/band/rok/bas/रोको/बंद/थांब…` `:286-306`) **and**
  every token in verbs ∪ `_STOP_FILLER` (`:307-343`). `"plants stop growing"` is
  correctly not a stop (verified). Checked in the engine before grading
  (`tutor/engine/tutor_processor.py:1204-1208`, plus reveal/readback variants
  `:1144`, `:1154`).
- `is_next_request` (`tutor/pedagogy/coaching.py:379-390`): ≤ 6 words, optional filler
  prefix, then a next-marker (`next/skip/agla/पुढचा…` `:371`) or fixed phrases.
  **Only consulted in reveal/readback modes, where it is ignored**
  (`tutor/engine/tutor_processor.py:1148-1149`, `:1173-1177`). In normal collect mode
  `"next question"` is graded as a (missing) answer attempt — verified against
  `evaluate_answer`. Fault F3.
- `find_repetition` (`tutor/pedagogy/coaching.py:403-428`): adjacent duplicate token
  (named, or `"that"` if a stopword), any content term ≥ 3× in the last 25 content
  words, or ≥ 0.8 Jaccard overlap with the previous turn's content set (both ≥ 4
  words). Used to (a) force the ladder's repeated reason and suppress the frontier
  line in `decide` when nothing newly landed (`tutor/pedagogy/grading.py:1047-1048`),
  and (b) suppress slot correction (`tutor/pedagogy/slot_correction.py:425-426`).
- `silence_may_advance(attempts)` (`coaching.py:393-400`): idle practice may only
  close a question the child has actually attempted.

---

## 7. Engine spend/turn guards — who may speak, who may spend (`tutor/engine/`)

- **Shared budget (M16).** `assistance.emit_assistance`
  (`tutor/engine/assistance.py:92-122`) is the single spend gate: under one lock, if
  spent (≥ 3 per question) nothing plays; the count moves **only after successful
  playback**; the buffer fingerprint and the record callback run only then. Every
  spoken assist — pause continuation, slot (all sites), graded line, idle line,
  comparison correction — goes through it. Terminal practice/success reveals and
  uncounted verdict lines bypass it (§9b). Counts reload from observations of kind
  `coach/pause/hint` (`tutor/session/session_writer.py:72-87`).
- **Buffer fingerprint.** On a successful emit with `fingerprint_text`, stores
  `(normalize(text), question_id, child_epoch)` (`assistance.py:67-69`). Epoch bumps
  on genuine new speech: VAD start (non-echo,
  `tutor/engine/tutor_processor.py:2136-2139`) and typed/browser turns (`:1209-1211`).
  `is_unchanged_buffer` (`assistance.py:76-89`) then makes the pause deadline and
  `handle_student_text` refuse to re-grade/re-nudge the identical buffer in the same
  epoch (`tutor/engine/tutor_processor.py:970-976`, `:1213-1216`). Cleared per
  question (`:850-854`).
- **Repeated lines.** `speak(echo_reference=False)` refuses a line already in
  `_said_lines` unless `repeatable=True` (`tutor/engine/tutor_processor.py:464-470`);
  decision lines and idle lines pass `repeatable=True` deliberately
  (`tutor/engine/graded_line.py:70`, `tutor/engine/tutor_processor.py:1740-1742`).
- **Same-turn dedup.** `same_turn_text` (`tutor/engine/tutor_processor.py:105-133`):
  exact normalized equality, or the shorter token sequence contained in the longer,
  or token-set overlap ≥ 0.85. Single-word turns only match exactly. Applied within
  8 s of the last grade (`:1222-1232`, buffers cleared on drop) and to stale
  confirmation leftovers (`:1895-1901`); the grade-epoch check (`:1886-1905`) stops a
  pre-grade-armed confirmation timer from grading a leftover fragment.
- **Echo guard.** `_is_echo` (`tutor/engine/tutor_processor.py:763-790`): only inside
  the echo window (speaking or < `echo_guard_ms` = 1500 ms after stop,
  `api/app/settings.py:239`; `:757-761`) and only *contiguous* evidence — exact
  equality, heard ⊆ tutor line, or a ≥3-token prefix/suffix of the tutor line.
  Bag overlap is explicitly rejected (answers share the tutor's vocabulary). Coaching
  lines never become the echo reference (`:365-368`, `:461-462`), so a child repeating
  a continuation is heard as speech (intended scaffolding); read-back start clears the
  reference (`:1579`).
- **Barge-in.** One-word interims count only for `_BARGE_WORDS`
  (`wait stop no but actually hold listen hey please ruko bas nahi arre`,
  `tutor/engine/tutor_processor.py:89-103`) and only if the tutor is not saying that
  word (`:812-819`); otherwise ≥ 2 words (`:821-829`). `_barge_in_is_live` drops
  transcripts that started before Tara did (`:801-810`). `_queue_speech`'s speech
  epoch (`:500-510`) prevents queued line-parts from resuming after a barge-in.
- **`_belongs_to_graded_turn`** (`:792-799`): VAD start before the last grade → the
  final/interim belongs to the graded turn and is dropped from the *next* buffer
  (`:2017-2022`, `:2117-2118`).

---

## 8. Read-back settlement and live partials (`tutor/pedagogy/readback.py`)

- **What it decides:** practice marking only. `settle_readback`
  (`tutor/pedagogy/readback.py:28-54`) runs `matched_labels` (or exact-target /
  `answer_matches_question` shortcuts, `:44-46`) over the accumulated read-along text,
  but returns prior `landed`/`missing` **unchanged**, matches as `practiced`,
  `newly_landed=[]`, `complete=False` — always (`:48-53`, module contract `:3-5`).
  `mark_practiced` (`tutor/engine/tutor_processor.py:146-155`) writes `practiced`
  states without touching `correct`. The read-along accumulator itself is
  `merge_transcript` over finals (`:1189`), exempt from echo/barge guards by design
  (`:1991-1997`), and settlement happens only on client `readback_done`
  (`handle_readback_done`, `:1590-1657`) or the 20 s cap (`:1538-1565`).
- `live_heard` (`tutor/engine/tutor_processor.py:418-423`) sends `matched_labels` for
  the *partial* transcript on every partial event (`:2071-2076`, `:2097-2102`,
  `:2122-2127`) — display chips only; it neither speaks, spends, nor persists. Note it
  uses raw `matched_labels` (no `implied_by`, no assisted logic), so the chips can lag
  the final grade by an implied point.

---

## 9. Precedence chains as coded

### (a) Pause-deadline turn — `_run_pause_nudge_body` (`tutor/engine/tutor_processor.py:961-1029`, tail in `_schedule_pause_continuation` `:1031-1058`)

Timer: `_flush_pending_stt` at turn-silence 2.0 s + 0.5 s grace
(`api/app/settings.py:132,136`), reaching `_decide_pending` (`:1822-1853`) →
`_run_pause_nudge_body`. Steps, first match wins:

1. Finished/inactive/tutor-speaking/child-speaking, or no current question → `False`
   (caller grades) (`:945-954`).
2. `heard = merge_transcript(_pending_stt, _last_interim)`; local landed = stored ∪
   `matched_labels(heard)`; if nothing missing → `False` (grade closes it) (`:959-968`).
3. Unchanged buffer (fingerprint, §7) and budget not spent → arm idle, return `True`
   (retain buffer, speak nothing now) (`:970-976`).
4. Budget spent → `False` (grade → practice path) (`:977-981`). Note ordering: the
   spent check precedes both the comparison LLM and the slot, so at cap the turn is
   graded/practised, never nudged.
5. Comparison question → `_check_comparison_pause` (§9f), return `True` **either way**.
6. **F1 must-grade guard** — `_must_grade_at_pause` (`tutor_processor.py:140-145`,
   call at `:1009-1010`): `find_trap`, `has_negated_chunk` (`grading.py:593-597`), or
   `is_explicit_help` → `False` (grade now; the authored correction/recast speaks).
7. **F2 thinking-fragment retention** — `_is_thinking_fragment`
   (`tutor_processor.py:148-155`, call at `:1011-1014`): not stop/next/help,
   `is_too_short`, no `matched_labels`, `answer_position < 0` → fingerprint the
   buffer (`remember_assisted_buffer`), arm idle, return `True` (retain, speak
   nothing). Typed turns are exempt at the graded backstop (§9b).
8. Slot correction (source `pause_deadline`, §4 gates) → `True` if fired.
9. `continuation_span` → line; `None` → `False` (grade).
10. Line already in `_said_lines` → `False`.
11. `_schedule_pause_continuation` (`:1031-1058`): raw
    `count_words(heard) < pause_nudge_min_words` (3) → `False`; cooldown → `False`;
    speech resumed / lock held → `False`.
12. Else speak via `_speak_pause_nudge` → `_emit_pause_continuation` →
    `emit_assistance` (clip slice preferred, live speech fallback; rechecks spent,
    fingerprints the buffer). `True` = buffer retained for the eventual grade
    (`_decide_pending`).

Order: spent → comparison → F1 → F2 → slot → continuation. The trap/negation/help
gap that was fault F1 is closed by step 6 at this site (and by the graded twin, §9b).

### (b) Graded turn — `handle_student_text` → `evaluate_answer` → `speak_graded_line`

Engine gates (`tutor/engine/tutor_processor.py:1135-1337`), in order: inactive/empty
drop (`:1136-1140`); reveal-playback active → stop finalizes, next/other dropped
(`:1141-1152`); read-back mode → stop finalizes, next ignored, tutor-speaking dropped,
else accumulate + `readback.result` and return (`:1153-1197`); echo drop (`:1198-1200`);
normalize-empty drop; **stop → finalize** (`tutor_processor.py:1242-1246`); beside stop,
`force_practice = is_next_request(text)` is computed without returning (`:1247`, F3
§9e); **F2 graded backstop** — non-typed thinking fragments log, arm idle and return
before any epoch bump (`:1248-1253`; typed always grades); typed/browser epoch bump
(`:1254-1256`); unchanged-buffer → arm idle, return, unless `force_practice`
(`:1258-1265`); 8 s `same_turn_text` dedup → drop, unless `force_practice`
(`:1271-1282`); record graded text, `grade_epoch++`, cancel idle; under lock,
`_apply_student_turn(..., force_practice=force_practice)` grades & persists
(`:1298-1306` → `tutor/session/session_writer.py:194-263`); completion plan →
deliver reveal and **return before any graded line** (`:1362-1365`).

`speak_graded_line` (`tutor/engine/graded_line.py:85-144`): completion plan →
deliver (`:94-99`); terminal verdict without plan → speak uncounted (`:101-107`);
spent **or** (explicit help with no plan) → enter practice reveal (`:109-115`);
**F1 correction lane** — `correction = trap or pending_label or reason in
{correct_in_place, super_wrong}` (`:117-122`) → emit the decision line and return,
skipping both slot and continuation (`:123-126`); slot check iff not correction —
fired → return `True` (`:128-134`); continuation span (never for comparisons:
`_emit_continuation` returns `None` first, `graded_line.py:43-46`, F6) → emit and
return its result, **never** fall through to the decision line; else emit the
decision line (`repeatable=True`). If nothing was heard and the question is not
finished, arm idle (`tutor_processor.py:1367-1377`).

`evaluate_answer` internal order (`tutor/pedagogy/grading.py:914-1116`): attempts++;
**`force_practice` or explicit help → practice result** (`:941-954`; reason
`next_question` when forced, else `explicit_help` — F3, §9e); trap find + strip;
`assess_chunks` (`:949`); assisted relabel if `coach_step > 0` (`:950-957`); **trap
branch** — trap chunk forced `wrong`, tries++, ≤1 → authored correction line, collect
(`:959-972`); **pending near/wrong** — first label with tries < 3 → recast line,
reason `correct_in_place`, collect (`:984-1003`), else forced `wrong` (`:1004-1005`);
all covered → success (assisted upgraded, clean completion plan) if
`coach_step < 3`, else capped practice (`:1009-1031`); nothing unseen → practice
`correction_capped` (`:1033-1045`); else `decide_with_terminal` ladder with
`find_repetition` only when nothing newly landed (`:1047-1081`).

### (c) VAD-stop fast path — slot only (`tutor/engine/slot_turn.py`)

`VADUserStoppedSpeakingFrame` arms the 2 s deadline **and**
`schedule_slot_correction` (`tutor/engine/tutor_processor.py:2168-2169`). After
`delay_s` (default 0.35, clamped 0.2–1.0, `tutor/engine/slot_turn.py:62-77`):
enabled? → blocked? (finished/inactive/VAD/assistant/readback/reveal; lock skipped
only for source=`graded`, `:145-167`) → gate (`:206-227`: current question, not
comparison, epoch unchanged, snapshot buffer unchanged, `used ≤ 1`) → detector (§4)
→ `(qid, token)` not already corrected → shadow? log-only → speak slice-or-live via
`emit_assistance`, record on success (`:264-317`). It **never cancels the pending
timer** (`:277-279`): the deadline still runs, but the fingerprint makes it retain
the unchanged buffer (§9a step 3) instead of re-nudging/re-grading. Resumed speech
bumps the epoch (and usually changes the buffer), so the snapshot fails and nothing
fires. Because 0.35 s < 2 s, this path normally pre-empts the pause-deadline slot
check (step (a).8), which remains the backstop for paths without a VAD stop
(provider finals committing directly, `:2055-2060`).

### (d) Idle silence — `_coach_on_silence_body` (`tutor/engine/tutor_processor.py:1667-1732`)

Armed after playback ends (+ `idle_coach_s` 6 s), on barge/interrupt, or after an
unheard graded line. `_idle_then_coach` (`:1498-1521`) re-validates: finished /
reveal / read-back → return; speaking, pending timer live, or a *changed* non-empty
buffer → re-arm 2 s; an **unchanged** fingerprinted buffer is allowed through (it is
the one case idle exists for). Body: read-back/reveal → return (`:1675-1676`);
budget spent → practice via `enter_practice`, unless nothing heard and no attempts
(held open) (`:1682-1689`); nothing missing → return (`:1690-1693`);
`decide_with_terminal(reason="silence", heard="")` — with empty heard the frontier
line is always `None`, so idle speaks only the stall ladder or practice
(`:1694-1704`); `advance` → completion/practice reveal or close (`:1705-1729`,
guarded by `silence_may_advance`); else `_emit_coach_line` (repeatable, **no**
fingerprint text — `emit_assistance` at `:1745-1752`). Idle never grades text and
never fires slot/recast/comparison mechanisms.

### (e) Explicit help / stop / next texts

- **Stop** wins over everything except echo/reveal/read-back pre-checks (§9b): engine
  intercepts before grading (`tutor_processor.py:1204-1208`; reveal `:1144-1147`;
  read-back `:1154-1172`) → stop copy + finalize. `evaluate_answer` alone would treat
  `"stop"` as a missing attempt (verified) — the intercept is load-bearing.
- **Help** is not intercepted by the engine; it reaches `evaluate_answer` first
  (§9b) and returns a practice plan, which `_deliver_completion` speaks before
  `speak_graded_line`'s slot check. At the pause deadline the route converges:
  help text has no frontier (`content_words("I don't know")` is empty — `i/don/t/know`
  are filler/len-1) and the slot detector refuses help, so (a) returns `False` → grade
  → practice. A help *clause inside* an on-track fragment
  (`"I don't know, photosynthesis is the process"`) now hits the F1 guard (§9a step 6)
  and is graded instead of continued.
- **Next** — resolved as close-as-practice (F3, user-decided): in normal mode
  `handle_student_text` computes `force_practice = is_next_request(text)` beside the
  stop check (`tutor_processor.py:1247`) without returning, bypasses the
  unchanged-buffer and same-turn dedup guards, and passes the flag through
  `_apply_student_turn` (`session_writer.py:201,218`) to `evaluate_answer`, whose
  help branch (`grading.py:941-954`) returns the practice plan with
  `coach_reason="next_question"`. The flow then falls through normally: practice
  reveal (say) + read-back, attempts+1, no assistance spend, landed credit preserved
  from prior correct points. Reveal/read-back pre-checks still ignore "next".

### (f) Comparison questions at pause

`_run_pause_nudge_body` step 5 (`tutor_processor.py:984-986`) runs **after** the
missing-empty, unchanged, and spent checks (steps 2–4) and **before** slot and
continuation. `_check_comparison_pause` (`:862-920`): spent re-check → set
`_last_coach_at`, count the LLM call → `check_comparison_mistake` (timeout ≤ 0.9 s,
§2.5) → `None` (listen/timeout/failure) → return, turn stays open. A correction is
re-validated (finished/speaking/lock, `_said_lines`, `_last_coach_line`), the pending
timer is cancelled ("the correction answers this pause; do not also grade it",
`:900-901`), and the line goes through `_speak_pause_correction` →
`emit_assistance` with fingerprint (`:922-937`). Either way the pause body returns
`True`: **no grade, no continuation, no slot** for a comparison pause. Graded
comparison turns skip the LLM entirely and use §2.5's deterministic anchors.

---

## 10. Coherence audit — can two mechanisms both fire?

### 10.1 Pairwise verdicts (exactly-one-speak analysis)

| Pair | Both can speak? | Guard |
|---|---|---|
| Slot VAD vs slot pause vs slot graded | No | `(qid, token)` single-fire set (`slot_turn.py:296-298`); epoch/snapshot; graded-site suppression (below) |
| Slot vs continuation (pause) | No | Slot first, returns `True` (`tutor_processor.py:987-988`) |
| Slot vs recast/trap (graded) | No | `graded_line.py:116-121`: skip on trap / pending / `correct_in_place` |
| Slot vs success reveal (graded) | No (graded site) | Completion short-circuits (`graded_line.py:91-96`; `tutor_processor.py:1311-1314`) — **but** VAD slot may already have spoken 0.35 s earlier; then the reveal speaks too (sequential, two lines, one turn — F5) |
| Slot vs continuation/decision (graded) | No | Slot fires → return `True` (`graded_line.py:125-126`); span selected → return, no fall-through (`:128-132`) |
| Continuation (pause) vs grade | No (per deadline) | `True` retains buffer; fingerprint blocks unchanged re-nudge (`assistance.py:76-89`) |
| Trap correction vs recast (graded) | No (per turn) | Trap branch returns first (`grading.py:959-972`); shared tries counter |
| Trap vs continuation (pause) | **YES — wrong one speaks** | **No guard.** Continuation step (a).7 has no `find_trap` check; slot detector's trap guard (`slot_correction.py:421-422`) only silences slot. Traced §11.v — F1 |
| Negated point vs continuation (pause) | **YES** | Frontier is negator-blind (§3); same missing guard — F1 |
| Help clause vs continuation (pause) | **YES (edge)** | Slot guarded, continuation not (§9e) — F1 |
| Comparison LLM vs slot/continuation/grade (pause) | No | Branch returns `True` before both (`tutor_processor.py:984-986`); slot independently refuses comparisons (`slot_turn.py:212`) |
| Comparison continuation (graded) | Speaks unguarded | `_emit_continuation`/`decide` have no comparison guard, unlike pause — F6 |
| Idle vs pause/graded | No (concurrent) | Idle re-validates timers/speech (`tutor_processor.py:1510-1520`); `emit_assistance` lock serialises spend (`assistance.py:108`) |
| Echo vs barge-in vs grade | No | Echo dropped pre-buffer (`:1198-1200`, `:2000-2004`); `_belongs_to_graded_turn` + `same_turn_text` + grade epochs |

Dead zones (neither fires when something arguably should): thinking/filler-only
turns grade as attempts (F2, §11.vi); `"next question"` in normal mode (F3);
comparison pauses with `listen` stay silent until idle spends the ladder (§9f —
by design, but the child hears a prompt repeat, not help, if they stay silent);
read-back never completes a question (§8 — by design).

### 10.2 Vocabulary disagreements, traced

1. **Frontier tolerates 1 substitution; slot requires 0; grading requires presence.**
   `"…tall plants…"` (for `green`): frontier continues (§3), slot refuses
   (`slot_correction.py:374-381`), grading credits the `plants make…` point anyway
   (no chunk needs `green`). Three mechanisms, three verdicts on one word — each
   locally defensible, jointly confusing in logs.
2. **Surface bag vs authored accepts.** Slot/frontier see only the English surface
   answer; grading credits Hinglish via `accepts`. A fully Hinglish-correct answer
   (§11.iv) is un-anchorable for slot, spuriously frontier-matchable on shared
   English (`carbon dioxide`), and fully credited. The tutor may therefore *continue
   in English* an answer it simultaneously credits in Hinglish.
3. **STOPWORDS vs _FILLER vs slot stops vs glue** — the §1.7 table, with one added
   consequence: dropping `own` yields a *recast* (near, §2.3), never a slot, and is
   only rescued from a missing point by authored accepts (seed Q1 has
   `"plants make food"`, `api/app/seed.py:72`).
4. **Slot fires on stalls and on paraphrase tails**, despite its "otherwise faithful
   recitation" contract (`slot_correction.py:3-6`): a stall fragment ending one word
   past the gap satisfies anchors/gap rules (§11.ii-short), and the *first* firing
   gap wins even when the rest of the utterance paraphrases (`:349-397` scans gaps
   in order and returns the first; §11.viii). At the graded site this is contained
   by the pending/trap/completion suppressions; at VAD/pause sites it is not.

---

## 11. Worked examples (traced through the rules above; spans verified by running the code)

Seed Q1 throughout: answer `"Photosynthesis is the process in which green plants use
sunlight, carbon dioxide and water to make their own food, which is glucose, and
release oxygen."` (`api/app/seed.py:65-67`), chunks at `:69-106`.

### (i) Filler swap — `process where green plants`

Short form (pause fragment): `content_words` drops `where` (`_FILLER`), so the
frontier is identical to the faithful fragment — position 7 (`plants`), 3 matches,
0 gaps (verified). Continuation: `"green plants use sunlight,"` (overlap 2 surface
tokens + 2 new content tokens, stopped by the comma rule, §3). Slot: `None` (`green`
present; no absent slot between anchors). If instead graded: no chunk matches yet.
Full-answer form (`…process where green plants use sunlight…oxygen.`): all six points
`correct`, continuation `None` (frontier at end), slot `None`. The `where→which` swap
is invisible to every mechanism — by design (`which` is filler/glue/slot-stop, §1.7).

### (ii) Green missing + filler — `process where plants …`

Short form `"Photosynthesis is the process where plants"`: frontier position 7 with
3 matches and `expected_gap = 1` (skipped `green` tolerated, §3). **Slot fires**
`green` → `"the process in which green plants use"` (verified): anchors
`photosynthesis/process/plants`, gap contains only filler `where`, ≥2 anchors before,
≥1 after. So at a pause the slot pre-empts the continuation (`"green plants use
sunlight,"`) — the child hears the recast span, not the next-words span.
Full-answer form: grading is **all correct** (no chunk requires `green`). Pause path:
missing-empty check (a).2 returns `False` before slot is consulted. VAD fast path:
slot **can** fire at 0.35 s (detector whole-buffer absence only, §4), then the grade
succeeds and the show-reveal speaks — two tutor lines for one fully-credited turn (F5).

### (iii) Intro skipped — `plants use sunlight`

Frontier: `plants(7) use(8) sunlight(9)`, position 9 → continuation `"use sunlight,
carbon dioxide"` (verified; the child need not start at the opening, §3). Slot:
`None` (no slot unit between consecutive anchors). Grading: `uses sunlight` correct
via `_phrase_tokens [uses, sunlight]` with `same_word(use, uses)` (§1.3); all else
missing. Pause and graded paths both speak the same continuation line (§9a.7,
§9b `_emit_continuation`) — the one case where the two sites coincide exactly.

### (iv) Hinglish answer to an English question — `Suraj ki roshni se paani aur carbon dioxide se khaana banate hain aur oxygen chhodte hain`

Grading: **all six correct** (verified) — entirely through `accepts`:
`suraj ki roshni`→sunlight, `paani`→water, `khaana banate`→food-making,
`carbon dioxide` direct, `oxygen` direct (`api/app/seed.py:72-103`). The canonical
lane fails (`phrase_present("uses sunlight")` is `False`, verified). Frontier:
matches only the shared English `carbon dioxide` (position 11) → would speak
`"carbon dioxide and water to make"` in English. Slot: `None` (anchors too sparse;
the dioxide→oxygen gap holds many slot units). Same utterance: full credit,
English continuation available, slot silent (§10.2.2).

### (v) Trap sentence — `Plants get their food from the soil and use sunlight`

Detection: strict stopword-only gaps (§2.4) — fires. Strip → `"and use sunlight"`;
`uses sunlight` correct, rest missing; `trap_chunk` forces `plants make their own
food` → `wrong`; evaluate tries=1 → `"Plants make food in their leaves. Let's try
that again."` (verified end-to-end). **Pause path diverges:** slot refuses (trap
guard), but the continuation has no trap check and speaks `"use sunlight, carbon
dioxide"` (verified span), spends budget, fingerprints the buffer — the authored
correction is deferred until a later graded turn that may never come (idle ladder
speaks prompt/opening instead). Fault F1's headline case.

### (vi) Thinking filler — `I am still thinking`

`content_words` = `[still, thinking]`; frontier `None`; slot `None` (no anchors);
continuation `None` → deadline grades it: all missing, attempts +1, stall-ladder
prompt spoken and one assist spent (verified `evaluate_answer` path; `is_too_short`
would have flagged it — content < 3 — but is unwired, and the pause gate counts raw
words: 4 ≥ 3). The timer correctly refuses to *restart* on fillers (§3 M8), but the
deadline then treats the filler as a finished (wrong) answer. Fault F2.

### (vii) Reversed order — `Oxygen release, glucose, water, carbon dioxide, sunlight, plants make their own food`

Grading: **all correct** (verified) — cross-point order is free (§2.2); each point's
own tokens are in order. Frontier: position reported 18 (`food`), but the window
runs off the end → `None` (verified; §3 end-of-answer rule). Slot: `None` (monotone
anchors cannot align the reversal into a single-slot gap). Pause: missing-empty →
grade → success reveal. Nothing penalises recall order across points; only
within-point order and (for comparisons) column attribution are enforced.

### (viii) Correct-but-paraphrased — `Plants use sunlight and water to prepare glucose and give out oxygen`

Grading (verified): `uses sunlight`, `takes in water`, `makes glucose or food`,
`releases oxygen` correct (the last two via single-word `accepts` — canonical
`releases oxygen` fails, `prepare ≠ make`); `plants make their own food` **missing**
(not near: overlap 1/4 < 0.5, §2.3) and `takes in carbon dioxide` missing.
Slot (verified): **fires** `carbon dioxide` → `"sunlight, carbon dioxide and water
to make"` — the first firing gap precedes the paraphrased ending, which the detector
never examines (§10.2.4). Order of speech: VAD slot at 0.35 s → deadline retains
(fingerprint) → on a resubmitted identical turn (new epoch) the `(qid, token)`
single-fire blocks slot, and the graded continuation speaks instead. Had the
paraphrase been *near* (e.g. `prepare their own food`), the graded site would have
been forced to the recast (`"Make their own food."`, verified) and slot suppressed
by the pending check — but the VAD/pause slot would still have pre-empted it.

---

## 12. Credit vs speech — who may award what

- **Credit (landed/correct): chunk grading only** — `matched_labels` canonical +
  accepts lanes, `implied_by` closure, and the assisted→correct upgrade inside
  `evaluate_answer` (§2.2–2.3), persisted by `_apply_student_turn`
  (`tutor/session/session_writer.py:205-228`). `answer_matches_question`
  (`grading.py:802-807`) is the same test, used by read-back shortcuts only.
- **Speech without credit:** frontier continuation (§3), slot (§4), recast *selection*
  (recast speaks for near/wrong; the subsequent correct repeat earns credit through
  grading, §5), stall ladder (§6), comparison LLM line (§2.5), idle lines (§9d).
  None of them writes `landed_labels` or `correct` states. The pause body's local
  `matched_labels` fold (`tutor_processor.py:960-964`) affects only its own
  missing-check.
- **Practice without credit:** explicit help, capped/correction-exhausted terminals,
  read-back settlement (§8) — all set `complete=False` (or upgrade nothing) and route
  to the say-mode reveal.
- **Spend without credit:** every `emit_assistance` success (§7). Terminal reveals
  are uncounted; verdict lines without a plan are uncounted (`graded_line.py:98-104`).

---

## 13. Interaction matrix

Legend: **S** speaks a line · **$** spends assistance budget · **C** can award credit ·
— neither. "Pause" = pause-deadline site; "Graded" = after grading (§9b).

| Mechanism | Triggers on | Speaks | Spends | Credit |
|---|---|---|---|---|
| M1 normalize/content_words | every transcript | — | — | — (defines tokens) |
| M2 ordered spans + negation | chunk/trap tests | — | — | enables C |
| M3 matched_labels | graded turn; pause missing-check; live chips; read-back | — | — | **C** |
| M4 assess near/wrong | graded turn | — (routes to M11) | — | — |
| M5 trap find/strip | graded turn; slot guard | S (authored correction, graded) | via graded emit | protects C |
| M6 comparison LLM | comparison pause only | S (≤14 words) | $ | — |
| M7 frontier continuation | pause; graded stall; ladder | S | $ | — |
| M8 advances_answer | timer (re)arm decisions | — | — | — |
| M9 slot detector | VAD stop / pause / graded sites | S (via M10) | $ | — |
| M11 recast builder | graded near/wrong (tries < 3) | S | $ | — |
| M12 stall ladder | graded stall; idle silence | S | $ (except terminal rung) | — |
| M13 help/stop/next | graded (help); engine (stop); reveal/readback (next, ignored) | S (practice/stop copy) | — (reveal uncounted) | — |
| M14 find_repetition | graded stall; slot guard | — (suppresses M7/M9) | — | — |
| M15 echo/barge/same-turn/belongs | every frame/final | — (drops turns) | — | — |
| M16 budget+fingerprint+said-lines | every assist emit | gate | **$ gate** | — |
| M17 read-back settle | client readback_done / cap | S (needs-practice copy) | — | — (`practiced` only) |
| M18 live_heard | partials | — (screen) | — | — |

---

## 14. Fault lines — F1–F6 resolved

**F1 — RESOLVED: pause-deadline continuation is trap/negation/help-blind.**
Pause: `_must_grade_at_pause` (`tutor_processor.py:140-145`, used §9a step 6) returns
`False` to grade on trap (`find_trap`), negated chunk (`has_negated_chunk`,
`grading.py:593-597`), or explicit help. Graded twin: the correction lane in
`speak_graded_line` (`graded_line.py:117-126`) emits the decision line for trap /
pending / `correct_in_place` / `super_wrong` results, skipping slot and continuation.
`_run_pause_nudge_body` steps 7–12 (`tutor_processor.py:991-1020`) speak the frontier
line with no `find_trap`, negation, or `is_explicit_help` check, while the slot
detector and grader both guard (§11.v, §10.1). A trap sentence or negated claim that
frontiers gets continued aloud, budget spent, and the buffer fingerprinted — the real
correction is deferred and may never speak. *Fix sketch:* in the pause body, before
`continuation_span`, return `False` (grade now) when `find_trap(...)` fires, when a
negated-chunk check fires, or when `is_explicit_help(heard)` — reusing grading's
helpers (export a small public predicate from `grading.py`).

**F2 — RESOLVED: thinking/filler-only turns are graded as answer attempts.**
`_is_thinking_fragment` (`tutor_processor.py:148-155`): pause retains the buffer,
fingerprints it and arms idle (§9a step 7); the graded backstop
(`tutor_processor.py:1248-1253`) retains non-typed fragments the same way. Typed
turns always grade; matched one-word answers (`oxygen`) and on-frontier fragments
(`green plants`) are exempt. Original fault:
`is_too_short` (content < 3, `coaching.py:266-268`) is defined but unwired; the pause
gate uses raw `count_words` (`tutor_processor.py:998`). `"I am still thinking"` burns
an attempt + one assist (§11.vi). *Fix sketch:* in `_decide_pending`/`handle_student_text`,
treat content < 3 **and** `matched_labels` empty **and** frontier −1 as a non-turn
(retain buffer, re-arm; keep the empty-normalize drop at `:1201-1203`). The
`matched_labels` exemption protects genuine one-word answers (`oxygen`).

**F3 — RESOLVED (close-as-practice, user-decided): `"next question"` is a dead zone in normal mode.**
`force_practice` flag: computed at `tutor_processor.py:1247`, threaded through
`_apply_student_turn` (`session_writer.py:201,218`) into `evaluate_answer`
(`grading.py:941-954`, reason `next_question`); bypasses unchanged-buffer and
same-turn dedup so a repeat "next" on the next question fires again. Original fault:
`is_next_request` is only consulted where it is ignored (§6, §9e); elsewhere the
phrase is graded as a missing attempt. *Fix sketch:* intercept in
`handle_student_text` before grading (next to the stop check) — product decision
needed on close-as-practice vs advance-without-credit — or at minimum skip the
attempt/assist burn.

**F4 — RESOLVED (pinned + audited): five small-word vocabularies, no single source (§1.7, §10.2).**
`api/tests/test_small_word_vocabularies.py` pins the §1.7 matrix per word per
mechanism (derived by running the sets at HEAD) plus the subset invariants.
Ingestion is log-only: `contested_label_tokens` (`content/question_write.py:68-92`)
flags grader-required but frontier/slot-invisible label tokens and
`apply_question_content` warns per chunk (`_audit_contested_labels`) — no rejection.
Original fault:
`STOPWORDS`, `_FILLER`, en/hi/mr/hinglish `dangling_glue`, slot stops, and recast's
stop/possessive/bad-start/conjunction sets each classify contested words differently
(`which/where/own/their/not/into/it`). Individually defensible; jointly they produce
the §10.2 divergences. *Fix sketch:* pin the table (§1.7) with tests per contested
word per mechanism; consider deriving `_phrase_tokens` and glue from one registry with
per-mechanism opt-outs; audit uploaded-chunk labels containing `which/where/into…`
at ingestion, since those words become grader-required invisibly.

**F5 — RESOLVED: slot pre-empts success on the VAD path; fires on stalls/paraphrase tails.**
All-matched gate in `_resolve_gate` (`slot_turn.py:225-233`): when every chunk label
is already matched/landed the detector never runs. Stall tail guard in
`_first_firing_gap` (`slot_correction.py:431-432`): a gap fires only when a content
token follows the after-anchor — stalls ending on the after-anchor no longer fire,
while past-anchor and §11.viii paraphrase-tail cases still do (pinned in
`test_slot_correction.py`). Original fault:
The detector has no matched-all guard, so a fully-credited recitation missing only a
non-chunk word (`green`) hears slot-then-reveal (§11.ii); stalls and first-gap
paraphrases also fire (§11.viii). *Fix sketch:* add a `matched_labels == all` early-out
in the VAD gate (the pause body already has the equivalent at `:964-968`); consider
requiring the after-anchor to not be the final heard token (child truly passed the
slot), and/or requiring no substituted content after the gap.

**F6 — RESOLVED: dead matchers invite misuse; comparison graded-path continuation unguarded.**
`semantic_landed` deleted (§2.6); `starts_answer` (continuation) and
`remaining_message` (coaching) deleted, tests retargeted to `decide`;
`coverage.py` marked dormant-definitive in its docstring. Comparison: `decide`
gains `comparison=False` and its frontier lane requires `not comparison`
(`coaching.py:522-562`); `evaluate_answer` passes `comparison=is_comparison_question`
(`grading.py:1096`, forwarded by `decide_with_terminal`); `_emit_continuation`
returns `None` for comparisons (`graded_line.py:43-46`). Original fault:
`coverage.check_coverage` + `semantic_landed` (never called/passed, §2.6),
`starts_answer`, `is_too_short` (until F2), and `remaining_message`'s duplicated
ladder all read as live wiring. Separately, graded-path continuation lacks the
comparison guard the pause path has (§10.1). *Fix sketch:* delete or clearly deprecate
the dead pair (tests currently pin their inertness); add the `is_comparison_question`
early-out to `_emit_continuation`/`decide`'s frontier lane for symmetry with pause.



