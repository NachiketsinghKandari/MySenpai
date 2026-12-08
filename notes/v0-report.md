# v0 autopsy — Oral Buddy

> Historical record — autopsy of run 20261122-225737-v0.

Run: `runs/20261122-225737-v0/attempt-01`
Model: `opencode-go/deepseek-v4.1-flash#max`
Result: timeout at 45m; 98 steps; $0.3555; 424 KB source; build passed at the
45-minute checkpoint. The orphaned server session then kept editing for ~11
minutes and left `src/screens/Teacher.tsx` with a JSX syntax error. The `dist/`
built at 05:12:55 is valid; the final source tree is not buildable.

## Verdict

**Demoable, not shippable.** A real, well-designed prototype with a working core
loop, real PDF/OCR ingestion, and a teacher flow. It fails on grading semantics,
scope discipline, and clean completion.

## What I actually tested (not just screenshots)

- Home → practice → seeded exam → correct answer: **10/10**, Hinglish feedback,
  key points, readback, follow-up. Follow-up is bonus/unscored.
- Partial answer ("In the chloroplasts"): **4/10**, acknowledges the right part,
  lists missing points, offers retry.
- Contradictory answer ("Stomata are roots that absorb water"): **4/10, "Partly
  there"**. It credited the term "stomata" and never flagged the false claim.
- Five more answers, then report: **57%**, 1 landed / 5 almost / 5 to revise,
  per-question breakdown, revision topics, recommendation, share/download.
- Teacher: overview shows the student submission at **57%**; created a class
  (8 students, join code); assigned a 6-question test. Cross-view state works.
- Upload: hand-built PDF → **69 words extracted**; generated photo → **40 words
  OCR'd**; pasted text → **6 generated questions** (3 definitions, 3 cloze).
- "Fix my words": opens an editable transcript with the answer prefilled.
- Hindi switch: question and exam copy render in Hindi, with "Also in English".
- Mobile 390 px: no horizontal overflow; bottom nav; usable layout.
- Reload: report and teacher data persist; zero console errors in the valid build.

## Scores

| Dimension | Score | Notes |
|---|---|---|
| Brief fidelity | 4.5 | All major surfaces; voice is browser-dependent; teacher is same-browser only |
| Functional correctness | 4 | Core loop, upload, OCR, report, teacher all work; grader has false positives and false negatives |
| Autonomy | 3 | Hit timeout; no final verification; orphan session edited after kill |
| Visual quality | 5 | Warm, coherent, child-friendly, responsive; not generic SaaS |
| Robustness | 4 | Silence/hint/readback/typo tolerance/error copy; localStorage single-browser limit |
| Code quality | 4 | Typed, modular, no TODOs or `any`; huge files (ExamRoom 76 KB, curriculum 114 KB) |
| Efficiency | 2.5 | 45m, 98 steps, 424 KB, 5 languages, 6 chapters, 5 teacher screens |
| Specification tightness | 2.5 | Single run, but the prompt left AI strategy, storage, scope, and done-state open |

## What worked, and should survive v1

- The voice state machine: silence nudge at 8.5 s, auto-hint at 21 s, readback,
  "Fix my words", barge-in, TTS + captions, typed fallback.
- Meaning-tolerant matching: normalization, Levenshtein, sound-alike keys,
  Hindi/Marathi/Kannada number words.
- Real ingestion: PDF.js with a bundled worker; Tesseract.js with per-language
  data; editable extracted notes.
- The report is tied to actual answers and the teacher view actually updates.
- The visual language: cream/teal/amber, friendly mascot, large tap targets.

## Failure modes

1. **False positive on contradiction.** "Stomata are roots that absorb water"
   earned the "tiny pores" key point because naming "stomata" is accepted for
   that point. No trap for the false claim. The prompt explicitly asks for
   factual-error detection.
2. **False negative on paraphrase.** "Two organisms help each other" did not
   satisfy "both benefit", so a correct symbiosis answer scored 6/10. Correct
   paraphrases should be 8–10.
3. **Harsh calibration.** Most substantively correct answers landed at 4–6/10;
   the report says "1 concept landed" after a decent exam. This makes the
   product feel unfair, which is fatal for a revision tool.
4. **Scope overrun.** 5 languages, 6 chapters, 5 teacher screens, 424 KB of
   source. The teacher studio alone has overview, classes, class detail,
   material library, assignments, and reports. The core loop was done early;
   the last 15 minutes went to breadth and polish.
5. **No automated verification.** Screenshots were taken, but there was no
   grader fixture suite. The two grading bugs would have been caught by four
   fixtures per question.
6. **Same-browser teacher/student.** "Sent to Meera Nair" is localStorage, not
   a shared backend. Acceptable for a prototype only if the UI says so.
7. **Voice claims exceed proof.** Browser SpeechRecognition with `en-IN` is not
   a true code-switching ASR model. The interface promises more than the engine
   can guarantee. The prompt should define this as best-effort with a typed
   fallback.
8. **Timeout hygiene.** The CLI was killed, but the server-side session kept
   editing. The harness must export and delete sessions on timeout.

## Prompt autopsy

| v0 sentence | What happened | What to change |
|---|---|---|
| "The AI should evaluate ... factual errors" | Built keyword coverage; no contradiction handling | Specify key points, traps, score bands, and fixtures |
| "Support ... other Indian languages" | 31 KB i18n, 5-language UI; little verification | Pin English/Hindi/Hinglish as fully playable; Marathi/Kannada as selectable question + ASR |
| "Also include a basic teacher classroom view" | 5 teacher screens + material library | Cap to overview + class detail + two modals |
| "Create a functional, visually engaging prototype" | Excellent visuals; scope grew | Keep the visual bar, add a priority order and stop rule |
| "Uploaded material should be converted..." | Real PDF/OCR, heuristic generation | Keep; state that local heuristics are the intended "AI" for this prototype |
| No storage/model/done-state | Invented localStorage, invented data model | Pin the data model, localStorage, seed chapter, and done-state |

## v1 levers (in order of impact)

1. **Grading contract + fixtures.** This is the product. Fix it before adding
   anything.
2. **Scope order.** Grader → seeded exam/report → upload → teacher → polish.
3. **Pin the prototype boundary.** No backend, no LLM key, localStorage, one
   seeded chapter, browser speech APIs.
4. **Cap the teacher surface.** One overview + one class detail + modals.
5. **Cap languages.** Full student exam surface in English/Hindi/Hinglish;
   Marathi/Kannada selectable with translated prompts.
6. **Done-state.** Build + grader tests + seeded flow + teacher cross-view +
   mobile + no TODOs; leave the tree buildable.
