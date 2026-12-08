# v1 report — Oral Buddy

> Historical record — autopsy of run 20261122-235958-v1. The `test:grader` script it cites no longer exists.

Run: `runs/20261122-235958-v1/attempt-01`
Model: `opencode-go/deepseek-v4.1-flash#max`
Result: timeout at 60m; 199 steps; $0.4211; 298 tool calls (132 edits, 56
execute, 43 shell, 40 writes). Session exported and deleted on timeout; no
orphan edits. Final source builds.

## Verdict

**Demoable, close to shippable.** The grading contract is fixed. The remaining
product gap is language adaptation: the picker changes the recognizer but not
the question text. The remaining process gap is efficiency: the app was
feature-complete at 29 minutes and then spent 31 minutes on verification,
screenshots and visual polish.

## Checks

- `npm run typecheck` — pass
- `npm run build` — pass
- `npm run test:grader` — **99/99 pass**, including every required case:
  - contradictory stomata answer → incorrect, trap, no pore credit
  - Hinglish symbiosis "help each other" → correct, ≥8/10
  - Hinglish photosynthesis → correct, ≥8/10
  - chlorophyll "green colour" → partial, not wrong
  - "leaves make food" → partial, not full
  - negated key point not earned
  - ASR spelling slips recognized

## Live tests

- Seeded exam: Hinglish photosynthesis **8/10**, “That answer landed,” one
  missing idea named.
- Contradictory stomata answer: **0/10**, “Let’s fix one idea,” explicit “not
  roots” correction, all missing points listed, retry hint.
- Hinglish symbiosis: **8/10**, “both benefit” landed from “help each other.”
- Ended early with 3 marked questions: report **16/30 = 53%**, no penalty for
  skipped/unanswered turns, one misconception caught.
- Teacher overview immediately shows the attempt: “Aarav Sharma … ended early
  16/30 Just now,” linking to the same report.
- Error copy, skip/retry, typed fallback, resume, mobile and OCR were exercised
  by the run and captured in screenshots.

## Strengths

- The two v0 grading failures are gone. This was the main product risk.
- The report is fair: marks are computed only from marked questions, and skips
  are not punished.
- The app is honest about being local: “No teacher or parent was notified.”
- Leaner, clearer structure than v0; 36 source files, modular pages and libs.
- Real PDF.js + Tesseract.js ingestion; 99 grader assertions.

## Gaps

1. **Language adaptation is incomplete.** Selecting Hindi still shows “What is
   photosynthesis?” in English. The recognizer locale changes and answers in
   Hindi/Hinglish are accepted, but the examiner does not speak the selected
   question language. The UI copy also stays English.
2. **Feedback copy has grammar slips** when multiple key points land, e.g. “You
   got the both benefit and a correct example ideas exactly right.”
3. **Over-verification.** Features were done at 29m. The next 31m produced 20+
   screenshots, duplicate desktop/mobile captures, and visual edits after the
   app already worked.
4. **Test suite overshoot.** 99 assertions for 24 fixtures; useful, but not the
   best use of a timed run.
5. **No final summary.** The timeout cut the session before it could report what
   was mocked or known-broken.

## Scores

| Dimension | Score | Notes |
|---|---|---|
| Brief fidelity | 4.5 | Grading, report, teacher, upload all real; question language not adapted |
| Functional correctness | 4.5 | Core loop and contract cases pass; feedback copy rough |
| Autonomy | 3 | Timed out; complete but not cleanly finished |
| Visual quality | 4.5 | Warm, clear, responsive; less playful than v0 |
| Robustness | 4.5 | Fair skips, error copy, resume, typed fallback, local-only honesty |
| Code quality | 4.5 | Modular, typed, fixture-driven; fewer giant files |
| Efficiency | 2.5 | 60m, 298 tools, 31m of post-completion polish |
| Specification tightness | 4.5 | Single run, but followed the contract closely; language ambiguity is the one drift |

## v2 changes

1. **Language contract:** seeded prompts/hints in English, Hindi, Hinglish;
   Hindi selection changes the visible/spoken question; Marathi/Kannada are
   explicitly answer languages, not fake translations.
2. **Verification budget:** one desktop pass + one 390px pass; max 6
   screenshots; no duplicate screenshots or restyling after the done-state.
3. **Stop rule:** features/build/tests by 35–40m; final 10m for verification
   and summary; stop when done.
4. **Feedback grammar:** natural templates for 1, 2 and 3+ landed points.
5. **Right-size tests:** 24 fixtures, ~50 assertions, not 99.
