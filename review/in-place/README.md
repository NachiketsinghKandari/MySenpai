# In-place recitation correction — before / after

This folder records the UI and behaviour change from the 6 Dec feedback.

## Before

- After the child had most points, the tutor said **"You have all N parts. Now say the whole answer"** and then spoke/revealed the whole expected answer. The child heard the answer twice.
- Key points were credited by a 75% bag-of-words overlap and an 85% whole-answer shortcut. A near miss such as *"industries are near home"* could pass as *"small industries are attached to home"*.
- A help or stuck turn modelled the **whole answer** and opened a full read-along, even when only one point was missing.
- The live "points said" rail only existed for comparison questions, and it only showed green landed points.
- The report's weak spots were static yellow chips with no route back to the question.
- Per-chunk state was not stored, so a correction could not be tracked across turns.

## After

- Every point is matched **exactly** against the chunk label, its child-facing `spoken` wording, or an authored `accepts` variant. There is no bag-of-words credit for a deviation.
- A deviation is corrected **on that point only**:
  - *"Almost. Say it exactly: small industries are attached to home."*
  - The child repeats it; it turns green and the lesson continues from the next missing point.
- Correct points stay green. A near miss is yellow. A contradiction or wrong comparison side is red.
- Once every point is exact, the question closes immediately. There is no full retell and no whole-answer read-back.
- "I don't know" and stalled turns model only the next point.
- Corrections stop after three asks. The point is carried to the report as practice instead of looping.
- The live rail shows every encountered point with its state, for all question types.
- Report weak spots are links to `/learn/<chapter>?q=<question>`, which scrolls to and highlights that answer.
- Per-point state and correction attempts are stored on `question_progress`.

## Screenshots

Live practice rail — yellow is a deviation, green is exact:

![Live rail at 390px](recite-live-390.png)

![Live rail at 1440px](recite-live-1440.png)

Report weak spots that open the reading page at the question:

![Report at 390px](report-390.png)

![Report at 1440px](report-1440.png)

Reading page target after clicking a weak spot:

![Learn target at 390px](learn-390.png)

![Learn target at 1440px](learn-1440.png)

## Verification

- `cd api && .venv/bin/python -m pytest -q` — 394 passed
- `cd app && npm test` — 59 passed
- `cd app && npm run build` — passes
- `node .opencode/skills/interface-craft/scripts/audit-ui.mjs` — 0 hard bans, 0 un-authored tells
- `python3 scripts/smoke.py --base http://127.0.0.1:8010` — 7/7 PASS
