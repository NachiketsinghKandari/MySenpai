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
- A deviation is corrected **on that point only**. Tara does not say "almost" or "say it exactly" and does not read the point cold; she echoes the words the child already said and nudges the next few. When the point's first content word is missing there is no earlier word to echo, so she says the full point once:
  - Child: *"industries are near home"* → Tara: **"Small industries are attached to home."**
  - The first content word *"small"* is missing, so the correction is the full point once. The child repeats it; it turns green and the lesson continues from the next missing point.
- A retry is the point's own words spoken again, not a different sentence. The nudge grows on each retry when the point is long enough; when it cannot grow, the full point is said once more. The repeat is still voiced because the voice path bypasses the duplicate-line guard for it.
- Correct points stay green. A near miss is yellow. A contradiction or wrong comparison side is red.
- Once every point is exact, the question closes with a full-answer read-back: the card shows the question and the whole answer, and each word is underlined as Tara says it. If more than half the points needed correction, or the child took more than max(2, points/2) turns, the same card asks for one repeat; a capped answer always gets the repeat.
- "I don't know" and stalled turns model the next point's own words. A stall that is a prefix of the model answer continues the answer instead (see Continuation). The cue questions are no longer spoken; every correction is the point's own words or a continuation of the child's sentence.
- Corrections stop after three asks (MAX_CORRECTION_ASKS = 3). The point is carried to the report as practice instead of looping.
- The live rail shows every encountered point with its state, for all question types.
- Report weak spots are links to `/learn/<chapter>?q=<question>`, which scrolls to and highlights that answer.
- Per-point state and correction attempts are stored on `question_progress`.

## Correction voice

The first revision of this branch said *"Almost. Say it exactly: …"*. That wrapper is gone. The correction is now a short overlapping recast:

| Child says | Tara says | What happens |
| --- | --- | --- |
| *industries are near home* | **Small industries are attached to home.** | The leading "small" is missing, so Tara says the full point once |
| *plants make meal for themselves* | **Make their own food.** | Echoes "make", gives the rest of the child-facing point |
| *luminous objects glow and produce light* | **Objects give out light.** | Echoes "objects", nudges only the missed clause |
| *industries are near home* (again) | **small industries are attached to home** | The retry is the point's own words again, voiced because the repeat flag bypasses the repeated-line guard |

The recast is bare: no "almost", no "say it exactly", no question mark. It is sentence-cased and ends with a stop. The overlap is taken from the words the child already said, spoken back in the point's own form (*"industry"* becomes *"industries"*), then continues with the next few words of the point. If the first content word is missing, there is no earlier word to overlap, so Tara says the full point once. The one line that carries no stop is the retry that falls back to the existing model line: it is the point's stored string, unchanged.

A grammar slip is not a correction. *"Plants makes their own food"* lands the point, and *"plants make meal for themselves"* is nudged only on the content word (*meal* → *food*), not on *make* → *making*.

### Continuation

A stall inside the model answer is not a missing point. When the child is reciting the answer — from its opening or from a later part of it — Tara continues the answer instead of restarting on a point phrase:

- Child: *"Photosynthesis is the process"* → Tara: **"Is the process in which green plants."** She echoes the child's last three words (whitespace tokens), then gives the next two content words (glue between them is included).
- An inserted filler (*"Photosynthesis is, like, the process"*) or a word of glue the child skipped does not break the match. *"Photosynthesis is the process green plants use sunlight"* (with *"in which"* dropped) → **"Plants use sunlight, carbon dioxide."**
- A later part of the answer is taken back to the opening. *"Plants use sunlight."* is a point, not the answer's start, so Tara says **"Photosynthesis is the process in which green."** Naming the next missing point would not make the answer correct. The point ladder is used only when the child's words are not in the answer at all.

Continuations are taken from the preloaded answer clip: the first echoed word through the last continuation word is a byte slice of the stored PCM, so a stall costs no provider call. If the answer clip is missing or its marks are the local envelope rather than the aligned pass, the same line is synthesized live.

### Pause

A turn ends at one pause: 2.0 s for Deepgram and Sarvam, in every language. At that deadline the tutor makes one decision. If the fragment continues the model answer, it says the next few words and keeps the turn open. A finished or off-track turn is graded. A thinking pause is therefore never graded as a turn, and the same gap is nudged once: a second deadline on that gap grades it instead of repeating the ask.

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

- `cd api && .venv/bin/python -m pytest -q`
- `cd app && npm test`
- `cd app && npm run build` — passes
- `node .opencode/skills/interface-craft/scripts/audit-ui.mjs --page=<path>` — 0 hard bans, at most 2 un-authored soft tells per screen
- `python3 scripts/smoke.py --base http://127.0.0.1:8010` — 7/7 PASS
- End-to-end WS: *"plants make their own meal"* → **"Make their own food."**; the same answer again → **"make their own food"**; the exact point on its own → **"Photosynthesis is the process in which."** (a later point is taken back to the answer's opening).
- End-to-end WS: a full answer with *"um"*, *"uh"* and *"plants makes their own food"* → **"That's right — you explained it fully."**
