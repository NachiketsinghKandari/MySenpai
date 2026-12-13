# Stitch prompt pack

Purpose: turn the journey maps into screens that are **intuitive and attractive**,
then use Google Stitch to generate reference UI for frontend work.

- **Intuitive** means the next action is obvious at 390px, there is no dead end,
  and every state is designed.
- **Attractive** means Marigold & Ink — hierarchy through type, space, and
  contrast. It does not mean decoration.

## Files

| File | Covers |
|---|---|
| `stitch-global.md` | Product context, tokens, the global prompt, cross-surface screens, the full screen matrix, and how to use Stitch |
| `student-screens.md` | S1-S6 plus in-context doubts, the private doubt list, and the 17 student screens |
| `teacher-screens.md` | T1-T6 plus upload, review, chapter editor, assign, student/session review, doubt board, and the later admin surface |
| `screen-map.md` | Every journey stage to its screen ID and Stitch frame, so a missing screen is visible |

## The UX bar

Every generated screen is judged against this list:

1. One job and one primary action. One marigold fill, maximum.
2. No second route to the same session, no second `Start`.
3. Real copy in Indian classroom English. No filler, no praise, no Lorem ipsum.
4. Loading, empty, error, disabled, focus, 320px, reduced motion, 200% text.
5. The next action is above the fold at 390x844.
6. Alignment: one 20px gutter, one left edge per card, full-width card buttons,
   optically centred circles, fixed right columns for status.
7. The screen survives grayscale; colour never carries meaning alone. Coverage
   is always number + percentage + status word.
8. The mic is one toggle with a state colour; there is no separate stop control.
9. The swap test: replace the logo and it still looks like MySenpai.
10. No emoji, gradients, glass, blobs, decorative illustration, or copied
    Duolingo screens.

## Canonical decisions

These are already decided; the prompts should not reopen them:

- Direction: **Marigold & Ink**.
- Grades 1-10, any board; Hinglish in speech, written answers in the target
  language without fillers.
- The streak is a **seven-day strip**, not a diya.
- Completion is a **held card**, not a leaf or confetti.
- Grading is **ordered words plus key points, 60/40**. Completion needs 100% of
  the required words in order. Exact words only: `CO2` does not match `carbon
  dioxide`.
- The question rail is **numbered**: jade 100%, mustard 50-99%, brick 0-49%.
- Doubts are **tutor-first**: Senpai answers from the current question, model
  answer, key points, and chapter source. `Send to my teacher` is the gold only
  when Senpai cannot ground the answer. The teacher can pin an anonymized
  explanation to the class board.
- A class is **name, grade, medium, board**. It has no single subject; chapters
  bring their subject through assignments.
- **Assignment is the publish gate.** There is no draft state.
- A student upload is **personal practice immediately**. The teacher can see it;
  class sharing needs approval.
- One chapter record can be assigned to several classes.
- Admin is an internal operator for the pilot; the admin UI is later.

## Generation order

1. Paste the global prompt from `stitch-global.md` §3 once.
2. Generate **student home, assigned chapter** (`H1` in `student-screens.md`).
3. Generate the lesson chain: question/listening, partial feedback, model and
   read-back, typing, mic denied.
4. Generate the held completion card and the session report.
5. Generate login/join, upload, and the doubt screens.
6. Generate the teacher flow: studio, create class, class detail, upload,
   review, chapter editor, assign, student/session, doubt board.
7. Generate the cross-surface screens: signup, expired code, account, 404,
   offline, loading, error. X-01 and X-03 reuse A1 and A2.
8. Leave the admin console, chat, payments, parent dashboard, and leaderboard
   out of the pilot.

Coverage: 19 student frames + 12 teacher frames + 7 unique cross-surface
frames = 38 unique screens at the 9 Dec 2026 inventory, plus the three
positive-feedback screens (L4a, L4b, L7a) and the three spaced-review
screens (SR1–SR3), the upload reading/check screens (U2, U3, S6 reading), and the edit-by-instruction state (S7, 13 Dec 2026) = **48 unique screens** (95 frames: 47 mobile, 48 desktop). X-01 and X-03 are the same frames as A1 and A2.
`screen-map.md` is the checklist. All 95 frames are in the shared Stitch
project.

The generated frames are references, not production code. The invariants that
must survive implementation are in `screen-map.md`: one 20px alignment grid, one
marigold action, a numbered coverage rail, the ordered-word strip, and one mic
toggle with no separate stop control.

## How to use with Stitch

- One screen per prompt. Do not ask for a flow.
- Mobile 390x844 first; desktop 1440x900 is a second pass.
- Generate one state at a time: default, empty, error, disabled, focus.
- Paste the screen prompt from the pack, then add the state you want.
- Reject any output that adds a second card, a second gold button, an
  illustration, a gradient, an emoji, or a fake navigation bar.
- Keep the generated screens as references, not production code.

## Open questions

These are deliberately not decided by the packs:

1. The grounding threshold for Senpai's in-context answer.
2. Whether `Save this doubt` is a separate control or implied by the page.
3. What the `Was this helpful?` signal changes.
4. Whether the report plays the child's audio, and whether it is opt-in.
5. Stanza-by-stanza poem read-back.
6. What happens if a teacher answers a doubt Senpai already answered.

If a generated screen forces one of these, stop and decide it in
`PRODUCT-BRIEF.md` before building the screen.
