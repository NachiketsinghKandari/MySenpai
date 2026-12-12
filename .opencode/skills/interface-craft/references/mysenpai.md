# MySenpai: the Lamp & Leaf design constitution

> **Superseded, 12 Dec 2026.** This file is a historical record. The direction is now
> **Marigold & Ink** with a flame, no mascot, a rounded-square mic, and one `.02` paper rule.
> The decisions, tokens, and pass/fail gates are in `docs/design/DECISIONS.md`. Do not build
> from the Lamp & Leaf palette, the diya, *The Daily Leaf*, or Tara below.

This is the project-specific layer of the skill. Read it with `SKILL.md` before touching a page.
It records the direction, the tokens, the authored exceptions, and the current migration state.

The design reference is the clickable prototype, `app/public/design/index.html` (source:
`app/public/design/`; `design.css :root` holds the tokens). This file is the enforcement layer:
tokens, authored exceptions, screen rules. If the prototype and this file conflict, this file's
explicit decision wins, and the prototype should be updated.

## The product in one paragraph

MySenpai is a voice-first oral recitation tutor for Indian middle-school students. A student opens
a chapter, Tara asks one question at a time, the student speaks or types an answer, and the session
ends with a note on what landed and what to revisit. A teacher can assign a chapter and see who has
submitted. The core loop is: **chapter → question → answer → summary**. Everything else is support.

The idea is ours. The bloat is not. Keep the loop, the voice, the teacher/student relationship,
and the Indian classroom context. Remove the packaging that arrived by default.

## The direction: Lamp & Leaf

**A child's field notebook at dusk.** Not a SaaS dashboard. Not a friendly AI assistant. Not a
children's cartoon.

- The **chapter** is a path with six nodes.
- The **streak** is a diya: a small lamp the child keeps lit by showing up. It is the hero object,
  not a number in a stat strip.
- The **tutor** is a voice and a seal, not a face. No uncanny CSS portrait.
- The **recitation** is a deck of six cards. One question per card, the next card peeking at the
  bottom. Swipe up when the answer is recorded. No long conversation page, no page scroll.
- The **completion** is a newspaper front page: *The Daily Leaf*. One flash, one shutter, a small
  confetti burst, a headline about what the child said. This is the one authored celebration.
- The **report** is a field note, not a dashboard: headline, one next step, detail on demand.

The reference world is an Indian middle-school classroom: paper, ink, a teacher's red pen, a report
card, a chapter page. Not a Western startup dashboard. Not a mascot theme park. And not a tourism
poster either — do not paste in mandalas, rangoli, or auto-rickshaw clichés to signal "Indian".
The context is the classroom, not the decoration.

Cream is not the problem. The problem is cream + serif + terracotta + identical rounded cards,
which is now its own template. The exercise-book structure, the diya, the red stamp, and the real
classroom content are what make this palette ours.

## Live surface (8 Dec 2026)

All 13 pages in `app/src/pages/` are lazy-imported by `app/src/App.tsx`; there are no legacy pages.
Routes: `/login`, `/signup`, `/join`, `/join/:token`, `/`, `/learn/:chapterId`,
`/recite/:chapterId`, `/report/session/:id`, `/upload`, `/teacher`, `/teacher/upload`,
`/teacher/chapters/:id`, `/teacher/classes/:id`, `/teacher/students/:id`,
`/teacher/sessions/:id`.

The Learn surface (`LearnPage`, `RecitePage`, and their stylesheets) carries the `--lamp-*` tokens
from `app/src/learn.css` and is the closest thing to the reference. Most of the rest of the app
still runs on the legacy palette in `app/src/styles.css` and migrates screen by screen; treat it
as the "before", not the reference.

The audit's default scan does not reach these pages, because the walker does not follow
`lazy(() => import(...))`. Pass `--page=<path>` for one screen or `--all` for the whole tree.

## What stays

- **The loop.** One chapter, one question at a time, one summary.
- **The warm paper and patient tutor.** The warm paper, jade, and gold palette, the calm voice, the
  real chapter content, the key-point chips, the large primary buttons, the voice loop, and the
  "no marks, no timer" promise.
- **Tara as a voice and a seal.** One appearance per screen, maximum. The current CSS face is the
  weakest visual asset; the direction replaces it with a voice/seal, not a new mascot.
- **The teacher/student duality.** Same paper system, different jobs.
- **The real content.** Chapter titles, question counts, class names, due dates. Use them.

## What goes

- Emoji as icons or illustration (🌿 🌱 ☀️ 🎙️).
- `Sparkles` as a stand-in for XP, AI, or delight.
- Radial pastel gradients, floating blobs, dashed orbits, rotated speech bubbles, decorative rings,
  and the CSS face.
- Four different card radii and a shadow on every nested element.
- Tiny uppercase labels on every block.
- A hero that says the same thing three ways.
- The three-stat strip.
- The chapter card that repeats the hero CTA.
- The practice tiles that repeat the same CTA again.
- The "safe place to try" card.
- The progress seal on the summary.
- The marketing half of the login page.
- The quick-actions card grid on the teacher overview.
- The arrow on every button.
- The hover lift on static cards.

These are the authored exceptions, not the ban list. They are allowed **only** as specified:

| Authored element | Allowed because | Do not |
| --- | --- | --- |
| Streak card (dark jade, diya, 176px) | It is the hero object; the streak should be felt, not read as a stat | Add a second dark card or a second big number |
| Paper ruling + body vignette | It is the material of the notebook | Use a gradient as a button fill or a card background |
| Diya flame glow | It is the one living thing on the home screen | Add glows to other cards or buttons |
| Completion flash + confetti + *Daily Leaf* | It is the one celebration per chapter | Confetti on every answer or every page load |
| Read-back confetti (`.sayback-confetti`) | It marks the one moment a stuck answer is finally read back word for word, inside the card, no sound | Fire it before every word matches, on a partial read-back, or with the mic open |
| Stamped labels: `TODAY'S RECITATION`, `YOUR LAMP`, `ONE NEXT STEP`, `LANDED`, `SAID IT` | They label named objects, like a rubber stamp on a form | Put an uppercase eyebrow above every heading |
| Paper cards with `--shadow-card` | The card is a sheet of paper on a desk | Add a shadow to every nested element; stack cards inside cards |
| Chips and the mic at 999px | They are small, rounded objects | Make buttons, cards, or inputs pill-shaped |
| Button ledge (3px gold/jade) | It is the press affordance | Use a soft grey drop shadow instead |

## Tokens

Use the values in `app/public/design/design.css :root` as the reference. The live set is
`--lamp-*` in `app/src/learn.css` (same values, prefix `--lamp-`, not yet the full list);
`app/src/styles.css` is legacy and is being migrated to these roles. Do not start new work from
`styles.css` values.

### Color

| Role | Value | Use |
| --- | --- | --- |
| `--paper` | `#f3ebdc` | App background |
| `--paper-deep` | `#e9dfcc` | Recessed paper, table fill |
| `--paper-raised` | `#fbf6ea` | Cards, sheets, inputs |
| `--ink` | `#17251f` | Primary text, borders |
| `--ink-soft` | `#40544a` | Body copy |
| `--muted` | `#6e7c72` | Secondary text, labels |
| `--jade` | `#1f5c4d` | Progress, landed points, secondary actions |
| `--jade-night` | `#0f2b24` | Streak card, dark surfaces |
| `--gold` | `#e0a63c` | Primary CTA, streak flame |
| `--gold-deep` | `#a86c12` | Button ledge, stamps |
| `--stamp` | `#b64a35` | `SAID IT`, `EXTRA`, recording, errors |
| `--line` | `rgba(23,37,31,.15)` | Rules, borders |

Rules:

- Five colors, semantic roles. Gold is the primary action; jade is progress/landed; stamp is
  recording/error; paper and ink are the page. Do not introduce a new hue.
- Gold is the only primary CTA color. If a screen has two gold elements, one is wrong.
- The dark jade surface belongs to the streak card (and the celebration overlay). Do not use it
  for ordinary cards.
- No gradient fills. Textures are limited to the paper ruling, the body vignette, the diya glow,
  and the completion flash.

### Type

| Role | Stack / size | Use |
| --- | --- | --- |
| Display | `"Iowan Old Style", "Palatino Linotype", "Book Antiqua", Palatino, Georgia, serif` | Chapter titles, card prompts, streak numbers, headlines |
| Body | `"Segoe UI", "Avenir Next", -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif` | UI, body, labels, buttons |
| Display sizes | 30–38px screen titles; 26–34px card prompts; 39px streak number | Mobile-first; use `clamp()` |
| Body | 16px / 1.45 | Body copy, inputs |
| Labels | 11–12.5px; stamped labels 9.5–10.5px uppercase, 0.14–0.16em tracking | Only on named objects |

Rules:

- Serif for the voice; sans for the controls. Do not use the serif for buttons or labels.
- Do not go below 11px for meaningful copy. The prototype's 8.5–10px labels are a QA debt; do not
  copy them into new work. Inputs are 16px to prevent iOS zoom.
- The type scale is the set in `design.css` and the tables above. Do not add a size per
  component. If a new size is needed, add it to the scale and say why.
- Numbers (streak, score, fraction) use the serif and `font-variant-numeric: tabular-nums`.
- Stamped labels are rare: `TODAY'S RECITATION`, `YOUR LAMP`, `ONE NEXT STEP`, `LANDED`, `SAID IT`.
  Not every block. If a section needs a label, use a real heading first.

### Shape and material

- Radius: 18–22px cards and sheets, 13px buttons, 2px stamps, 999px only chips and the mic.
- Border: 1px ink at `--line`; a 2px offset shadow for the paper lift.
- Shadows: `--shadow-card` and `--shadow-lift` only. Buttons use the 3px colored ledge.
- Focus: 3px `rgba(182,74,53,.62)` outline, 2px offset, 6px radius.
- Paper texture: two very low-opacity repeating rules, not a background image.
- No glassmorphism. No soft grey shadow under every card. No card inside a card.

### Motion

Use these motion tokens (`design.css` is the reference implementation):

| Token | Value | Use |
| --- | --- | --- |
| press | 90ms down / 220ms release | Buttons, mic |
| card-enter | 340ms `cubic-bezier(.22,1,.36,1)` | Screen and card entry |
| stamp | 340ms back-out | `LANDED` |
| swipe | 420ms `cubic-bezier(.22,1,.36,1)` | Card up / next up |
| sheet | 300ms out | Hint, type, streak |
| flash | 300–380ms | Completion only |
| flame | 2.4s ease-in-out infinite | Only the diya; off in reduced motion |

Rules:

- Motion is a sentence: press, card enter, stamp, swipe, one flash. No ambient loop except the
  flame.
- One celebration per chapter. Not per answer, not per page load.
- `prefers-reduced-motion: reduce` removes flashes, confetti, card flight, and the flame loop;
  120ms fades remain.
- Sound is synthesized, never while the mic is open. Mute kills all SFX; the visual celebration
  still plays.

## Screen rules

### Login

**Job:** get a returning student into the app in one viewport, with the form visible.

- Brand row: mark, "MySenpai", "say it out loud", sound toggle.
- One eyebrow: "A voice-first study companion."
- Headline: **"Say it out loud."** (serif, 44–58px).
- One sentence: "The best way to know it is to teach it back. One question at a time, with Senpai
  listening."
- Small line-art diya + leaf, hidden below 720px height.
- Form card: email, password, gold "Sign in".
- A dashed "Try the demo — Aryan · Class 7 · no password" row.
- Fine print: local prototype, no marks, no timer, no mic until tap.
- No second hero, no three tick marks, no "streaks and XP" copy. The whole login fits 390×844;
  at 320×700 the art is removed.

### Home

**Job:** one next action, one visible streak, one recent memory. Fit one screen at 390×844.

- App bar: brand, streak chip (`flame 3`), avatar; 44px targets.
- Greeting: date eyebrow + "Good evening, Aryan." (serif 30–36px).
- **Streak card** (dark jade, 176px): diya, `3`, "day streak", "One answer keeps it lit.", seven-day
  strip, `TODAY IS LIT` stamp, "Personal best 12".
- **Today's recitation** card: assignment label + due chip; chapter title; summary; six-node path;
  meta line; one gold CTA **"Start: Question 1 of 6"**; assignment note.
- **Last recitation**: "Four questions answered." `4/6`; four key-point chips; date; "Open my
  summary".
- Demo reset line.
- Rules: no duplicate chapter card, no practice tiles, no "safe place" card on home. The streak is
  the hero object, not a stat. The CTA is the only gold element below the streak. All six path
  nodes fit at 320. If today is not done: "One answer keeps it lit." If done: "Today is lit. Rest
  easy." If the streak is 0: "Fresh start. Day 1." Never "lost".

### Streak sheet

- Title: "The lamp, not the number."
- Seven-day strip with today ringed.
- "Today is lit" or "Today is waiting".
- Rules: no paid freeze, no countdown, no "lost streak" message. A missed day starts a fresh page;
  chapter progress stays. "4 more days to seven." One "Close" button.
- The number is the current run of qualified days; the week strip is the weekly picture. Never show
  a second percentage ring.

### Recitation deck

**Job:** one question, one card, no page scroll; the next card is a paper edge away.

- Shell: `--app-height` from `visualViewport.height` with `100dvh` fallback; `overflow: hidden`.
- Header 54px: close (44px), `QUESTION 2 OF 6` with six-segment rail and "1 answered", sound toggle.
- Card stage: current card + next card peeking 17px.
- Dock: Type / mic / Hint; one hint line; reserve 44px for Next so nothing shifts.
- Safe-area padding at the bottom.
- Card anatomy: label row (`QUESTION 02` + topic), prompt (serif 26–34px, max 5 lines), cue, answer
  zone (`ask` / `listening` / `thinking` / `landed`), bottom line "Stuck? A nudge is allowed."
- State transitions: tap mic → listening; tap again → thinking 720ms; answer recorded → chime, chips,
  `SAID IT` stamp, haptic, Next; swipe/Next → card flies up 118%, next card rises; last question →
  "Swipe up to finish".
- Swipe contract: threshold −56px or velocity −0.45, only when `landed`; keyboard `ArrowUp`; visible
  Next button. No page scroll. No `100vh` jump on iOS.
- Hint: spoken by the tutor, words behind "Show the words". Stop the mic first. Fallbacks: sound
  off → words open; server timeout 1.8s → browser voice; speech unavailable → words open.
- Type: bottom sheet, 16px textarea, same key points.
- Close: "Leave this card?" sheet; "Keep going" / "Leave"; no penalty.
- The deck is the product. Do not add side cards, conversation cards, or a transcript panel on the
  card. The transcript is a sheet.

### Completion: *The Daily Leaf*

One sequence, one time per chapter:

- Mic closes; overlay fades to deep green; camera shutter; two flashes; two-note chime; 64 paper
  confetti pieces; *The Daily Leaf* enters with masthead, `EXTRA` stamp, headline "Aryan recited the
  whole chapter.", "Six questions. Said out loud.", four key-point chips, streak panel "Day 4 · You
  showed up."
- Focus moves to "See my summary"; close X outside the card.
- Buttons: gold "See my summary", ghost "Back home".
- Reduced motion removes flashes and confetti; keeps the card and sound toggle. Mute kills SFX;
  visual celebration still plays. Never overlay a "continue" button with confetti. No coin/chest/XP
  slot machine. Copy is about what the child said, not what they earned.

### Report

**Job:** one screen of meaning, detail on demand.

- Header: back, `SESSION NOTE`, date.
- Eyebrow: chapter + class.
- Headline: "All six questions. Your own words." (or "Four questions. One more to grow.")
- Dark streak row: `Day 4`, "Your lamp is lit."
- "What landed": up to nine answer-point chips + one child quote.
- "One next step": gold CTA "Practise one question".
- "Question by question": accordion, all six, done = jade check, pending = hollow; one open at a
  time.
- "Replay the paparazzi" ghost button; fine print.
- Target: ≤2 screens at 390×844. The current 3,369px report is the "before".

## Copy: question, point, answer

The UI was calling the six prompts "ideas", while the data model calls them questions and the
answer key calls its chunks "ideas". That is two levels with one word. Child-facing copy should be
concrete:

| Level | UI word | Example |
| --- | --- | --- |
| One prompt in the chapter | **Question** | "What is photosynthesis?" |
| One required part of the answer | **Point** | "uses sunlight" |
| What the child says | **Answer** | "Plants use sunlight, water and carbon dioxide…" |

Use "Question 1 of 6", "0 answered", "3 points landed". Keep "idea" only in research text. Do not
turn "question" into "exam" or "test"; the tone stays conversational.

### Current → target

| Current | Target |
| --- | --- |
| "Let's think out loud." as the home H1 | "Good evening, Aryan." + the today card. Keep "Say it out loud." on login. |
| "I'm Tara, your recitation tutor. We'll take one question at a time..." | Delete from home. The deck explains itself. |
| "There is no rush. Say what you remember, and we'll build from there." | "A half answer is still a start." (card cue) |
| "Small steps every day" | Delete. |
| "A safe place to try" | Delete. Put "No marks. No timer." in the fine print. |
| "Your last answer story" | "Last recitation" |
| "You made the chapter yours." | "All six questions. Your own words." |
| "Your one next step" | "One next step" |
| "What landed" eyebrow / "To grow next" | Heading "What landed" / stamped label "ONE NEXT STEP" |
| "Ready when you are" | Delete. |
| "How should we talk?" | "Language" |
| "The conversation so far" | "Transcript" (sheet) |
| "What is landing" | "Points landed" |
| "No sessions yet" + illustration | "No sessions yet. Start with one question." + one action |
| "Something went wrong" | "Could not load your chapter. Try again." |

Voice rules:

- A half answer is still a start. A nudge is allowed. One answer keeps the lamp lit.
- Never "lost streak", "protect", "freeze", "don't break it", "you failed".
- One name per action: "Start: Question 1 of 6" → "Question 2 of 6" → "Finish" → "See my summary".
- No exclamation marks. No "just". No "gentle". No "safe space" language unless it describes a
  concrete behavior.
- Keep `ma'am` where the teacher is named. Do not sand it off into "the teacher" everywhere.

## Current state (audit, 8 Dec 2026)

The prototype is the target. The live app is the "before". Run the audit for the current count; do
not copy numbers from this file.

- `app/src/styles.css` still carries the legacy palette (`--cream`, `--teal`, `--amber`, `--coral`)
  and most of the CSS drift. It is being migrated to the `--lamp-*` roles.
- `app/src/learn.css` carries the Lamp & Leaf tokens and the Learn surface components.
- Remaining legacy patterns to avoid extending: pill buttons (`999px`), 18–30px card radii, hover
  lift, tinted icon squares, blobs, doodles, `.safe-card`, `.highlighter`.

The prototype itself is hand-tuned: 38 font-size declarations, 20 radii, 20 shadows, and some
labels below 11px. Do not copy the hand-tuning into production; use the token set above. The
prototype is the feel, not the final CSS.

## Migration order

Do not redesign everything at once. Work in these phases and keep the app shippable after each one.

1. **Phase 1 — "One action, one lamp" (3 days).** Consolidate the `--lamp-*` tokens and components
   in `app/src/learn.css`; keep untouched screens working. Bring `LoginPage` and `StudentHomePage`
   onto it with `StreakLamp`, `Diya`, `PathRail`, `Stamp`, `Button`. Remove duplicate
   chapter/practice cards. Acceptance: login CTA visible at 390×844; home primary above the fold;
   no text under 11px; all targets ≥44px; no horizontal overflow at 320.
2. **Phase 2 — "The deck" (4 days).** Replace the `RecitePage` presentational shell with the fixed
   card deck; keep voice/socket/audio intact. One card per question; buffer the next; set
   `--app-height` from `visualViewport.height`; mic dock visible at 320×568; swipe only when
   `landed`; Next fallback; hint/type/transcript sheets; compress setup to one screen.
3. **Phase 3 — "The headline" (2 days).** Build the completion sequence and *The Daily Leaf*;
   compress the report; calm mode `data-calm="true"`.
4. **Phase 4 — QA (1 day).** 320/360/390/430, iOS Safari + Android Chrome, keyboard, 200% text,
   reduced motion, muted, screen reader. Lighthouse mobile: CLS <0.05, INP <200ms.

After each pass: `cd app && npm run build`, `cd app && npm test`, screenshot at 390/1440, run the
audit with `--page` or `--all`, and compare to the prototype. The budget is 0 hard bans and at most
2 un-authored soft tells per screen.

## Do not add

- New `stat-card`, `practice-tile`, `side-card`, `safe-card`, `chapter-card`, or `note-card`
  usages. These are legacy patterns scheduled for removal.
- New `blob`, `doodle`, `orbit`, `ring`, `spark`, or `chapter-emoji` elements.
- New emoji in data or JSX.
- New `Sparkles` usage.
- New `highlighter` usage. One per screen, maximum, and only where the marked phrase is the point.
- A second gold action in one view.
- An `ArrowRight` on an action that does not navigate or continue.
- A new radius outside 18–22/13/2/999.
- A new shadow outside `--shadow-card`, `--shadow-lift`, the button ledge, and the focus ring.
- A new gradient outside the paper ruling, body vignette, diya glow, and completion flash.
- A new uppercase label on a section that already has a heading.
- A raw hex, a new font size, or a new spacing value outside the scale.

When in doubt, remove the element and see if the page still works. It usually does.
