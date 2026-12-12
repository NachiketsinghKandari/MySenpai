# Duolingo reference analysis

> **Naming superseded, 12 Dec 2026.** This is a research record. Read *The Daily Leaf* as the
> held completion card, "Tara's voice" as the tutor's voice, and Lamp & Leaf as Marigold & Ink.

Status: research record, 10 Dec 2026. Reference only — no Duolingo asset is copied into MySenpai.
Source: <https://pixlpin.com/apps/duolingo> (322 web screens, 82 flows), saved as
`docs/design/research/duolingo-reference/page.html`.
Capture: 26 images in `docs/design/research/duolingo-reference/` — 23 web, 3 mobile supplement.

## Evidence key

- **[seen]** — visible in a captured image in this folder.
- **[catalogue]** — a flow name and step count in `page.html`, but the screens are behind the
  gallery's signup wall; no pixels were obtained.
- **[external]** — public Duolingo product knowledge, not present in this capture. Treat it as a
  hypothesis to verify, not as evidence.

## Capture limit (important)

The visible web grid stops at 20 screens for a signed-out visitor. Below them it shows
“Join for Free or Login to continue.” The page payload contains 23 screen records — the 23 web
images here — but the remaining screens are walled. The screen Download button opens the same join
modal, and a direct POST to `/api/screens/download` returns
`401 {"ok":false,"error":"signin"}`. I did not create an account, guess credentials, or substitute
another source.

Every image carries a dark Pixlpin watermark bar at the bottom (`Duolingo` / `pixlpin.com`). It is
a gallery watermark, not Duolingo UI. Most web images were captured from the gallery’s `-lg`
variants at 2800×1974; `lesson-05`, `lesson-06`, and `lesson-07` were only exposed as `-sm` images
and are 960×676. The mobile images are 960×2156. Stills cannot establish sound, easing, or
duration.

Consequence: the requested **streak**, **leaderboard**, and **profile** screens are catalogued in
the page payload but were not obtainable as images. Their flow names, order, and step counts are
reported below as **[catalogue]**. The three mobile images were already preloaded in the linked
547-screen mobile entry on the same gallery; they are used only for two states the web preview does
not expose — correct-answer feedback and the speaking exercise — and are labelled as mobile.

**If a free gallery login or an export is supplied later, these are the missing captures. The
filenames are reserved; no such files exist yet.**

| Reserved filename | Flow in `page.html` | Steps |
|---|---|---|
| `streak-01-home.webp` … `streak-04-detail.webp` | `Streak` | 4 |
| `streak-05-week.webp` … `streak-09-calendar.webp` | `Maintaining streak` | 6 |
| `leaderboard-01-home.webp` … `leaderboard-03-league.webp` | `Leaderboards` | 3 |
| `leaderboard-04-status.webp` … `leaderboard-05-status-set.webp` | `Setting a status` | 2 |
| `profile-01-home.webp` … `profile-06-stats.webp` | `Profile` | 6 |
| `profile-07-user.webp` … `profile-09-user-detail.webp` | `User profile` | 3 |

---

## 0. Onboarding and placement into the first lesson

### 0.1 The sequence

The `Onboarding` flow is 13 screens; the `Completing a quiz` flow then repeats the last four
placement screens before the first exercise. The learner experiences one continuous sequence:

| # | Screen | What it asks / shows | Taps to advance |
|---:|---|---|---:|
| 1 | `onboarding-01-landing` | “The most fun way to learn languages, chess, and more.” `GET STARTED`. | 1 |
| 2 | `onboarding-02-course-picker` | Language/subject grid with learner counts. | 1 |
| 3 | `onboarding-03-loading` | “I want to learn…” with three dots. | 0 |
| 4 | `onboarding-04-hello` | “Hi there! I’m Duo!” — one Continue. | 1 |
| 5 | `onboarding-05-goal` | “Why are you learning Korean?” Seven goal cards. | 1 + 1 |
| 6 | `onboarding-06-goal-picked` | Selected card, mascot response (“Yay! Fun is my specialty!”), Continue. | 1 |
| 7 | `onboarding-07-level` | “How much Korean do you know?” proficiency list. | 1 + 1 |
| 8 | `onboarding-08-level-picked` | Selected level, mascot encouragement, Continue. | 1 |
| 9 | `onboarding-09-summary` | “Here’s what you can achieve!” three outcomes. | 1 |
| 10 | `onboarding-10-daily-goal` | 5 / 10 / 15 / 20 min, labelled Casual–Intense. | 1 + 1 |
| 11 | `onboarding-11-daily-goal-picked` | Selected goal, mascot feedback, Continue. | 1 |
| 12 | `onboarding-12-notifications` | Browser permission prompt, “I’ll remind you to practice so it becomes a habit!” | 1 |
| 13 | `placement-01-choice` | “Now let’s find the best place to start!” — Start from scratch / Find my level. | 1 + 1 |
| 14 | `placement-02-level` | Level selection with progress and mascot. | 1 + 1 |
| 15 | `placement-03-recommendation` | “Since you know some common words in Korean, you should start with Section 2!” | 1 |
| 16 | `placement-04-loading` | Dancing owl, mission statement, `LOADING…`. | 0 |
| 17 | `lesson-01-question` | First exercise. | — |

That is **13 onboarding screens, then three more placement/transition screens** (the placement
choice is shared with the end of onboarding) before the first question — 16 unique screens. Most
screens are one decision plus Continue; the goal and daily-goal screens are one selection plus
Continue. The whole setup is roughly 19–22 taps.

### 0.2 What the onboarding is doing

- **It installs a goal before it teaches.** The “why” answer is used immediately in the mascot’s
  response and later in the recommendation copy. The product can refer back to a reason the learner
  chose.
- **It installs a daily commitment.** The four time options are labelled `Casual`, `Regular`,
  `Serious`, `Intense` — identity words, not just minutes. Choosing “20 min / day” is choosing to be
  an intense learner.
- **It installs a cue.** The notification permission is requested at the end of setup, after the
  learner has invested in the goal, level, and daily target. The copy is habit-framed, not
  loss-framed: “I’ll remind you to practice so it becomes a habit!”
- **It removes the blank page.** Placement gives a starting section, so the first lesson is not
  “where do I begin?” The recommendation is specific (“Section 2”), and the loading screen gives
  the product a moment to “build” the lesson.
- **It hands off directly to a question.** There is no home dashboard, no tour, and no empty state
  between setup and the first exercise. The first lesson starts inside the onboarding momentum.

### 0.3 The progress bar

The onboarding uses the same unlabelled green bar as the lesson: it grows screen by screen, with no
step count and no percentage. It says “you are moving,” not “you are on step 7 of 13.” The bar
starts after the landing page and is nearly full by the placement choice.

### 0.4 The MySenpai correction

MySenpai is teacher-led and should not run a 13-screen acquisition funnel. The calm equivalent is a
short, honest setup:

1. **Chapter** — already assigned by the teacher; show the title, the six questions, and the due
   date.
2. **Voice check** — one microphone test, with a typed fallback; no permission theatre.
3. **One goal sentence** — “Say all six points in your own words,” not a menu of identity labels.
4. **First card** — start the recitation immediately; no dashboard, no level test, no daily-minute
   contract.

Keep the **hand-off directly into the first question**. Refuse the level test, the daily-minute
commitment, the notification prompt before value, and the 13-screen length.

---

## 1. Lesson loop

### 1.1 The order that is actually visible

The web flow (`Completing a quiz`, 25 catalogued steps) and the accessible screens give this
sequence:

1. **Placement hand-off.** A loading screen with the mascot and the mission statement
   (`placement-04-loading.webp`) sits between the level recommendation and the first exercise.
   It is a deliberate beat: the learner has chosen a level, and the product “goes away” to build
   the lesson. The gallery’s `Onboarding` and `Completing a quiz` flows overlap by four screens
   here; the learner experiences one continuous sequence, not a repeat.
2. **Exercise prompt.** A short imperative at the top: “Write this in English”
   (`lesson-01-question.webp`), “Fill in the blank” (`lesson-03-incorrect.webp`), “Select the
   correct meaning” (`lesson-04-multiple-choice.webp`), “Select the matching pairs”
   (`lesson-05-correct-match.webp`).
3. **Answer construction.** The learner taps word chips into sentence slots, taps one of three
   options, or taps two matching tiles. No keyboard is required in the captured web exercises.
   The multiple-choice screen adds a heart counter (`5`).
4. **Check.** A bottom-right button. It is disabled and grey until the answer is complete, then
   green. This is a commitment gate: the learner cannot “accidentally” submit by tapping a word.
5. **Feedback.** A full-width sheet replaces the bottom bar and keeps the exercise visible above.
   Incorrect: pink sheet, red X, “Correct solution:”, the corrected sentence, “Meaning:”, a red
   `CONTINUE`, and `TOO EASY / TOO DIFFICULT / REPORT` links (`lesson-03-incorrect.webp`).
   Correct: light-green sheet, green check, “Amazing!”, “Meaning:”, the translation, and a green
   `CONTINUE` (`lesson-03-correct-mobile.webp`, mobile layout).
6. **Continue.** A single explicit button. The sheet persists until it is pressed; no swipe or
   timer is shown. The next exercise replaces the current one.
7. **Repeat.** The progress bar advances between items, not with each tap.
8. **Lesson Complete.** A summary card with `TOTAL XP 20`, `GREAT 92%`, `REVIEW LESSON`, and
   `CONTINUE` (`lesson-06-summary.webp`).
9. **Celebration transition.** The owl flies over a path of checkmarked coins with confetti
   (`lesson-07-confetti.webp`). This is the only confetti frame in the captured lesson.

### 1.2 How many taps

| Exercise | Answer taps | Confirm | Continue | Total |
|---|---:|---:|---:|---:|
| Translate with word bank | 8 word chips | 1 (`CHECK`) | 1 | **10** |
| Fill in the blank | 1 chip | 1 (`CHECK`) | 1 | **3** |
| Multiple choice | 1 option | 1 (`CHECK`) | 1 | **3** |
| Matching pairs | 10 (5 pairs × 2) | 0 (auto after last pair) | 1 | **11** |
| Speak after model (mobile) | 1 mic start / 1 stop | 0 | 1 | **3** |
| Skip | 1 | — | — | **1** |

The loop is deliberately under ten taps for most items. The word-bank item is the expensive one,
and it is still only “tap eight words, check, continue.”

### 1.3 Where feedback lands and how progress is shown

- **Feedback** lands at the **bottom of the exercise**, not on a separate page. The exercise stays
  visible, so the correction is tied to the thing the learner just did. The sheet occupies roughly
  the bottom 30%: 29.8% of the web incorrect screen, 28.5% of the mobile correct screen.
- **Progress** is a single green bar across the top, with no fraction, no percentage, and no XP
  during the lesson. The bar is the only persistent “you are moving” signal. It advances between
  exercises, not per tap. On the multiple-choice item, the only number on screen is the heart
  count (`5`), which is a resource, not progress.
- **Exit and skip** are deliberately quiet: `X` at top left, gear at top left, `SKIP` as an outline
  button at bottom left. The primary action is always bottom right (web) or full width (mobile).
- **No scrolling** is visible on the captured exercise screens. The question, the answer surface,
  and the action fit in one viewport; the feedback sheet is the only thing that appears over it.

### 1.4 What the loop teaches by its shape

The loop is a **commitment → release** rhythm: choose an answer, lock it with Check, receive the
verdict, release with Continue. That is why it feels fast even when the content is hard. The
learning is sandwiched between two small decisions, and the learner is never asked to sit with an
open-ended problem.

The cost is that the learner cannot audit progress during the lesson. The bar says “moving,” not
“four of six.” The detailed accounting is deferred to the summary, where it arrives as XP and a
percentage — a score, not a record of what was said.

---

## 2. Correct-answer feedback

In this capture the web preview exposes the **incorrect** state but not the correct state. The
correct state below is from the mobile entry (`lesson-03-correct-mobile.webp`); the layout is
mobile, but the copy and colour logic match the same design system. Do not treat its pixel
measurements as web specs.

| Property | What the capture shows |
|---|---|
| **Timing** | The captured state is the result of `CHECK`; no intermediate “submitting” state is shown. The sheet stays until `CONTINUE`. |
| **Placement** | Bottom sheet, over the lower third; the exercise remains visible above. |
| **Colour** | Light green wash `#E2FEC0`, lime button `#78CB3D` with a darker bottom edge, dark text `#171717`, green check in a pale circle. Incorrect uses rose `#F9E0E0` and coral `#EB5A52`. |
| **Motion** | The sheet is a bottom layer, consistent with a slide-up; the matching screen shows a matched pair glowing green with sparkles (`lesson-05-correct-match.webp`); the lesson end has confetti. A still cannot establish duration or easing. |
| **Sound** | Not observable in a still. Duolingo’s correct/incorrect chimes are part of the product, but this capture makes no claim about their pitch or length. |
| **Copy length** | Correct: one praise word (“Amazing!”), one label (“Meaning:”), one short sentence (“I would like a pizza.”), one button. Incorrect: two labels, the full corrected sentence, the meaning, one button, three feedback links. |
| **What is celebrated** | The answer and its meaning. The check mark, the green wash, and the translation all point at the sentence, not at the child. |
| **What is not celebrated** | No XP popup, no streak animation, no leaderboard delta, no confetti per answer. The per-answer celebration is contained; the big celebration is saved for lesson completion. |

### 2.1 The praise is generic; the correction is specific

“Amazing!” is a generic praise word. What makes the sheet useful is the line below it: the meaning
of the sentence the learner just produced. The incorrect sheet is better still: it never says
“wrong”; it says “Correct solution:” and shows the whole corrected sentence plus its meaning. The
learner can compare the two sentences without being told they failed.

That is the transferable pattern: **specific correction, contained affect**. The praise word is
the weak part; the correction is the strong part.

### 2.2 The colour split is doing moral work

Green is success, rose is correction. The incorrect sheet is not pure red; it is a pink wash with
a coral button. It reads as “attend to this,” not “alarm.” The red X is the only hard stop. This is
a more humane split than a red error page, but it still uses colour to tell the child how to feel
before they have read the sentence.

MySenpai already has a better semantic split: jade for landed, mustard for not yet, vermilion for
recording/error. The Duolingo lesson is to keep the correction in place and keep the affect low, not
to import the green/rose pair.

---

## 3. Lesson complete and streak extended

### 3.1 The summary screen

`lesson-06-summary.webp` is the whole completion surface:

- “Lesson Complete!” in gold, centred, with the mascot above.
- Two stat cards: **TOTAL XP 20** (gold) and **GREAT 92%** (green).
- `REVIEW LESSON` as a low-emphasis outline button; `CONTINUE` as the green primary.

There is no time, no streak, no words-learned count, and no next-step sentence on this screen.
The two numbers are the entire story: how much currency was earned, and how well the learner did.
“GREAT” is a grade label attached to a percentage; the screen is a report card in miniature.

### 3.2 The celebration transition

`lesson-07-confetti.webp` shows the owl flying above a path of checkmarked coins, with blue confetti
and a large circular check control. This is a separate animated beat after the summary, not a
per-answer effect. The captured frame is mid-animation; it is evidence of the *idea* (a travel
metaphor, coins, confetti), not of the timing.

### 3.3 Streak extended: not on this screen

The captured summary does **not** show a streak. The streak extension is likely in the
`Finishing a lesson` flow (6 steps) or the `Completing a lesson` flow (19 steps), both
**[catalogue]** and both behind the wall. The gallery’s `Completing a lesson` flow starts at the
shared home hub (`VVQ`), which suggests the streak beat is part of the post-lesson return to the
path, not the summary card itself. Do not quote a “streak extended” animation from this capture;
it was not seen.

What the capture does show is the **shape of the reward**: XP and accuracy are batched at the end,
after the work, and the celebration is a separate transition. Duolingo does not interrupt the
lesson with the big reward; it saves it.

---

## 4. Streak

### 4.1 What the gallery catalogues

| Flow | Steps | What the graph shows |
|---|---:|---|
| `Streak` | 4 | Shared home hub → `A62` → `A63` → `A64`. `Nudging a friend` branches from `A63`. |
| `Maintaining streak` | 6 | Shared home hub → `VX0` → `VX1` → `VX2` → `VX3` → `VX4`. |
| `Nudging a friend` | 3 | Branches from the streak flow; a social pressure path. |

The shared first screen (`VVQ`) appears at the start of `Completing a lesson`, `Maintaining streak`,
`Leaderboards`, and `Profile`. In the gallery’s graph, the streak is a **destination from the home
hub**, not a bottom-nav tab. It is a sheet/flow you enter, look at, and leave.

### 4.2 The one streak visual that was captured

`onboarding-14-widget-mobile.webp` shows a purple home-screen widget with the owl, a filled orange
flame, and the number `1`. This is the streak as an **ambient identity object**: it lives outside
the app, on the phone’s home screen, and it is a character-like flame with a count. It is exactly
the object MySenpai’s design contract rejects: filled, orange, eyed, and designed to be missed.

### 4.3 The mechanics (external; not visible here)

Duolingo’s public model is a **daily** streak: one completed lesson on a calendar day extends it.
The streak detail is a calendar-like history of marked days; a missed day breaks the chain; a freeze
can preserve it; a repair can restore it. The copy is built on loss aversion (“don’t lose your
streak”), and the widget/notification puts the flame in front of the learner between sessions. These
are well-known product mechanics, but they are **[external]** to this capture. The flow names
“Maintaining streak” and “Nudging a friend” are consistent with that model; the calendar itself was
not seen.

### 4.4 Why the daily unit is wrong for MySenpai

A daily chain assumes the learner controls their device and their calendar. In a school context:

- a shared phone, a wedding, an exam, or an illness can break the chain for reasons the child
  cannot control;
- the social cost lands on the child (a teacher’s remark, a parent’s scolding), not just on a
  private number;
- a 10-month school year guarantees breaks; the chain is designed to be lost.

MySenpai’s weekly model is the right correction: five school days, weekends rest, one completed
recitation counts, the teacher can exclude exam/festival weeks, and a missed week resets silently.
The gallery supports the *shape* (a streak detail reached from home) but not the daily unit.

---

## 5. Leaderboard and leagues

### 5.1 What the gallery catalogues

| Flow | Steps | What the graph shows |
|---|---:|---|
| `Leaderboards` | 3 | Shared home hub → `TA8` → `TA9`. |
| `Setting a status` | 2 | Branches from `TA9`; the league screen is also a social status surface. |

The leaderboard is two screens deep from the home hub, and it has a social-status branch. That is
not a pure ranking table; it is a social room with a rank attached.

### 5.2 The mechanics (external; not visible here)

Duolingo’s league is a weekly cohort of roughly 30 learners, ranked by XP earned that week. The top
band promotes, the bottom band demotes, and the cohort resets every week. The exact cohort size and
cutoffs vary; the capture does not show them. What matters for the analysis is the structure:
**rank is public, relative, weekly, and earned by volume of activity**, not by the quality of a
spoken answer.

### 5.3 How it tries to avoid shaming — and where it fails

It tries:

- cartoon league names and tier badges make the rank feel like a game, not a report card;
- promotion is framed as a goal, and the weekly reset gives everyone a fresh start;
- the bottom band is a “demotion zone,” not a public failure list;
- the top of the cohort gets the visibility; the middle can ignore it.

It fails for a school:

- **Public rank is public comparison.** A Class 6 child can see, weekly, that they are near the
  bottom of a named group of classmates.
- **XP measures volume, not learning.** The cheapest way to gain XP is to repeat easy items, not
  to attempt a hard sentence aloud.
- **Promotion is fixed-sum.** If ten promote, the rest do not; one child’s success is another’s
  non-promotion.
- **The cohort is not chosen.** A strong class makes a good child look average; a weak class makes
  a quiet child look successful.
- **The reset is merciful but endless.** A bad week is erased, but the treadmill never stops.
- **The status branch adds a second social surface.** A learner can present a status next to a
  rank; the profile becomes a performance.

### 5.4 What MySenpai should do instead

No student leaderboard. The teacher sees a roster sorted by need, with names, points said, and last
recitation; the class board is off by default, and when a school asks for it, it shows participation
without order or counts. The class compares to its own last week, never to another class by name.
The child sees only their own report and the teacher’s note.

---

## 6. Accuracy and completion stats

### 6.1 What is displayed

The captured summary displays exactly two stats:

| Stat | Display | What it measures |
|---|---|---|
| `TOTAL XP` | `20`, gold card | Currency earned by completing the lesson; a volume proxy. |
| `GREAT` | `92%`, green card | Accuracy: share of answers judged correct. A grade. |

The screen does **not** show time, hints used, points said, words attempted, or which items were
missed. The detailed accounting is elsewhere (the `Profile` and `Finishing a lesson` flows, both
**[catalogue]**).

### 6.2 What the profile flows imply

The gallery catalogues `Profile` (6), `User profile` (3), and `Profile, achievements and friends`
(5). The profile branches into avatar creation and friend/invite flows, so it is an identity and
social hub, not a learning record. **[External]** Duolingo’s profile also carries total XP, streak,
league tier, courses, followers, and achievements; a separate statistics screen carries accuracy,
time, and lesson counts. The capture’s summary confirms the vocabulary: XP and accuracy are the
headline numbers; the rest is secondary.

### 6.3 What is hidden

- **What the child actually said.** The summary says 92%, not which sentence was strong or which
  point was missed.
- **How much help was used.** Hints, retries, and skips are not on the summary.
- **Effort and difficulty.** A 92% on an easy set and a 92% on a hard set look identical.
- **The teacher’s judgment.** The app’s number is the only verdict on screen.
- **Time on task.** Not on the summary; if it exists elsewhere, it is a proxy, not learning.

### 6.4 The MySenpai correction

A report is a field note, not a dashboard:

- `5 of 6 points said` — a fraction of the real task, not a percentage grade;
- the matched phrase under each point, so the claim is checkable;
- one next step, written as a sentence to rehearse;
- the teacher’s one-line note;
- no XP, no league, no time, no percentile.

If a number is needed, use the real unit: points said, hints used, questions answered. A fraction
is information; a percentage is a judgment.

---

## 7. System design: why the loop works

Duolingo is not “fun” by accident. It runs a tight habit loop and hides the learning inside it.

### 7.1 Goal

Onboarding asks why the learner is studying and how much time they will commit
(`onboarding-05-goal.webp`, `onboarding-10-daily-goal.webp`). The answers are not neutral: they set
a daily target and a reason the product can refer back to. The learning path then gives a visible
next node, so there is always a concrete goal within reach.

### 7.2 Cue

Three cues are installed before the first lesson:

- the notification permission prompt, framed as “I’ll remind you to practice so it becomes a habit!”
  (`onboarding-12-notifications.webp`);
- the home-screen widget, which puts the flame and the owl outside the app
  (`onboarding-14-widget-mobile.webp`);
- the streak/league reset, which creates a recurring appointment.

The cue is not “learn Korean.” It is “don’t lose the thing you have built.”

### 7.3 Action

The action is the smallest unit that can be rewarded: tap a word, tap an option, match two tiles,
say one phrase. The captured items take 3–10 taps and show no timer. The action is deliberately
below the threshold of “I need to sit down and study.”

### 7.4 Variable reward

The reward stack is layered:

- **XP** — a currency that always increases (`TOTAL XP 20`);
- **accuracy** — a grade that varies (`GREAT 92%`);
- **streak** — a chain that can be lost;
- **league rank** — a relative position that changes weekly;
- **confetti** — the lesson-end celebration; Duolingo also uses chests with hidden contents, but no
  chest is in this capture.

The variability is the engine. The learner cannot predict exactly how much XP, whether the chest
will be good, or where they will land in the league. The accuracy number is the truthful part; the
rest is synthetic or relative.

### 7.5 Investment

The learner invests in:

- the streak (a chain that would be costly to lose);
- the profile (avatar, courses, achievements, followers);
- the league (a weekly social position);
- the learning path (visible progress that would be abandoned).

Investment turns a session into an identity: “I am a person with a 47-day streak,” not “I did a
lesson.” That identity is what brings the learner back when the content is not compelling.

### 7.6 The named mechanics

The rows below combine what the capture shows with known product structure. Where a mechanic is not
in the images, it is a hypothesis for verification, not a visual finding.

| Mechanic | Where it appears | Effect |
|---|---|---|
| Goal gradient | The top progress bar fills toward the end | The closer the end, the more effort the learner invests. |
| Completion bias | `CHECK` then `CONTINUE` | Two small completions per item; the loop feels finished, then reopens. |
| Loss aversion | Daily streak, flame widget | A loss is felt more than an equivalent gain; the chain becomes a possession. |
| Social comparison | Weekly league, promotion/demotion | Rank is relative; the learner watches the group, not the material. |
| Variable ratio | Chests, XP bonuses, league outcomes | Unpredictable rewards produce persistent behaviour. |
| Identity | Profile, streak, league tier | The learner becomes “a Duolingo person”; switching costs rise. |
| Scarcity | Hearts/energy on some items | A mistake has a resource cost; the learner becomes cautious. |
| Personalization | “Why are you learning Korean?”, level placement | The product appears to know the learner; the commitment feels chosen. |
| Sunk cost | Streak, profile, path | Past investment makes quitting feel like wasting work. |
| Zeigarnik | A path with a visible next node | An unfinished sequence is remembered and pulled at. |

### 7.7 What actually makes it work

The loop is short, the reward is immediate, the progress is visible, and the identity accumulates.
The learning is real, but it is not the thing the loop optimizes. The loop optimizes **return**:
a cue brings the learner back, a tiny action produces a reward, and the investment makes the next
return more likely.

That is the part MySenpai must be careful with. The skeleton is usable; the reward layer is not.
Replace the variable reward with a **predictable, truthful** reward — the exact point that landed,
in the child’s own words — and the loop stops being a slot machine and starts being a lesson.

---

## 8. What MySenpai should borrow, adapt, or refuse

**Constraints applied below:** grades 1–10; teacher-led; calm; no shame; no chat; no XP or levels;
the streak counts weeks, not days; the class board is off by default. Borrow mechanics, not the
visual language: no Duolingo green, owl, flame character, emoji, or 3D button enters the product.

### 8.1 Borrow (keep the shape, change the surface)

| Duolingo pattern | Evidence | MySenpai use |
|---|---|---|
| One decision per screen | Onboarding screens each ask one question | A four-step setup: chapter, goal, voice check, first card. No dashboard before the first question. |
| Linear progress as movement | Top bar in every lesson | A quiet progress rail on the recitation deck; no percentage, no XP. |
| Immediate correction in place | Incorrect sheet shows the corrected sentence and meaning | `Not yet` + the missing point + the exact phrase the child could say; keep the card visible. |
| A single explicit continue | `CONTINUE` after every feedback | One clear “Next card” action; no auto-advance while the child is reading. |
| Low-emphasis skip/exit | `SKIP` outline, `X` top left | A quiet “Not now” and a close control; never a red button. |
| One completion summary | `Lesson Complete!` with two stats | *The Daily Leaf*: one headline, points said, one next step. |
| Placement before the first lesson | Start from scratch vs find my level | Teacher assigns the chapter; the child chooses “warm-up” or “start,” never a public level. |
| Voice with a fallback | Mobile speaking screen, “CAN’T SPEAK NOW” | Mic first, large target, typed/chip fallback always visible; no penalty for using it. |
| A cue tied to a real commitment | Notification prompt at the end of setup | One teacher-triggered assignment reminder, 5–7pm, no streak guilt. |

### 8.2 Adapt (keep the intent, remove the pressure)

| Duolingo pattern | Conflict with MySenpai | Calm equivalent |
|---|---|---|
| Daily streak / flame / freeze | Daily loss frame; punishes shared devices, exams, festivals; purchasable repair | Weekly streak: 5 school days, weekends rest, one completed recitation counts, teacher-excluded weeks, silent reset, longest streak as a record. |
| Streak calendar (month grid) | A month of empty days reads as failure | Week strip only, plus last week’s shape; no red, no “missed” label. |
| Level placement / public level | A child labelled “Section 2” in front of a class | Teacher chooses the chapter; the child’s starting point is private; no level badge. |
| Accuracy percentage / “GREAT” | A grade, not a record; invites stopping at “passing” | `5 of 6 points said`, with the matched phrase under each point. |
| XP / currency | No XP/levels by product decision; a synthetic number crowds out the real one | Points said, hints used, questions answered; no currency. |
| Per-answer celebration | One celebration per chapter is the contract; per-answer confetti inflates affect | A single point chip flips to jade `Said it`; the one big celebration is *The Daily Leaf*. |
| Profile as identity hub | Avatar, followers, league, achievements create a social self to maintain | A field-note report: own points, hints, next step, teacher’s note; no followers. |
| League / promotion / demotion | Public rank, fixed-sum, XP volume, class comparison | Teacher-only roster sorted by need; class board off by default; aggregate vs own last week. |
| Hearts / energy | Scarcity turns a mistake into a resource loss; a child may stop trying | No lives; hints are free; a wrong answer costs nothing but the correction. |
| Status / friends / chat | No chat, no social graph; the teacher is the relationship | No status, no friend list, no DMs; the teacher sees the work. |

### 8.3 Refuse (the mechanics that conflict)

| Mechanic | Why it conflicts | What to do instead |
|---|---|---|
| Daily streak and loss framing | The child does not control the calendar; the social cost is real | Weekly streak, rest days, silent reset, no countdown. |
| Streak freeze / repair purchase | Turns a school record into a consumable; the child cannot pay | Teacher can mark an exam/festival week; no purchase. |
| XP and levels | Synthetic currency; no product decision supports it; invites comparison | Points said and hints used, in the real unit. |
| Leaderboards, leagues, promotion | Public rank; fixed-sum; measures volume, not learning; shames the bottom | Teacher-only need-based roster; class board off by default. |
| Hearts / energy | Scarcity punishes attempts; a child learns to avoid hard items | No lives; help is free. |
| Character mascot / emoji icons | The teacher is the promise-holder; the tutor is a voice and a seal | Tara’s voice and the vermilion seal; no face, no emoji. |
| Saturated green/blue, 3D buttons | Lamp & Leaf is paper, ink, jade, gold, one vermilion stamp | Tokens from `app/src/learn.css`; the button ledge is 3px gold/jade. |
| “Amazing!” as the feedback | Generic praise trains indifference; it is not evidence of learning | `Said it.` + the matched words; `Not yet.` + the missing point. |
| Accuracy as a percentage grade | A percentage is a judgment; it hides what was said | A fraction of points, with the phrase. |
| Guilt notifications / “we miss you” | A fictional obligation on a shared device; manipulative | One assignment reminder from the teacher’s task; no persona. |

### 8.4 The one-sentence rule

**Borrow the loop, refuse the ledger.** Duolingo’s loop — cue, tiny action, immediate feedback,
visible accumulation — is a good teaching shape. Its ledger — XP, daily streak, league rank,
accuracy grade — is an engagement economy that MySenpai should not put on a child’s desk.

---

## 9. The ten sharpest findings

1. **The lesson is a commitment → release loop.** `CHECK` locks the answer; `CONTINUE` releases
   the learner. Two taps of ceremony per item, 3–10 taps total.
2. **Feedback is in context, at the bottom, and never says “wrong.”** It shows the corrected
   sentence and its meaning; the child compares, rather than being told they failed.
3. **Correct feedback is one praise word plus the meaning.** The celebration is contained; the
   confetti is saved for the end.
4. **Completion is where the numbers arrive.** `TOTAL XP 20` and `GREAT 92%` are batched at the
   end, after the work, as a miniature report card.
5. **The progress bar is the only live score.** No fraction, no XP during the lesson; the learner
   knows they are moving, not how much they have actually said.
6. **Onboarding is a commitment funnel.** Goal, level, daily minutes, notification permission, and
   placement are collected before the first question; the product knows the learner before it
   teaches them.
7. **The streak is a daily loss-aversion object.** The flame lives on the home-screen widget, not
   just in the app; the flow branches into “Nudging a friend,” so the chain is social too.
8. **The league is a fixed-sum weekly XP race.** Public rank, promotion/demotion, and a reset; it
   measures volume of activity, not the quality of a spoken answer.
9. **The profile is an identity hub, not a learning record.** Avatar, friends, league, and
   achievements are the investment surface; accuracy and time are secondary.
10. **The system works because the reward is immediate and the identity accumulates.** MySenpai can
    keep the skeleton only if it replaces the variable reward with truthful specificity and the
    loss frame with a weekly floor.

---

## 10. File index

All images are in `docs/design/research/duolingo-reference/`.

`lesson-NN` is the **captured sequence**, not the absolute step in the 25-step `Completing a quiz`
flow. Gated steps sit between `lesson-04` and `lesson-05`, and between `lesson-05` and `lesson-06`;
the numbering follows what is visible, not what is missing.

| File | Flow / step | What it shows |
|---|---|---|
| `onboarding-01-landing.webp` | Onboarding 1 | Marketing landing page, “The most fun way to learn languages, chess, and more.” |
| `onboarding-02-course-picker.webp` | Onboarding 2 | Language/subject grid with learner counts. |
| `onboarding-03-loading.webp` | Onboarding 3 | “I want to learn…” loading state. |
| `onboarding-04-hello.webp` | Onboarding 4 | Mascot hello, single Continue. |
| `onboarding-05-goal.webp` | Onboarding 5 | “Why are you learning Korean?” seven goal cards. |
| `onboarding-06-goal-picked.webp` | Onboarding 6 | Selected goal, mascot response, Continue enabled. |
| `onboarding-07-level.webp` | Onboarding 7 | Proficiency question. |
| `onboarding-08-level-picked.webp` | Onboarding 8 | Selected level, mascot encouragement. |
| `onboarding-09-summary.webp` | Onboarding 9 | “Here’s what you can achieve!” three outcomes. |
| `onboarding-10-daily-goal.webp` | Onboarding 10 | 5/10/15/20 min daily goal, labelled Casual–Intense. |
| `onboarding-11-daily-goal-picked.webp` | Onboarding 11 | Selected daily goal, feedback. |
| `onboarding-12-notifications.webp` | Onboarding 12 | Browser notification permission, “I’ll remind you to practice so it becomes a habit!” |
| `placement-01-choice.webp` | Onboarding 13 / Placement 1 | “Start from scratch” vs “Find my level.” |
| `placement-02-level.webp` | Placement 2 | Level selection with progress and mascot. |
| `placement-03-recommendation.webp` | Placement 3 | “Since you know some common words in Korean, you should start with Section 2!” |
| `placement-04-loading.webp` | Placement 4 | Dancing owl + mission statement, “LOADING…”. |
| `lesson-00-speaking-mobile.webp` | Lesson (mobile) | “Repeat after Falstaff,” blue mic, waveform, “CAN’T SPEAK NOW.” |
| `lesson-01-question.webp` | Lesson 1 | “Write this in English,” Korean phrase, 8-chip word bank, disabled Check. |
| `lesson-02-answer.webp` | Lesson 2 | Three chips placed, remaining bank dimmed, Check enabled. |
| `lesson-03-incorrect.webp` | Lesson 3 | Pink correction sheet: “Correct solution:”, corrected sentence, meaning, Continue, feedback links. |
| `lesson-03-correct-mobile.webp` | Lesson 3 (mobile) | Green correction sheet: “Amazing!”, meaning, Continue. |
| `lesson-04-multiple-choice.webp` | Lesson 4 | “Select the correct meaning,” 3 options, 5 hearts, disabled Check. |
| `lesson-05-correct-match.webp` | Lesson 5 | Matching pairs with a green glowing, sparkling match. |
| `lesson-06-summary.webp` | Lesson 6 | “Lesson Complete!”, TOTAL XP 20, GREAT 92%, Review/Continue. |
| `lesson-07-confetti.webp` | Lesson 7 | Owl over checkmark coins and confetti. |
| `onboarding-14-widget-mobile.webp` | Mobile widget | Purple home-screen widget with owl, orange flame, and “1.” |
| `page.html` | — | Saved gallery HTML with the 82-flow payload. |

## 11. What is not in this record

- The web **correct-answer** sheet (only the mobile variant was available).
- The **streak calendar** and **streak detail** screens.
- The **leaderboard/league** screens, cohort size, rank bands, and promotion/demotion visuals.
- The **profile/statistics** screens.
- Any sound, animation duration, or haptic behaviour. Stills cannot establish them.
- Any claim about Duolingo’s internal metrics or A/B results.

Those gaps are the reason the doc marks sections **[catalogue]** and **[external]** rather than
presenting them as visual evidence. The analysis is complete for the flows that were capturable;
the missing flows should be added when a gallery login or export is available.
