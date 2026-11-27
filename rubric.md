# One-shot rubric

Score each attempt 0–5 per dimension. A prompt is only as good as its weakest
attempt, so use the minimum across attempts as the headline, not the average.

## Dimensions

### 1. Brief fidelity
- 5: every explicit requirement present and correct; nothing important invented
- 3: core is right, one or two requirements missing or reinterpreted
- 1: only the theme matches
- 0: wrong product

### 2. Functional correctness
- 5: installs, builds, runs, core loop works end to end, state survives reload
- 3: builds and one happy path works; some controls are decorative
- 1: builds but the main action fails
- 0: does not build or start

### 3. Autonomy
- 5: finished in one session, no questions, no TODOs, no manual steps
- 3: finished but left placeholders, skipped verification, or silently dropped a feature
- 1: ran out of time/context or stopped mid-build
- 0: asked for clarification and stalled

### 4. Visual quality
- 5: clear hierarchy, deliberate spacing, responsive, coherent states
- 3: clean but generic; mobile is an afterthought
- 1: broken layout, unreadable contrast, overlapping elements
- 0: unstyled or blank

### 5. Robustness
- 5: empty/loading/error states, input validation, no crash on refresh or bad data
- 3: happy path only, but degrades gracefully
- 1: crashes or dead-ends on common input
- 0: unusable outside the demo path

### 6. Code quality
- 5: clear structure, typed or validated boundaries, no dead code or secrets
- 3: works; some duplication and inconsistency
- 1: one giant file, copy-paste, unexplained hacks
- 0: unmaintainable

### 7. Efficiency
- 5: finishes well under the timeout with low cost and few wasted tool calls
- 3: some loops or rework, still reasonable
- 1: long thrash, repeated failed commands, near timeout
- 0: hits timeout

### 8. Specification tightness (cross-attempt convergence)
The prompt's own quality, measured by comparing independent attempts.
- 5: all attempts agree on core screens, flow, data model, seeded content, and voice behavior; differences are cosmetic
- 3: same product idea and core loop, but materially different information architecture or AI strategy
- 1: different interpretations of the product (e.g. one builds a real pipeline, one builds a mock demo)
- 0: attempts are not recognisably the same product

This dimension is scored per prompt version, not per attempt: take the spread
across attempts. Two builders producing nearly the same prototype is the bar.

## Voice-specific checks

Score these from the actual UI and code, not from the landing copy:

- **Greeting**: says what it is, asks for a topic/chapter, explains answering aloud.
- **Turn-taking**: one question at a time; mic opens and closes automatically; the
  student gets thinking time; no overlap between TTS and listening.
- **Barge-in**: student can interrupt the examiner; TTS stops; the answer is kept.
- **Silence**: escalating hint, not instant answer reveal; configurable wait.
- **Unintelligible / noisy**: asks to repeat only after low confidence; never
  marks wrong on ASR failure.
- **Misheard**: reads back what it understood and offers a correction path.
- **Accent / pronunciation**: scoring is semantic, not transcript-string match;
  accent is never itself an error.
- **Code-switching / mixed language**: a Hindi+English answer is accepted when
  the question is in English, and the examiner adapts language.
- **Source grounding**: corrections cite the uploaded notes/chapter, not generic
  world knowledge.
- **Follow-up**: at least one conditional follow-up based on the answer.
- **Report**: marks, per-question correct/missed/error, revision topics, and a
  concrete "practise this next" recommendation.
- **Teacher loop**: class, material, assignment, and student result are connected,
  not four disconnected screens.

## Verdicts

- **Shippable**: min dimension >= 4, functional = 5, autonomy = 5, tightness >= 4
- **Demoable**: min dimension >= 3, functional >= 4, autonomy >= 4
- **Broken**: anything below

## Prompt autopsy questions

1. Which sentence did the model ignore? Why was it ignorable?
2. Which requirement did it invent? What ambiguity invited that?
3. Where did it spend the most tool calls? Was that uncertainty in the prompt?
4. Did it verify its own work? If not, what would have forced it to?
5. Could a stricter done-state, data model, or file layout have prevented the
   failure without over-specifying the design?
6. Did the prompt ask for more than one session's worth of work? If so, what is
   the smallest coherent core that still feels like the product?
