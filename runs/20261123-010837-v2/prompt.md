# Oral Buddy — one-shot build spec

## 1. Product

Oral Buddy is a voice-first AI oral examiner for Indian school students in Classes 3–10. A student picks a chapter, uploads notes, and answers questions aloud. Tara, the examiner, asks one question at a time, listens, grades meaning (not accent), corrects mistakes, asks a follow-up, and ends with a report.

- **Primary user:** Aarav, Class 7. Studies in English, answers in English, Hindi or Hinglish. He is on a phone, in a noisy room, and needs to feel safe making mistakes.
- **Secondary user:** Meera, a private tuition teacher in Pune. She creates a class, assigns a chapter, and checks who has submitted.
- **Parents:** served by the report's share/download action. Do not build parent accounts.

This is a **single-browser prototype**. There is no backend, login, or external AI API. Everything lives in `localStorage` and is shared by the student and teacher views in the same browser. Say so in the UI where it matters; do not pretend a real teacher received a submission.

The experience must be warm and child-friendly, not a corporate dashboard. A scared Class 4 student should be able to tap the big mic and talk.

## 2. The one seeded chapter

Ship exactly one seeded chapter: **Class 7 Science — Nutrition in Plants**. Six questions, 60 marks. Do not build a curriculum library of six chapters. The upload flow can create more material, but the seeded chapter is the demo path and must always work.

| # | Question | Key points (all must be expressed for full marks) | Misconception / trap |
|---|---|---|---|
| 1 | What is photosynthesis? | uses sunlight; takes in carbon dioxide; uses water; makes glucose/food; releases oxygen | "Plants get food from soil" |
| 2 | What is chlorophyll and why is it important? | green pigment; found in chloroplasts; traps sunlight; enables food-making | "Chlorophyll is the plant's food" / "it is just the green colour" |
| 3 | What are stomata and why are they important? | tiny pores on leaves; gas exchange; carbon dioxide in / oxygen out; releases water vapour | "Stomata are roots that absorb water from soil" |
| 4 | Why are leaves called the food factory of a plant? | leaves make food; use sunlight, CO2 and water; food is sent to stems/roots/other parts; some is stored | "Leaves only store food" / "food comes from soil" |
| 5 | How do insectivorous plants get nutrients? Give an example. | trap insects; digest them; absorb nitrogen; example pitcher plant / Venus flytrap | "They eat insects for energy instead of making food" |
| 6 | What is symbiosis? Give an example. | two organisms live together; both benefit; example lichen (algae + fungus) or Rhizobium in legume roots | "One benefits and the other is harmed" (that is parasitism) |

**Accepted paraphrases are part of the spec.** "Make food" = "prepare food" = "cook food". "Tiny openings" = "pores". "Help each other" = "both benefit". "Green colour" = "pigment". "CO2" = "carbon dioxide". Accept Hinglish and transliterated Hindi, e.g. "ped paudhe khaana banate hain", "suraj ki roshni", "patton ke chhote chhed". A student may answer in a different language from the question.

The chapter also needs:
- a short "Tara's notes" panel with the key ideas, visible during the exam;
- one follow-up per question maximum (bonus, not scored), e.g. "Which gas is released?";
- a hint per question that nudges without giving the answer away.

## 3. Screens (exactly these)

1. `/` — student home: greeting, streak/XP, the seeded chapter card, the active assignment, "Start an oral test", "Snap or upload notes", recent report.
2. `/practice?material=...` — setup: chapter summary, mic check, language, question count, "Start speaking".
3. `/exam/:materialId` — the voice exam: one question at a time, mic, typed fallback, hint, progress, Tara's notes, readback/correction, feedback, follow-up, finish.
4. `/report/:attemptId` — marks, per-question verdicts, correct points, missed points, revision topics, "practise this next", retake/weak-spots, share/download.
5. `/upload` — source picker: PDF, up to 3 photos, or paste text; progress; editable extracted notes; study-card preview with generated questions; "Save and practise".
6. `/teacher` — teacher overview: classes, active tests, recent submissions, class averages, quick actions.
7. `/teacher/classes/:id` — class detail: roster, join code, active assignments, submissions, class average.

Modals: create class, assign oral test, add student, profile/settings. Do **not** build separate teacher pages for material library, assignments, and reports; surface those as sections or tabs on the overview. Do not build a parent dashboard, a chat app, or an analytics suite.

## 4. Build contract

- **Stack:** Vite + React + TypeScript. `npm` scripts: `dev`, `build`, `typecheck`, `test:grader`.
- **Allowed dependencies:** `react`, `react-dom`, `lucide-react`, `pdfjs-dist`, `tesseract.js`, and `vitest` (or `tsx`) for the grader tests. No UI kit, no state library, no backend, no external LLM.
- **Persistence:** one `localStorage` store, keyed `oral-buddy:v1`. Seed it on first load. Data model: `Material`, `Question`, `Attempt`, `Answer`, `Classroom`, `Assignment`, `Student`. Teacher and student views read/write the same store.
- **Seed teacher data:** 3 classes (7B Sunflowers, 8A Comets, 5C Rivers), 8–12 students each, one active assignment for 7B on Nutrition in Plants. Aarav is in 7B. A submission created by the student must appear on the teacher overview and class detail immediately.
- **Upload:** PDFs with `pdfjs-dist` and a Vite `?url` worker; photos with Tesseract.js (English/Hindi/Marathi/Kannada traineddata); text paste. Show real progress. Extracted text is editable before building questions. If a PDF has no selectable text, say so and offer photos/paste; do not fail silently.
- **Question generation:** local heuristics, not an LLM. From the cleaned notes, generate 4–8 questions of mixed type (definition, explain, cloze, cause/effect). Each question needs 2–5 key points and at least one trap when the source supports it. If the notes are too short, show a clear error.
- **No network at runtime** except the browser speech APIs and Tesseract's first-use language data. Everything else must work offline.
- **Design:** warm cream background, deep teal primary, amber accent, rounded tactile cards, large tap targets, clear hierarchy. The student surface is playful; the teacher studio is calm and professional. Avoid purple gradients and generic SaaS cards. Responsive down to 390 px with no horizontal scroll.

## 5. Voice contract

Voice is the primary interaction. Typing is the safety net, not the main path.

- Use `SpeechRecognition` / `webkitSpeechRecognition` and `speechSynthesis`.
- Locales: English `en-IN`, Hindi `hi-IN`, Marathi `mr-IN`, Kannada `kn-IN`; Hinglish uses `en-IN`. Pick an Indian voice when available; rate ~0.95.
- Tara speaks the question. The mic opens on a clear "Answer now" tap, or auto-opens after the first answer if the student enabled auto-listen. Do not open the mic while Tara is still speaking.
- **Barge-in:** tapping the mic while Tara speaks stops TTS immediately and starts listening.
- **Silence:** after 8 s of no speech, show a gentle nudge; after 20 s, offer a hint. Never reveal the answer before the hint. Do not mark a silent turn wrong; let the student retry or skip.
- **Low confidence / no speech / noise:** read back what was understood, show "Fix my words", and let the student correct it. Never mark an answer wrong because of accent, pronunciation, or ASR confidence. Confidence is a UI signal, not a grade.
- **Unsupported browser / no mic permission:** explain plainly, keep the typed path, and never dead-end.
- **Interruptions:** pause/resume and "End test early" must work. Reloading mid-exam should not lose the current attempt.
- Every visible control must work. No placeholder buttons.

## 6. Language contract

The question itself must change language, not just the microphone.

- **Fully playable:** English, Hinglish and Hindi. The seeded question prompt, its hint, the examiner's feedback headline, and the primary exam controls (answer, type, hint, skip, check, next, retry) must render in the selected language. Provide an "Also in English" switch so the student can jump back without losing the attempt.
- **Answer languages:** Marathi and Kannada. In this prototype, label them honestly as answer languages: the question stays in English (or Hindi), but the student may answer in Marathi/Kannada, and the grader must accept it. Do not show a Marathi/Kannada question that is actually English.
- Store the seeded chapter's `prompt` and `hint` as per-language text (at least `en`, `hi`, `hinglish`), not just a single English string. The selected language determines what Tara speaks and what the screen shows.
- A Hindi question with an English answer, and an English question with a Hindi/Hinglish answer, must both grade correctly.
- Keep the home, report and teacher surfaces in English for this prototype. Translating the exam surface is the requirement; translating the whole app is not.
- Add one integration check: select Hindi, confirm the visible question is Hindi, answer in English, confirm the verdict is still correct.

## 7. Grading contract (the important part)

The grade must be source-grounded, meaning-based, and defensible to a child.

For every question define:
- `expectedAnswer`;
- `keyPoints[]`: `label`, `accepts[]` (English, Hindi, Hinglish paraphrases), `weight`;
- `traps[]`: `wrongClaim`, `accepts[]`, `correction`;
- optional `followUp`.

Rules:
1. A key point counts only when the student's answer **expresses** it. Naming the topic is not enough. "Stomata are roots that absorb water" must **not** earn the "tiny pores" point; it must trigger the trap and be marked wrong or low-partial with the correction.
2. If a trap is present, cap the score at 4/10 and explain the misconception even if other points match.
3. Correct answers in different words must score **8–10/10**. Partial answers **4–7**. Wrong or contradictory **0–3**. "I don't know" = 0, with a hint.
4. Accept Hinglish, transliterated Hindi, mixed language, spelling slips, and synonyms. Normalize case, punctuation, and numerals. Use fuzzy matching only for spelling, never to invent a claim.
5. Do not require the answer language to match the question language.
6. Show the student which points landed, which were missed, and one concrete correction. Praise first when there is something to praise.
7. Feedback must read like a teacher wrote it for 1, 2 or 3+ landed points. Do not join raw labels into "You got the both benefit and a correct example ideas." Use natural templates:
   - "You got sunlight, carbon dioxide and water."
   - "You got sunlight. Add carbon dioxide and water."
   - "You got the gas exchange part exactly right. One thing to add: ..."

Add `src/data/graderFixtures.ts` with **4 fixtures per seeded question** (24 total):
- full correct answer in a paraphrase;
- partial answer;
- wrong answer containing a trap;
- code-switched / Hinglish answer.

Add `npm run test:grader` that imports the real grading function and asserts the verdict and score band for every fixture. The build is not done until this passes. Target **about 50 assertions total** (verdict/score plus trap/feedback for each fixture); do not expand this into a 99-assertion suite. Include at least these cases:
- "Stomata are roots that absorb water" → incorrect/low, trap correction shown.
- "Do organisms ek dusre ki help karte hain, jaise lichen" → correct, ≥8/10.
- "Plants khaana banate hain sunlight, CO2 aur water se" → correct, ≥8/10.
- "Chlorophyll is the green colour in leaves" → partial (missing "traps sunlight"), not wrong.
- "Leaves make food" for Q4 → partial (missing distribution/storage), not full marks.

## 8. Failure behavior

- **No mic / permission denied:** clear message, typed fallback, no repeated permission prompts.
- **No speech:** nudge, then hint, then skip; never reveal the answer immediately.
- **Misheard:** readback + "Fix my words"; do not grade the ASR guess.
- **Noisy room:** ask to repeat only when the transcript is empty/unintelligible; a confident wrong answer is graded, not blamed on noise.
- **PDF with no text:** offer photos or paste.
- **OCR failure / unsupported photo:** show the error and keep the typed path.
- **Notes too short:** explain what is missing and keep the text editable.
- **Reload mid-exam:** resume the current attempt; do not lose answers.
- **No active assignment:** show the seeded chapter as practice, not an error.
- **Unknown route:** route home with a friendly message.

## 9. Scope, priority, and done

Build in this order. Do not start a lower priority until the higher one is verified:

1. Data model, seeded chapter, grader, fixtures, `test:grader`.
2. Seeded exam + report (text fallback is enough to verify the loop).
3. Upload (PDF/photo/text) + generated study card.
4. Teacher overview + class detail + create/assign modals + cross-view submission.
5. Visual polish, responsive pass, empty/error states.

At the halfway point, a full seeded exam must work end to end. If time is short, cut Marathi/Kannada question translation and teacher polish, **not** the English/Hindi/Hinglish exam, the grader tests, or the build.

### Verification budget

The app is done when the done-state passes. Do not keep polishing after that.

- Aim to have the full seeded loop, grader tests and build working by **35–40 minutes**. Reserve the last 10 minutes for the final verification and the summary.
- Verify once on desktop and once at 390 px. **Maximum 6 screenshots.** No duplicate screenshots, no screenshot after every edit, no visual refactor after the first working pass.
- Use the grader fixtures for grading confidence; use the browser for integration (seeded exam, teacher cross-view, one upload path).
- Do not add features, tabs, chapters, languages or animations after the done-state passes.
- If there is spare time, improve the Hindi/Hinglish question text or the feedback copy — not the visual design.
- Stop and write the final summary. A complete, tested prototype beats a prettier unfinished one.

**Done-state — run these before stopping:**
- `npm run build` passes.
- `npm run test:grader` passes all fixtures.
- Seeded chapter: six questions; one correct, one partial, one wrong; report opens; reload persists.
- Language: selecting Hindi shows a Hindi question; an English answer still grades correctly; Hinglish answer works.
- Teacher: create a class, assign the seeded chapter, see the student's submission and score.
- Upload: pasted text and a PDF both produce a study card with at least 4 questions.
- 390 px: no horizontal scroll; mic and primary actions reachable.
- No TODOs, placeholder buttons, dead links, or console errors.
- Final message: what works, what is mocked, the test results, and any known limitations.

## 10. Tone and craft

Write like a teacher who respects the child: short sentences, no sarcasm, no "wrong!" shouted in red. Correct the idea, not the person. Use "almost" for partial answers, "let's fix this one" for mistakes, and specific praise ("you got the gas exchange part exactly right"). The report should leave the student with one next action, not a wall of failure.

Keep the interface simple enough that a Class 3 student can start without help, and honest enough that a teacher can trust the score.
