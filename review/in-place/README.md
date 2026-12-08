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

- Every point is matched **exactly** on its content words, against the chunk label, its child-facing `spoken` wording, or an authored `accepts` variant. There is no bag-of-words credit for a different content word.
- Fillers and small grammar slips are not corrected. `um`, `uh` and `like` are extra words between the point's words, and `same_word` treats plural, tense and "-ing" forms as the same word: *"plants makes their own food"* still counts.
- Content remains strict: *"industries are near home"* does not pass for *"small industries are attached to home"*, and *"glow and produce light"* does not pass for *"give out light"*.
- A deviation is corrected **on that point only**. Tara does not say "almost" or "say it exactly" and does not read the point cold; she echoes the child's own words and nudges the next few:
  - Child: *"industries are near home"* → Tara: **"Small industries are attached to home."**
  - The first divergence is the missing *"small"*, so the correction is the full point once. The child repeats it; it turns green and the lesson continues from the next missing point.
- A retry gets a distinct line instead of repeating the same one. For a point too short to lengthen, it says the full point; if that would be identical, it uses the existing model line. The voice path never drops the correction as a duplicate.
- Correct points stay green. A near miss is yellow. A contradiction or wrong comparison side is red.
- Once every point is exact, the question closes with a full-answer read-back: the card shows the question and the whole answer, and each word is underlined as Tara says it. If more than half the points needed correction, the same card asks for one repeat; a capped answer always gets the repeat.
- "I don't know" and stalled turns model only the next point. The cue questions are no longer spoken; every correction is the point's own words.
- Corrections stop after three asks. The point is carried to the report as practice instead of looping.
- The live rail shows every encountered point with its state, for all question types.
- Report weak spots are links to `/learn/<chapter>?q=<question>`, which scrolls to and highlights that answer.
- Per-point state and correction attempts are stored on `question_progress`.

## Correction voice

The first revision of this branch said *"Almost. Say it exactly: …"*. That wrapper is gone. The correction is now a short overlapping recast:

| Child says | Tara says | What happens |
| --- | --- | --- |
| *industries are near home* | **Small industries are attached to home.** | The leading "small" is missing, so Tara says the full point once |
| *plants make meal for themselves* | **Plants making their own food.** | Echoes "plants", completes the child-facing point |
| *luminous objects glow and produce light* | **Objects give out light.** | Echoes "objects", nudges only the missed clause |
| *industries are near home* (again) | **Say it with me: small industries are attached to home.** | The retry is a distinct line, so the repeated-line guard does not drop it |

The recast is bare: no "almost", no "say it exactly", no question mark. It is sentence-cased and ends with a stop. The overlap is taken from words the child actually said; the nudge starts at the first content word that differs. If the first content word is missing, there is no earlier word to overlap, so Tara says the full point once.

A grammar slip is not a correction. *"Plants makes their own food"* lands the point, and *"plants make meal for themselves"* is nudged only on the content word (*meal* → *food*), not on *make* → *making*.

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

- `cd api && .venv/bin/python -m pytest -q` — 416 passed
- `cd app && npm test` — 59 passed
- `cd app && npm run build` — passes
- `node .opencode/skills/interface-craft/scripts/audit-ui.mjs` — 0 hard bans, 0 un-authored tells
- `python3 scripts/smoke.py --base http://127.0.0.1:8010` — 7/7 PASS
- End-to-end WS: *"plants make their own meal"* → **"Plants making their own food."**; the same answer again → **"Say it with me: …"**; the exact point → next cue.
- End-to-end WS: a full answer with *"um"*, *"uh"* and *"plants makes their own food"* → **"That's right — you explained it fully."**
