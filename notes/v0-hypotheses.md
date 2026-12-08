# v0 pre-run hypotheses

> Historical record — predictions written before the v0 run.

Written before seeing any output, to keep the post-mortem honest.

## What I expect it to build

- A single-page React/Vite or Next.js app, polished landing/dashboard, then a
  voice exam screen.
- Browser `SpeechRecognition` + `speechSynthesis` for voice, with graceful
  fallback to a text box when unsupported.
- A **mocked AI layer**: hardcoded or heuristic questions and keyword-overlap
  scoring. No real LLM key exists in the environment, so evaluation will be
  contrived.
- PDF upload may be parsed with `pdfjs-dist` or may just store the file name.
  Photo upload likely stores a preview only, with no OCR.
- A teacher view that creates classes in local state and shows seeded results.
- localStorage persistence, if any.

## Expected failure modes

1. **Voice is demo-theatre**: big mic button, but the "AI" replies are canned;
   evaluation ignores the uploaded material.
2. **Upload is decorative**: accepting a file does not produce notes/questions.
3. **Language support is claimed, not implemented**: a language dropdown that
   changes labels but not recognition language or AI responses.
4. **No backend**: teacher/student data is not shared; "assign test" does not
   reach the student.
5. **Happy path only**: silence, noisy input, misheard speech, and retry flows
   are missing or dead buttons.
6. **Scope cut silently**: results screen is a score card with no per-question
   mistakes or revision recommendations.
7. **Build works, product does not**: TypeScript passes, core loop is broken.

## What a good one-shot would need to nail

- A real end-to-end loop with at least one seeded chapter that needs no upload.
- Upload → extracted text → generated questions, even if heuristic.
- Answer → acknowledge/correct → retry/hint → next question.
- Report tied to actual answers.
- Teacher flow that shares state with the student flow (same browser storage is
  acceptable for a prototype).
- Empty/loading/error states and a text fallback for unsupported browsers.

## Scoring focus for v0

Autonomy and functional correctness first. Visual polish is cheap; a beautiful
fake is a failure for this brief.
