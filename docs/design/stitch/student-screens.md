# Student screens — Stitch prompt pack

> **Mic and audio superseded, 12 Dec 2026.** The 72px mic, the five-bar waveform, and the
> 1.5px hairline below are historical. Use the 88px/72px square mic and the audio controls in
> `docs/design/DECISIONS.md` D6–D7. The rest of this pack is still the per-screen spec.

Status: prompt pack, 9 Dec 2026. Branch `design/foundation`.
Surface: student only. Teacher surfaces, the class doubt board, and the library shelf are out of scope.

This pack turns the six student journeys into screens a text-to-UI tool can generate. It is not
code, and it changes no routes. Routes marked **proposed** do not exist in `app/src/App.tsx` yet.

## Authority and conflicts

The 9 Dec visual brief is the authority: **Marigold & Ink**, serif display, a held completion card,
no confetti. Two earlier documents differ and are overridden here:

- **D8** in `07-decision-log.md` chose Nunito only, with no second family. The brief restores a serif
  display face (Iowan, Palatino, Georgia) over Nunito controls. Follow the brief.
- **D7** allowed a short confetti burst per completed session. The brief says the completion moment
  is a held card, not a leaf or confetti. Follow the brief: no burst, no flash, no sound.

Everything else comes from the product brief, the foundation brief, the UX audit, and the Duolingo
research. Where the research describes a Duolingo screen, only the structure is borrowed. No green,
owl, hearts, leagues, XP, gems, or Duolingo layout.

## How to use this with Stitch

1. Paste the **style block** once at the start of the Stitch project. Every screen then begins with
   `Style: STYLE.` and Stitch keeps the project style.
2. Generate one screen per prompt, 390 px wide. Stitch does not do real responsive layout, so the
   desktop notes are for a second pass or for the engineer, not for the tool.
3. Reject any generated screen that breaks the list in Appendix C.
4. Do not let Stitch add a second button, an illustration, a gradient, or an emoji. The prompts
   already say so; generated output often ignores it once.

Every prompt below is under about 150 words, which is the paste limit that stays reliable.

---

## 0. Style block

Paste this once, before the first screen.

```text
STYLE — Marigold & Ink, mobile app, 390×844, portrait.
Paper #F6EFDF page. Cards #FFFDF7, 1px hairline rgba(28,27,24,.14), 18–22px radius, no shadow except a 1px line. Recessed paper #EFE5D2 for wells and skeletons.
Ink #1C1B18 text. Secondary #3E3A33. Metadata #5E5A50.
One marigold #F2B134 primary per screen: 48px tall, 13px radius, ink #1C1B18 label, 3px darker marigold press ledge. Jade #2F6B4F for progress, landed marks, week strip. Brick #B3402E for errors, recording, pending. Never set marigold as text; accent text is #7A4E00.
Headings: Iowan Old Style, Palatino, Georgia, serif, sentence case. Body and controls: Nunito, system-ui. Body 16px, control label 15px, metadata 12–13px.
20px side margins. 44px minimum targets. Flat surfaces, generous space. No emoji, no decorative icons or illustration, no gradients, no glass, no blobs, no second accent. A child's notebook on a warm desk: calm, warm, legible.
```

Short form for prompts that run long: `Style: STYLE (Marigold & Ink).`

---

## 1. Shared components

These names are used in the specs and prompts. Define them once here; do not re-invent them per
screen.

| Component | Anatomy | Rules |
|---|---|---|
| **Brand bar** | 56px sticky row: 28px app mark left, the account control right when the page already has one | Top-level screens only: surface fill, 1px hairline under, standing off the paper. Never a text wordmark. Never two right controls. Not shown while reciting. |
| **App bar** | 44px row, left close or back, 13px centre label, right sound toggle | Focus screens only. No logo; the brand bar is not shown here. Never two right controls. Centre label is the chapter or `2 of 6`. |
| **Primary button** | Marigold fill, ink label 15px, 48px tall, 13px radius, 3px press ledge | Exactly one per screen. Label names the next thing: `Start: Question 1 of 6`, `See my summary`, `Ask Senpai`. |
| **Quiet button** | Surface fill, hairline, ink label, 44px | Secondary path only. Never marigold, never outlined gold. |
| **Text link** | Ink text, marigold 2px underline, 44px target | The third action at most. Never a second route to the same place. |
| **Surface card** | `#FFFDF7`, hairline, 18–22px radius, 20–24px padding | No nested cards. One card per idea. |
| **Node rail** | Six 24px circles, 8px gap, plus `2 of 6 answered` | Answered: jade fill, paper number. Current: paper fill, 2px jade ring, ink number. Unasked: hairline circle, muted number. The percentage sits beside the rail, never inside the circle. Never a lock. |
| **Week strip** | Seven 28px circles, M T W T F S S, plus two labels | Lit: jade fill, paper letter. Unlit: hairline. Weekend: dashed hairline. Today: 1.5px ink underline under the circle. Label `This week: 2 days`, then `3 weeks in a row`. |
| **Chip** | 999px, 12px label, 6px dot optional | Landed: jade dot, ink text. Missing: dashed hairline, muted text. Rest: dashed hairline, muted. Never red. |
| **Mic dock** | 88px square, 20px radius, surface fill, 1px line, 34px mic, 13px label under, two text links | Never gold. Listening is brick fill with a 20px paper stop square. Mic off is paper-deep with a muted mic and a brick slash (see L6). |
| **Sheet** | Bottom sheet, 22px top corners, grab handle 36×4, max 90vh, body scrolls, action pinned | Desktop: the same content as a 480px centred dialog, focus trapped, Escape closes. |
| **Status pill** | 13px, paper-deep fill, ink text | `Listening`, `Checking`, `Mic off`, `Sent`. Always text, never colour alone. |
| **Inline notice** | Paper-deep strip, 2px left edge in brick or jade, 16px text, one action | One sentence. Never a paragraph. Never a transport error string. |
| **Skeleton** | Paper-deep blocks at final size, no shimmer, no spinner | Replaced by a retry line after 12s. |

**Focus ring, all screens:** 2px ink `#1C1B18` ring with a 2px paper offset. Never marigold.
**Disabled, all screens:** quiet outlined button with a muted label and a visible reason line. Never
a faded gold fill.

---

## 2. Journey → screen matrix

| ID | Screen | Route | Purpose | Entered from | Exits to |
|---|---|---|---|---|---|
| **S1** | **A1 Sign in** | `/login`, `/signup` | Get the child into their own account, not a demo one | Any signed-out route, invite link | `/home` or `/join` |
| **S1** | **A2 Join a class** | `/join`, `/join/:token` | Enter the teacher's class code | Invite link, home link, after sign-up | `/home`, or `/upload` if no assignment |
| **S6** | **H1 Home, assigned** | `/home` | Name today's one action and the week's shape | Sign-in, session end, back | `/recite/:chapterId`, `/learn/:chapterId`, `/doubts` |
| **S6** | **H2 Home, no assignment** | `/home` | One action: upload question answers | Sign-in, join, teacher has not assigned | `/upload`, `/join` |
| **S5** | **U1 Upload** | `/upload` | Turn a photo or typed questions into a practisable chapter | H2, home | U2 (reading), U3 (check answers), then `/learn/:chapterId` |
| **S5** | **U2 Reading the page (state)** | `/upload` | Show the photo being read, skeleton at final size | U1 photo chosen | U3 |
| **S5** | **U3 Check your answers** | `/upload` | Fix any misread line by typing or by saying it | U2 | `/learn/:chapterId`, then `/recite/:chapterId` |
| **S2** | **R1 Read the answers** | `/learn/:chapterId` | Read model answers before speaking | H1 link, L1 link | `/recite/:chapterId` |
| **S2** | **L1 First-run primer** | `/recite/:chapterId` | First card with the first-run mic primer; home opens it directly | Home's gold on a first visit, or the mic permission was never granted | L2, same card |
| **S2** | **L2 Question and listening** | `/recite/:chapterId` | Ask one question, hear one answer | Home (returning child), L1 (first run), a retry, a next card | L3, L4, L5, L6 |
| **S2** | **L3 Partial feedback** | `/recite/:chapterId` | Say what landed, name one gap | L2 or L4 evaluation | L2 retry, L4 model, D1 |
| **S2** | **L4 Model and read-back** | `/recite/:chapterId` | Hear the model, read it back | L3 `Show the words`, `I don't know`, attempt cap | L3 landed, next card |
| **S2** | **L4a All correct (state)** | `/recite/:chapterId` | Confirm every point landed, then move on | grading with `complete: true` | next card, L7 |
| **S2** | **L4b Read-back landed (state)** | `/recite/:chapterId` | Confirm the child read the whole answer | read-back match | next card, L7 |
| **S2** | **L5 Typing fallback** | `/recite/:chapterId` | Answer without the mic | Any card, mic denied | L3, L4 |
| **S2** | **L6 Mic denied** | `/recite/:chapterId` | Recover from a blocked microphone | Permission denial, insecure origin | L5, L2 |
| **S3** | **L7 Held completion** | `/recite/:chapterId` (end state) | Mark the chapter, hold, one next step | Last question, early end | `/report/session/:id` |
| **S3** | **L7a Held completion, all six (variant)** | `/recite/:chapterId` (end state) | Close a clean chapter | Last question, all six complete | `/report/session/:id` |
| **S4** | **E1 Report** | `/report/session/:id` | Show what landed and what is pending | L7, home recent row | `/recite/:chapterId`, `/home` |
| **SR** | **SR1 Spaced review picker** | `/review` **proposed** | Pick due questions by mix, subject, or chapter for a 5–10 minute spoken session | Home, whether assigned or not | SR2 (live session) |
| **SR** | **SR2 Spaced review session** | Live session (L2 shell) | Speak due questions in Senpai's voice, one at a time | SR1 | SR3 at set end; L3–L6 states as usual |
| **SR** | **SR3 Spaced review complete** | Live session end state | Mark the review set, hold, one next step | SR2, last question | `/report/session/:id` (tagged “Senpai recommended”) |
| **D** | **D1 Doubt sheet** | Overlay on `/recite/:chapterId` | Ask Senpai in context; she answers from the chapter, and the teacher is the escalation | `Ask what this means` | Back to L2 or L3, `/doubts` |
| **D** | **D2 Doubts list** | `/doubts` **proposed** | See every doubt and its state | Home footer, D1 | D3 |
| **D** | **D3 Doubt detail** | `/doubts/:id` **proposed** | Read the answer and who gave it, ask another question, delete your own doubt | D2 | D2 |

Flow, in one line:

`/login → /join → /home → /recite/:chapterId → L2 … L7 → /report/session/:id`
`/home → /upload (U1 → U2 → U3) → R1 → /recite/:chapterId`
`/home → SR1 → SR2 → SR3 → /report/session/:id` (Senpai recommended; works with or without an assignment)
`L2 or L3 → D1 → /doubts → /doubts/:id`

There is **no class chat**, no peer reply, no reaction, and no public profile anywhere in this set.

---

## 3. Screens

Each entry gives the route, the two layouts, the components, the exact copy, the eight required
states, and one paste-ready prompt. The sample data is in Appendix A and B: **Nutrition in plants**
(Class 7 Science, prose) and **The Road Not Taken** (Class 9 English, poem). Both have six questions.

---

### S1 · Arrive

Cross-surface note: `stitch-global.md` owns the shared auth shell as X-01 to X-04. The student
journey adds only what a child needs: the join link on sign-in, a code field that never disappears,
and the token prefill. Keep the copy identical where the two files overlap.

#### A1 — Sign in

| | |
|---|---|
| Route | `/login`; `/signup` reuses this shell with the role fixed to student |
| Purpose | Get the child into their own account. No demo account, no install banner. |
| Entered from | Any signed-out route, a teacher's invite link |
| Exits to | `/home` when the child has a class, `/join` when they do not |
| Primary action | Gold `Sign in` |

**Mobile, top to bottom**

1. 20px top space, the 28px app mark top left. No text wordmark.
2. 48px below it, serif 30px `Sign in`.
3. 16px ink-soft `Say the chapter out loud.`
4. Surface card, 20px padding: `Email` and `Password`, 48px tall, 13px radius, hairline. Labels
   sit above the fields at 13px.
5. Gold `Sign in`, full width.
6. Text link `Join a class with a code`, then a muted line `New here? Create an account`.
7. One muted 12px footnote: `Your teacher can read your answers.`
8. Nothing else: no demo rows, no install card, no illustration, no second card.

**Desktop 1440 (≥1024px — split layout, D24/R2)**

Two columns on paper. Left story panel: the 28px app mark top-left (no text wordmark), serif
heading `Practise out loud, one question at a time.`, then 16px body `Your teacher sets the
chapter. Senpai asks each question aloud, listens, and helps you finish the answer. You can type
instead.` Right: the existing 380px form column unchanged — `Sign in` heading, Email/Password
fields, one gold `Sign in`, the join/create-account links and the footnote. `/signup` reuses this
panel with its create-account form in the right column. Below 1024px the single-column mobile
layout above stands, form first, with no panel.

**Components**

No app bar. Surface card. Primary button. Two text links. Inline notice for the error.

**States**

| State | Behaviour |
|---|---|
| Loading | Button label becomes `Signing in…`; fields disabled; no spinner; a 12s timeout adds `This is taking long. Check your connection.` |
| Empty | Both fields empty on first load. No prefilled demo account. |
| Error | Inline notice above the button: `Those details do not match. Check the password.` Field borders stay hairline; never red text on the label. |
| Disabled | Gold button quiet-outlined until both fields have text, with the reason `Enter both fields to sign in.` |
| Focus | Email focused on load. Ink ring, 2px, paper offset. Enter submits. |
| 320 px | Card padding 16px, mark 24px, fields full width, no horizontal scroll. |
| Reduced motion | No change; the screen has no motion. |
| 200% text | Card grows, fields grow to 56px min, the footnote wraps, the page scrolls. No fixed heights. |

**Stitch prompt**

```text
Style: STYLE.
Screen: student sign in, signed out. Auth screen, no app navigation.
The 28px app mark top left. 48px below, serif heading "Sign in" at 30px, then one 16px ink-soft line: "Say the chapter out loud."
A surface card with two fields, label above each at 13px: "Email" and "Password", 48px tall, 13px radius, hairline border. A full-width marigold button "Sign in" with an ink label.
Under the card, one text link "Join a class with a code" in ink with a marigold underline, then a muted line "New here? Create an account".
One muted 12px footnote: "Your teacher can read your answers."
No demo accounts, no install banner, no illustration, no second button.
```

---

#### A2 — Join a class

| | |
|---|---|
| Route | `/join`, `/join/:token` |
| Purpose | Enter the class code in one field, with the invite token pre-filling the first attempt. |
| Entered from | Invite link, home, after sign-up |
| Exits to | `/home` when joined; `/upload` if the class has no assignment |
| Primary action | Gold `Join this class` |

**Mobile, top to bottom**

1. Back arrow, 44px, top left. No title in the bar.
2. Serif `Join your class`, 28px.
3. Body 16px `Your teacher gives you this code.`
4. Surface card: label `Class code`; one field at 20px tracked ink, placeholder `7B-SCI-42`;
   helper 12px `Six to eight letters and numbers.`; gold `Join this class`.
5. Quiet button `Back to sign in`.
6. Unknown code: inline notice above the field, 2px brick left edge,
   `No class uses that code. Check it with your teacher.`
7. Expired code: `This code has expired.` at 15px ink, then `Enter the code your teacher gave you,
   or ask for a new one.` at 15px ink-soft. The field is pre-filled with the old code and selected.
   The gold still reads `Join this class`.
8. Token version: the card shows `Class 7B` at 20px serif, `Science · Class 7 · Ms Rao` at 13px
   muted, gold `Join Class 7B`, and the code field stays visible below.
9. On success: jade-left notice `You are in Class 7B.` and one gold `Go to my chapter`.

**Desktop 1440**

The same 420px card, centred. The token, when present, appears above the field as a chip reading
`Code from your teacher`, never as hidden state.

**Components**

Quiet back. Surface card. Primary button. Inline notice. Chip.

**States**

| State | Behaviour |
|---|---|
| Loading | Button `Joining…`; field disabled; the code stays visible. |
| Empty | Field empty. No error until the first submit. |
| Error | `No class uses that code. Check it with your teacher.` or the expired pair. Field always editable. Never a dead end, never a redirect. |
| Disabled | Gold quiet-outlined until four or more characters, reason `Type the code from your teacher.` |
| Focus | Field focused on load; error announced politely; focus returns to the field after a failed join. |
| 320 px | Card padding 16px, code at 17px, notice wraps to three lines, no overflow. |
| Reduced motion | The success state swaps instantly; no slide. |
| 200% text | Code wraps to a second line, not clipped. Helper and notice wrap. |

**Stitch prompt**

```text
Style: STYLE.
Screen: join a class by code. Auth screen, no app navigation.
A 44px back arrow top left. Serif title "Join your class" 28px, then 16px body: "Your teacher gives you this code."
A surface card: label "Class code" at 13px, one large field showing "7B-SCI-42" in 20px tracked ink, helper "Six to eight letters and numbers." at 12px, then a full-width marigold button "Join this class".
Under the card one quiet outlined button "Back to sign in".
Above the field, a paper-deep notice with a 2px brick left edge: "No class uses that code. Check it with your teacher."
No illustration, no second gold button.
```

---

### S6 · Home

#### Data honesty on this screen

The week strip is the only place a fake number is tempting. Mark every value.

| Value | Source | In the mock | If the query is missing |
|---|---|---|---|
| Lit day | `activity_days.local_date`, IST | **Real** for Mon–Fri: Monday and Tuesday lit, today Friday unlit | Seven hairline circles, no fill |
| `This week: 2 days` | Count of lit days this week | **Real** | `This week: —` |
| `3 weeks in a row` | Consecutive lit ISO weeks (`activity_days.local_date`, IST) | **Real**: the streak query is shipped (migration 0014 on `feat/streak-weeks-xp-tiers`); the mock's 3 is that query's value | Hide the phrase if there is no source. Never seed a 3. |
| Today's underline | Client date, Asia/Kolkata | **Real** | Use the server date, never the device clock |
| `2 of 6 complete · 72% of words` | questions at 100% coverage; mean word coverage | **Real** | `Not started` |
| `Due Mon` | `assignments.due_at` | **Real** | `No due date` |
| Sound on or off | Local storage | **Real** | Default on |

Rule: **a number with no source is not shown.** The sentence stays, the number goes.

---

#### H1 — Home, assigned chapter

| | |
|---|---|
| Route | `/home` |
| Purpose | Answer "what do I do now?" with one action, then show the week's shape and the doubts entry. |
| Entered from | Sign-in, session end, back navigation |
| Exits to | `/recite/:chapterId`, `/learn/:chapterId`, `/doubts` |
| Primary action | Gold `Continue: Question 3 of 6` (or `Start: Question 1 of 6`) |

**Mobile, top to bottom**

1. Greeting row: serif 26px `Good evening, Aryan.` with 12px muted `Friday, 12 December` beneath.
   Right: a text button `More`, 44px, no icon.
2. Chapter card, 20px padding:
   - 12px muted `Class 7 Science · Due Mon`
   - serif 26px `Nutrition in plants`
   - 13px muted `6 questions · about 6 minutes`
   - node rail plus `2 of 6 answered`
   - gold `Continue: Question 3 of 6`
   - text link `Read the answers first`
3. Week card:
   - seven circles, Monday and Tuesday jade, then `This week: 2 days` and `3 weeks in a row`
   - 12px muted `Saturday and Sunday are rest days.`
4. Doubts row, full-width, 56px: `My doubts` at 15px, `2 waiting` at 12px muted, chevron.
5. Below the fold: `Other chapters` at 13px muted, then one plain row `The Road Not Taken ·
   Class 9 English · 0 of 6`. No button, no gold.
6. No second chapter card above the fold. No streak number. No XP. No level.

**Desktop 1440**

Two columns, 1040px max: main 640px with the chapter card, rail 300px with the week card and the
doubts row. The greeting is 40px. The gold button keeps its 640px width, not full-bleed. The `Other chapters` row
sits under the chapter card in the main column. Same single gold.

**Components**

Greeting row, chapter card, node rail, week strip, primary button, text link, doubts row.

**Copy, exact**

- Greeting: `Good evening, Aryan.` Date: `Friday, 12 December`
- Card meta: `Class 7 Science · Due Mon`
- Meta: `6 questions · about 6 minutes`
- Progress: `2 of 6 complete · 72% of words`
- Action: `Continue: Question 3 of 6` / `Start: Question 1 of 6` / `Practise again`
- Week: `This week: 2 days` then `3 weeks in a row`
- Rest note: `Saturday and Sunday are rest days.`
- Doubts: `My doubts` / `2 waiting`

**States**

| State | Behaviour |
|---|---|
| Loading | Paper-deep skeleton blocks at the card's final size: title 26px bar, meta 12px bar, button 48px block. No spinner, no shimmer. Retry line after 12s. |
| Empty | Not possible here; use H2. |
| Error | One sentence replaces the card: `Your chapter did not load. Check your connection and try again.` Gold `Try again`. The week card stays visible. Never the transport's words. |
| Disabled | No disabled control on this screen. |
| Focus | Skip link to main. Card order: more, start, read answers, week, doubts. Visible ink ring on every stop. |
| 320 px | Side margins 16px, title 24px, rail circles 20px, week circles 24px with 4px gaps (7×24 plus 6×4 equals 192px, fits). `Continue: Question 3 of 6` wraps to two lines, never truncates. |
| Reduced motion | No entrance animation. The rail fills instantly on load. |
| 200% text | Title and labels wrap. Week strip moves to two rows if needed; the circles keep 28px but the gap shrinks. The gold button grows, never clips. |

**Stitch prompt**

```text
Style: STYLE.
Screen: student home with one assigned chapter.
Top: serif greeting "Good evening, Aryan." at 26px, muted date beneath, a 44px text button "More" at the right.
Surface card: muted label "Class 7 Science · Due Mon", serif title "Nutrition in plants" at 26px, meta "6 questions · about 6 minutes", six numbered 24px circles, 1 and 2 jade complete with paper numbers and 3 paper with a 2px jade ring and ink number, 4-6 hairline, "2 of 6 answered", a full-width marigold button "Continue: Question 3 of 6", then a text link "Read the answers first".
Below, a card with seven day circles M T W T F S S, Monday and Tuesday filled jade, Saturday and Sunday dashed, today Friday underlined, labels "This week: 2 days" and "3 weeks in a row", note "Saturday and Sunday are rest days."
Then one row "My doubts · 2 waiting".
No second gold, no XP, no streak number.
```

---

#### H2 — Home, no assignment

| | |
|---|---|
| Route | `/home` |
| Purpose | One action: upload question answers. No library fallback, no fake chapter. |
| Entered from | Sign-in, join, teacher has not assigned |
| Exits to | `/upload`; `/join` when the child has no class at all |
| Primary action | Gold `Upload your question answers` |

**Mobile, top to bottom**

1. Same greeting row as H1.
2. Surface card:
   - serif 26px `No chapter assigned yet.`
   - body 16px `Upload your question answers and practise them now. Your teacher can see what you
     upload.`
   - gold `Upload your question answers`
   - text link `Join a class`
3. Week card, identical to H1 but unlit: all seven circles hairline, weekends dashed,
   `This week: 0 days` and `One answer lights this week.`
4. Doubts row, unchanged.
5. No library chapter. No "browse chapters". No teacher dashboard preview.

**Variant, no class at all:** the gold becomes `Join a class` and the upload link drops to a text
link, because the join is the true first action. The card body reads `Join your class first, or
practise your own upload.` This is the one place the order flips.

**Desktop 1440**

Same two columns as H1: empty card in the main column, week card in the rail.

**Components**

Greeting row, empty-state card, primary button, text link, week strip.

**States**

| State | Behaviour |
|---|---|
| Loading | The same skeleton as H1. |
| Empty | This screen **is** the empty state. One action, one sentence, no illustration. |
| Error | `We could not check your class. Try again.` Gold `Try again`. The upload link stays available, because upload does not depend on the class. |
| Disabled | None. Upload is always available to a signed-in child. |
| Focus | Skip link, then greeting, then the card, then the week strip. |
| 320 px | Card body wraps to five lines; button label wraps to two; no overflow. |
| Reduced motion | No change. |
| 200% text | Body and button grow; the week strip moves under the card; nothing clips. |

**Stitch prompt**

```text
Style: STYLE.
Screen: student home with no assignment.
Same header as home: serif "Good evening, Aryan." at 26px with muted date, 44px text button "More".
One surface card: serif title "No chapter assigned yet." at 26px, body at 16px "Upload your question answers and practise them now. Your teacher can see what you upload.", a full-width marigold button "Upload your question answers", then a centred text link "Join a class".
Below, the seven-day strip with all days unlit, weekends dashed, labels "This week: 0 days" and "One answer lights this week."
One row "My doubts" with a chevron.
No library chapter, no chapter list, no second gold.
```

---

### S5 · Upload

#### U1 — Upload question answers

| | |
|---|---|
| Route | `/upload` |
| Purpose | Turn a photo of the page, or typed questions, into a personal chapter the child can practise immediately. |
| Entered from | H2, home |
| Exits to | U2 (reading), U3 (check answers), then `/learn/:chapterId` |
| Primary action | Gold `Take a photo` |

**Mobile, top to bottom**

1. Back arrow 44px; centre label `Upload`.
2. Serif 28px `Upload your question answers`.
3. Body 16px `Photograph the questions from your book. We will read them, and you can fix any
   mistakes.`
4. Drop area: 160px tall, paper-deep fill, 1.5px dashed hairline, 18px radius, centred text 15px
   `Take a photo of the page` and 12px muted `Keep the page flat and the light bright.`
5. Gold `Take a photo`.
6. Quiet button `Choose from gallery`.
7. Text link `Type the questions instead`.
8. Muted 12px `Stays private to you. Your teacher can see it.`
9. Reading state: skeleton rows replace the drop area, then a review list (framed as U2).
10. Review state: `We read 6 questions. Check any line that looks wrong.` at 16px, six editable
    rows, each with a number and one line of text, and one gold `Practise these questions`
    (framed as U3, with a mic per question).

**Desktop 1440**

Single 720px column, drop area 240px tall, review rows 64px. No drag-and-drop-only affordance: the
gold button is the primary path, dragging is a bonus.

**Components**

Surface card, drop area, primary button, quiet button, text link, review row, inline notice.

**Copy, exact**

- Intro: `Photograph the questions from your book. We will read them, and you can fix any mistakes.`
- Drop: `Take a photo of the page` / `Keep the page flat and the light bright.`
- Review: `We read 6 questions. Check any line that looks wrong.`
- Action: `Practise these questions`
- Privacy: `Stays private to you. Your teacher can see it.`

**States**

| State | Behaviour |
|---|---|
| Loading | Three paper-deep rows with the line `Reading the page…` above. No spinner. After 20s: `This page is taking long. You can try another photo.` |
| Empty | The drop area only. No list, no fake example. |
| Error | `We could not read this photo. Take another with the page flat and the light bright.` Gold `Take another photo`, quiet `Type the questions instead`. |
| Disabled | `Practise these questions` quiet-outlined until at least one question is readable, reason `We need one question to start.` |
| Focus | Focus lands on the heading, then the gold button. After a photo, focus moves to the review heading. |
| 320 px | Drop area 140px, buttons stack, text link wraps. No horizontal scroll. |
| Reduced motion | The review list appears without a slide; skeletons swap in place. |
| 200% text | Drop area grows with its text, never a fixed height; buttons grow; the review list scrolls the page. |

**Stitch prompt**

```text
Style: STYLE.
Screen: upload question answers from a photo.
Back arrow top left, centre label "Upload". Serif title "Upload your question answers" at 28px, body "Photograph the questions from your book. We will read them, and you can fix any mistakes."
A 160px drop area, paper-deep fill, dashed hairline, 18px radius, centred text "Take a photo of the page" and a smaller muted line "Keep the page flat and the light bright."
A full-width marigold button "Take a photo". Under it a quiet outlined button "Choose from gallery", then a text link "Type the questions instead".
One muted line: "Stays private to you. Your teacher can see it."
No illustration, no camera preview mock, no second gold.
```

---

#### U2 — Reading the page (state of U1)

| | |
|---|---|
| Route | `/upload` reading state |
| Purpose | Show the photo being read, at final size, with the next screen already shaped. |
| Entered from | U1 (`Take a photo` / `Choose from gallery`) |
| Exits to | U3 when the read lands; U1 on cancel or unreadable photo |
| Primary action | None. Zero gold on a state screen; `Cancel` is quiet. |

**Mobile, top to bottom**

1. App bar as U1: back arrow, centre `Upload`.
2. Serif 26px `Reading your page`; body 16px `We are reading the photo. Your questions appear here
   when they are ready.`
3. Steps card: `Photo received` (jade tick, done), `Reading questions and answers` (jade ring,
   current), `Checking the lines` (muted, unlit).
4. Three 72px paper-deep skeleton blocks at final row size. No shimmer, no spinner (D14).
5. Status pill `Reading the page…`.
6. Quiet `Cancel` centred at the bottom; returns to U1 with the photo kept.

**Desktop 1440:** same content in U1's single 720px column.

**States:** inherited from U1 Loading — after 20s the body line becomes `This page is taking long.
You can try another photo.`; an unreadable photo exits to the U1 error state, never a dead end.
Focus lands on the heading. Reduced motion: steps and skeletons swap in place.

#### U3 — Check your answers (state of U1)

| | |
|---|---|
| Route | `/upload` review state |
| Purpose | Fix any misread line before practising — by saying it, or by typing it. |
| Entered from | U2 |
| Exits to | `/learn/:chapterId` (R1), then `/recite/:chapterId` |
| Primary action | Gold `Practise these questions` |

**Mobile, top to bottom**

1. App bar: back arrow, centre `Check answers`.
2. Serif 26px `Check your answers`; body 16px `We read 6 questions. Check any line that looks wrong.`
3. Six question cards, each: muted `Question N`; at top right a 44×44 mic button (aria
   `Say the answer to question N`, D7 inline voice) beside a quiet `Edit`; serif prompt 20px; the
   read answer in a paper-deep box. `Edit` turns the box into a text field; the mic dictates into
   the same box — one correction path, two inputs, never two saved copies. A short read carries a
   brick line under the answer: `This answer looks short.`
4. Muted hint: `Tap the mic and say the answer, or tap Edit to type it.`
5. Gold `Practise these questions`, full width.

**Desktop 1440:** same content in U1's single 720px column; cards roomier, gold full column width.

**States:** disabled — gold quiet-outlined until at least one question is readable, reason
`We need one question to start.` (U1); listening — the card's mic fills brick with a stop square
while it dictates, the dictated words land in the answer box, tapping again stops (D7); focus —
mic and `Edit` keep the 2px ink ring, focus returns to the card after dictation; 320px — mic and
`Edit` stay 44px, the prompt wraps; 200% text — cards grow, the list scrolls, the gold remains
reachable at the end.

---

### S2 · Read and recite

#### R1 — Read the answers

| | |
|---|---|
| Route | `/learn/:chapterId` |
| Purpose | Let the child read the model answer and the key words before speaking. This is preparation, not a separate journey. |
| Entered from | H1 `Read the answers first`, L1 link |
| Exits to | `/recite/:chapterId` |
| Primary action | Gold `Start: Question 1 of 6` |

**Mobile, top to bottom**

1. Back link `Nutrition in plants`, 44px.
2. Serif `The answers`, 28px.
3. Meta 13px `6 questions · Class 7 Science`.
4. Six surface cards, 16px padding: `01` at 12px muted, the question in 16px ink, the model answer
   in 15px ink-soft, three key-word chips, and a text button `Hear answer`.
5. Gold `Start: Question 1 of 6`, full width, after the sixth card.
6. No duplicate start link at the top.

**Desktop 1440**

One 720px column. Cards stay stacked; two columns would make the answers read as a comparison.
`Hear answer` sits at the right of each card.

**Poem variant:** the model answer keeps its line breaks and stanza space. Each stanza is its own
block with 12px between blocks. Question text is never reflowed into a paragraph.

**Components**

Surface card, chip, text button, primary button.

**States**

| State | Behaviour |
|---|---|
| Loading | Six skeleton cards at the same height. |
| Empty | `This chapter has no answers yet.` and one quiet `Back to home`. No gold, because there is nothing to start. |
| Error | `The answers did not load. Try again.` Quiet `Try again`. The start button is not shown until content exists. |
| Disabled | `Start` is absent while loading, never shown disabled. |
| Focus | Heading, then each `Hear answer`, then the start. Audio stops when focus leaves the card. |
| 320 px | Chip row wraps; the model answer wraps; no fixed card height. |
| Reduced motion | Audio has no visualiser. No change. |
| 200% text | Cards grow; the question and answer never truncate; the page scrolls. |

**Stitch prompt**

```text
Style: STYLE.
Screen: read the model answers before reciting.
A back link "Nutrition in plants" at the top. Serif title "The answers" 28px, meta "6 questions · Class 7 Science" in 13px muted.
Six stacked surface cards, each with a small muted number "01", the question in 16px ink, the model answer in 15px ink-soft, a row of three small hairline chips for key words, and a text button "Hear answer".
At the bottom, one full-width marigold button "Start: Question 1 of 6".
No second start button, no illustration, no progress ring.
```

---

#### L1 — First-run primer

**First-run only, and not a second step.** Home's gold creates the session and opens this as the
first question card, with the primer expanded above the prompt. Every later visit goes from home
straight to L2; the primer then collapses to one 16px strip on the card, `Senpai asks out loud. Answer
in your own words. You can type instead.`, which disappears after the first answer. This screen is
the expanded first-run version of that strip.

The gold here opens the microphone for question 1. It does not create a second session and it does
not repeat a `Start practice` step: the microphone needs one tap inside a user gesture, and this is
that tap. A returning child never sees this screen.

| | |
|---|---|
| Route | `/recite/:chapterId`, first card |
| Purpose | First-run primer: open the mic once and state who can hear the recording. Returning children never see it. |
| Entered from | Home's gold, first visit on this device, or the mic permission has never been granted |
| Exits to | L2, the same card with the mic open |
| Primary action | Gold `Start: Question 1 of 6` |

**Mobile, top to bottom**

1. App bar: close X at left, 44px; chapter name centred at 13px; sound toggle at right, 44px.
2. Serif title 30px, the chapter title, up to three lines.
3. Meta 13px `6 questions · Class 7 Science · about 6 minutes`.
4. One summary sentence, 16px ink-soft, for example `How plants make their own food, and how some
   plants trap insects.`
5. Surface card with four lines at 16px:
   - `Senpai asks each question out loud.`
   - `Answer in your own words.`
   - `You can type instead at any time.`
   - 12px muted `Your teacher can read your answers and hear the recording.`
6. Gold `Start: Question 1 of 6`.
7. Text link `Read the answers first`.
8. No second card, no chapter image, no tokens, no resume line. A returning child resumes from home,
   and a mid-chapter mic reset is handled by L6, not by this screen.

**Desktop 1440 (≥1024px — full-width setup face, D24/R5)**

The setup face spans the full 1120px desktop container (not a centred 560/640/720px column). Inside
it the start card is a row: the primer text on the left (flexible, max ~520px — the lines above
stay word for word) and one gold `Start: Question 1 of 6` on the right, single-line
(`white-space: nowrap`, min-width 280px, never squashed mid-row). The mic note `Your teacher can
read your answers and hear the recording.` sits below the row, with `Read the answers first` as
the text link. Mobile layout unchanged.

**Why this is not the double start.** The audit's complaint was a second screen that renamed the
action `Start practice` after home had already said `Start: Question 1 of 6`. Here home opens the
session, this screen is the first card, and the first-run gold is the microphone gesture. A
returning child never sees it. Do not add a separate setup route, and do not add a `Start practice`
label anywhere.

**Components**

App bar, surface card, primary button, text link.

**States**

| State | Behaviour |
|---|---|
| Loading | Title and meta skeleton; the gold button is absent, not disabled. |
| Empty | `This chapter has no questions yet.` plus `Ask your teacher to add them.` Quiet `Back to home`. |
| Error | If the session cannot be created, one line above the gold: `Could not start. Try again.` The primer stays; never the chapter error page. |
| Disabled | Gold quiet-outlined while the session is being created, reason `Getting your chapter ready.` |
| Focus | Close, sound, then start. Focus lands on the heading on entry. |
| 320 px | Title 26px, card padding 16px, the four lines wrap, the gold label wraps to two lines. |
| Reduced motion | No change. |
| 200% text | Card grows, title to four lines, the button stays reachable by scrolling. Nothing is fixed to the viewport. |

**Stitch prompt**

```text
Style: STYLE.
Screen: first question card, first-run mic primer expanded. This is the first card, not a separate setup page.
Top bar: 44px close X at left, chapter name "Nutrition in plants" centred at 13px, 44px sound toggle at right.
Serif title "Nutrition in plants" at 30px. Meta "6 questions · Class 7 Science · about 6 minutes" at 13px muted. One summary line at 16px ink-soft: "How plants make their own food, and how some plants trap insects."
A surface card with four short 16px lines: "Senpai asks each question out loud.", "Answer in your own words.", "You can type instead at any time.", and a smaller muted line "Your teacher can read your answers and hear the recording."
Full-width marigold button "Start: Question 1 of 6". Under it a single text link "Read the answers first".
No separate setup heading, no illustration, no second button.
```

---

#### L2 — Question and listening

| | |
|---|---|
| Route | `/recite/:chapterId` |
| Purpose | Ask one question in Senpai's voice, then let the child answer aloud with a live transcript. |
| Entered from | L1, a retry, a next card |
| Exits to | L3 (evaluated), L4, L5, L6, L7 |
| Primary action | The mic. No gold button on this screen. |

**Mobile, top to bottom**

1. App bar: close 44px, centre `3 of 6` at 13px, sound toggle 44px.
2. Numbered rail: six 24px circles with their numbers inside. 1 and 2 are jade complete with paper
   numbers; 3 is paper with a 2px jade ring and an ink number; 4 to 6 are paper with a hairline.
   Under the rail: `Question 3 of 6` at 12px muted.
3. Surface card, 22px radius, 24px padding:
   - `Question 3` at 12px muted
   - serif prompt 28px: `What is chlorophyll?`
   - `Answer in one or two sentences.` at 13px muted
   - live transcript at 16px ink-soft, for example `It is the green colour in the leaf…`
   - status line at 13px: `Senpai is asking…` / `Listening` / `Tap to answer` / `Checking your answer…`
4. Three text buttons in one row under the prompt: `Hear it again`, `Ask what this means`,
   `Type instead`. Each 44px.
5. Dock on paper: 88px rounded square (20px radius), surface fill, 1px line, 34px mic, and the label
   `Tap to answer`. Listening is the same square filled brick `#B3402E` with a 20px paper stop square
   and the single label `Listening`; tapping the square stops the turn. The waveform lives in the
   status line, never on the button. There is no separate stop control and no `Tap to stop` text.
6. Nothing else. The card never scrolls away from the mic.

**Desktop 1440**

Two columns: the card at 600px, a 300px rail with the chapter summary, the six nodes, and
`Ask what this means`. The mic sits under the card at 72px (16px radius, 28px glyph). `Enter` submits a typed answer,
`Escape` opens the leave sheet. The prompt is never wider than 34 characters per line at 28px.

**Components**

App bar, node rail, surface card, mic dock, status pill, text buttons.

**Copy, exact**

- Status: `Senpai is asking…`, `Listening`, `Tap to answer`, `Checking your answer…`
- Secondary: `Hear it again`, `Ask what this means`, `Type instead`
- Mic label: `Listening` while recording, `Tap to answer` when idle; the mic toggles itself, with no
  second stop control

**States**

| State | Behaviour |
|---|---|
| Loading | `Connecting…` at 13px muted, mic quiet-outlined and non-interactive, rail visible. After 8s: `Voice is slow to connect. You can type instead.` |
| Empty | Not applicable; a chapter with no questions never reaches this state. |
| Error | Socket loss keeps the card, the prompt and the transcript, and shows one notice: `Senpai lost the connection. Your words are safe. Try again.` Gold `Try again`, text link `Type instead`. Never a fall-through to setup. |
| Disabled | The mic while `Checking`. Label `Checking your answer…`, no pulse, no tap. |
| Focus | The prompt receives focus on card entry and is announced. The mic has a state-dependent name: `Answer question 3`, `Listening, tap to stop`, `Checking your answer`, `Senpai is speaking`, `Microphone off`. |
| 320 px | Prompt 24px, rail circles 20px, the three text buttons wrap to two rows, mic 64px. No horizontal scroll. |
| Reduced motion | No pulse, no waveform. The brick ring appears instantly. Status is text, so nothing is lost. |
| 200% text | The prompt grows and the card scrolls internally while the dock stays pinned. The rail collapses to the text `2 of 6` only. The dock is never clipped. |
| Muted | The sound toggle shows `Sound off`, Senpai's audio stops, the prompt stays on screen. The child can still speak. |

**Stitch prompt**

```text
Style: STYLE.
Screen: question 3 of 6, listening.
Top bar: 44px close, centre "3 of 6" at 13px, 44px sound toggle.
A numbered six-node rail: 24px circles with numbers inside; 1 and 2 jade complete with paper numbers; 3 paper with a 2px jade ring and ink number; 4-6 paper with a hairline. Under the rail "Question 3 of 6" in 12px muted.
A large surface card, 22px radius, 24px padding: small muted label "Question 3", serif prompt at 28px "What is chlorophyll?", muted line "Answer in one or two sentences.", a 16px ink-soft live transcript "It is the green colour in the leaf…", and a 13px status "Listening".
Under the prompt, three 44px text buttons: "Hear it again", "Ask what this means", "Type instead".
Bottom dock on paper (amended 13 Dec 2026, D26): a 72px rounded-square mic at rest; while listening or while Senpai speaks it becomes one compact pill (~172×56) with animated equaliser bars and its label ("Listening" / "Speaking") — brick when listening, surface with ink bars when speaking. The pill stays the tap target (stop & check / interrupt). Beside the mic square/pill sits the brick Pause/Play square (in the spot the old full-size listening square occupied, D27); pausing shows a paused panel (gold Resume, quiet End) in place of the dock. The focus bar's one red control is End session: brick fill, Power icon + label, opening the leave sheet.
No gold button on this screen.
```

---

#### L3 — Partial-answer feedback

| | |
|---|---|
| Route | `/recite/:chapterId` |
| Purpose | Let the tutor say what landed and what comes next; the card itself shows only the question and the child's own live words. Never show a score, a word count, or an idea count. |
| Entered from | An evaluated turn whose word sequence is incomplete |
| Exits to | L2 (answer again), L4 (show the words), D1 |
| Primary action | Gold `Show the words` |

**Mobile, top to bottom**

1. Same app bar and numbered rail as L2. Node 3 is the current question and keeps its 2px jade ring;
   its fill is mustard when coverage is 50–99%, brick below 50%. Under the rail:
   `Question 3 of 6 · 77%`.
2. The prompt stays at the top of the card at 24px serif. Feedback never replaces the question.
3. Nothing else is printed in the card (amended 13 Dec 2026, D25): no sentence strip, no
   `You have N of M words`, no `Next: …`, no coverage line, no points-said count. What landed and
   what comes next are spoken by the tutor only. The child's live uttered words show under the
   prompt as they are heard.
4. Below the card: one small scrollable transcript box (~128px tall, hairline, surface fill) holding
   tutor lines and the child's prior attempts, newest at the bottom, auto-scrolling. This is the one
   history surface (D22) — no transcript sheet, no side history.
5. Dock: the mic mic, idle, labelled `Answer again`; gold `Show the words`; text buttons
   `Ask what this means` and `Type instead` on one wrap-safe row. While listening or while
   Senpai speaks the dock becomes a compact pill with equaliser bars and its label (D26);
   tapping it while listening still stops the attempt and checks what was heard
   (D25 stop-&-check). Pause/play sits in the dock beside the mic; End session is the
   focus bar's red button (D27).
6. No red. No cross. No score. No `Two of three ideas`. No key-point chips on the child screen.

**Poem variant.** Unchanged for the L4 reveal/read-back. L3 prints no strip on any variant (D25).

**Desktop 1440**

The same two-column shell as L2. The card stays in the main column (~640px) and the transcript box
sits directly below it in the same column; the rail shows the same node.

**Components**

App bar, numbered rail, surface card, live transcript, mic dock, primary button, text buttons,
transcript box (below card).

**Copy, exact**

- Status while checking: `Checking your answer…`
- History box heading: `Conversation so far`
- Actions: `Answer again`, `Show the words`, `Ask what this means`, `Type instead`

**States**

| State | Behaviour |
|---|---|
| Loading | `Checking your answer…` in the status line; the prompt and rail stay; the gold is absent. |
| Empty | Zero words heard: the tutor says so. The card shows the question and the mic only — no `0 of 10 words` line. |
| Error | The turn is kept on screen. One notice: `We could not check that answer. It is still here. Try again.` Gold `Try again`, text `Type instead`. |
| Disabled | `Show the words` is never disabled. A `Next question` control does not appear on this screen at all. |
| Focus | Tutor feedback is announced politely (aria-live, not printed); focus stays on the mic. |
| 320 px | The transcript box stays ~128px and scrolls internally; the dock stays pinned. |
| Reduced motion | No strip motion exists; status text swaps instantly. |
| 200% text | The card scrolls; the dock, gold and transcript box stay reachable; nothing clips. |

**Stitch prompt**

```text
Use the existing MySenpai - Marigold & Ink design system. Replace the existing "Question 3 of 6 — Partial Feedback" screen with this minimal-card version (13 Dec 2026, D25); do not add a duplicate.
Screen: partial answer feedback on question 3 of 6, mobile 390x844.
Top bar: 44px close, centre "3 of 6" at 13px, 44px sound toggle.
Numbered six-node rail: circles 1 and 2 jade complete, 3 paper with a 2px jade ring, 4-6 hairline; numbers inside the circles. Under the rail "Question 3 of 6".
Surface card, 22px radius, 24px padding: label "Question 3" at 12px muted, serif prompt "What is chlorophyll?" at 24px, and the child's live words in 16px ink-soft "It is the green colour in the leaf". No sentence strip, no word count, no coverage line, no score.
Bottom dock inside the card: mic mic labelled "Answer again", full-width marigold "Show the words", text buttons "Ask what this means" and "Type instead".
Below the card: one small scrollable transcript box (about 128px tall, hairline border) headed "Conversation so far" with one tutor line and one student line.
No red, no cross, no score, no idea chips, no key-point chips.
```

---

#### L4 — Model answer and read-back

| | |
|---|---|
| Route | `/recite/:chapterId` |
| Purpose | Give the full answer once, then let the child say it back so the card can land. |
| Entered from | `Show the words`, `I don't know`, attempt cap |
| Exits to | L3 landed, the next card, L7 |
| Primary action | Gold `Read it back` |

**Mobile, top to bottom**

1. Same app bar and rail; the current node keeps its jade ring.
2. The question stays at the top of the card at 16px muted, so the child knows what is being
   answered.
3. `The answer` at 12px muted.
4. Model answer in serif 22px, line height 1.35. Prose sample: `Chlorophyll is the green pigment
   inside a leaf. It catches sunlight, and the plant uses that light to make food.`
5. Text button `Hear it again`, 44px.
6. `Senpai reads it once. Then you read it back.` at 13px muted.
7. Dock: gold `Read it back`; quiet `Skip for now`.
8. While reading: the model text stays, matched words get a 2px jade underline, missed words a
   dotted hairline; a 12px status shows `7 of 20 words`. No score, no percentage bar.
9. When every word matches: `You read all of it.` at 16px ink, gold `Next question`.

#### L4a — All correct (state of L4)

Reached when every required point landed on the first attempt. It is a state, not a new route.

1. The question's rail node becomes jade fill with the 2px jade ring; the label shows
   `Question N of M · 100%`.
2. The model card is unchanged. Every required phrase is underlined jade — including the words
   that were dotted on an earlier attempt. No mustard remains on the card.
3. `20 of 20 words` replaces the partial count.
4. Status line: 16px volume icon in jade + `Senpai is reading the answer.`
5. One gold `Next question`; quiet `Hear it again` carrying a volume icon. `Skip for now` is gone.
6. Sound: the correct cue (C5–G5, 450ms) fires once, after the recorder closes, and only when
   `complete` is true. It is muteable and never plays at zero or partial coverage.

#### L4b — Read-back landed (state of L4)

1. Same card and rail as L4a: node jade, `100%`, every phrase underlined jade.
2. The status line becomes `You read all of it.` at 16px ink, with no icon.
3. The cue fires on this transition only.
4. Gold `Next question` is the only action; `Hear it again` stays quiet and icon-led.

**Poem variant:** the model is shown as stanzas, and the read-back runs stanza by stanza, one
stanza per screen height, with `Next stanza` replacing `Read it back` between stanzas. The status
counts words in the current stanza only.

**Desktop 1440**

A 600px card, model text at 24px, dock under it. The rail keeps the chapter summary and the node.

**Components**

App bar, node rail, surface card, text button, primary button, read-back text state.

**States**

| State | Behaviour |
|---|---|
| Loading | `Senpai is reading…` at 13px; the model text is shown from the first frame, so slow audio never blocks reading. |
| Empty | Not applicable; a model always exists if the question exists. |
| Error | `The audio did not play. Read the answer above, or try again.` Quiet `Try sound again`. The text path is never blocked. |
| Disabled | `Read it back` is available even while Senpai speaks; a tap is a barge-in, not an error. `Next question` appears only after a landed read-back. |
| Focus | Focus moves to the model text on entry so a screen reader reads it. `Read it back` is the next stop. |
| 320 px | Model at 19px, the two dock actions stack, the card scrolls. |
| Reduced motion | Matched words appear with no transition; the read-back has no waveform. |
| 200% text | Model grows to 24px, the card scrolls, the dock stays pinned, words wrap and are never clipped mid-word. |
| Muted | No audio; the model text and the read-back still work, and the status says `Sound off`. |

**Stitch prompt**

```text
Style: STYLE.
Screen: the model answer and read-back.
Same shell: top bar and numbered coverage rail, with the question in 16px muted at the top of the card.
Label "The answer" at 12px. Model answer in serif 22px: "Chlorophyll is the green pigment inside a leaf. It catches sunlight, and the plant uses that light to make food."
A 44px text button "Hear it again", then muted 13px "Senpai reads it once. Then you read it back."
Bottom dock: full-width marigold "Read it back", and a text button "Skip for now".
Show the model text as the read-back target, with two words underlined jade and one word dotted, and a small status "7 of 20 words".
No score, no percentage bar, no red.
```

---

#### L5 — Typing fallback

| | |
|---|---|
| Route | `/recite/:chapterId` |
| Purpose | Make typing a first-class path, not a drawer. It records words only, no audio. |
| Entered from | Any card, mic denied, network trouble |
| Exits to | L3, L4 |
| Primary action | Gold `Send answer` |

**Mobile, top to bottom**

1. Same app bar and rail.
2. Same prompt at 24px serif, unchanged.
3. `Type your answer` at 13px label.
4. Textarea, 120px tall, surface fill, hairline, 13px radius, 16px ink, placeholder
   `Write what you would say out loud.` Maximum 400 characters, no counter until 320.
5. 12px muted `Typing sends words only. No audio is recorded.`
6. Dock above the keyboard: gold `Send answer`; text buttons `Use the mic instead` and
   `Ask what this means`.
7. When empty: the gold is quiet-outlined with `Write one sentence to send.` beneath.

**Desktop 1440**

Same 600px card; the textarea is 160px tall. `Ctrl+Enter` or `Cmd+Enter` sends.

**Components**

App bar, node rail, surface card, textarea, primary button, text buttons.

**States**

| State | Behaviour |
|---|---|
| Loading | `Sending…` on the button, textarea disabled, text still visible. |
| Empty | The textarea and the reason line. Nothing else changes. |
| Error | `Your answer did not send. It is still here. Try again.` The draft is never cleared. |
| Disabled | Gold quiet-outlined until the trimmed text is three characters or more. Reason line visible, not a tooltip. |
| Focus | Textarea focused on open; the keyboard never covers the send button at 390 or 320. |
| 320 px | Textarea 100px, 16px text, the two text buttons wrap under the send. |
| Reduced motion | No change. |
| 200% text | Textarea grows to 160px, the dock stays above the keyboard, the page does not scroll horizontally. |

**Stitch prompt**

```text
Style: STYLE.
Screen: typing an answer instead of speaking.
Same top bar and numbered coverage rail. The question stays at the top of the card at 24px serif.
Label "Type your answer" at 13px. A 120px textarea, surface fill, hairline, 13px radius, placeholder "Write what you would say out loud." in muted, 16px ink text.
A 12px muted line: "Typing sends words only. No audio is recorded."
Bottom dock: full-width marigold "Send answer", with two text buttons under it: "Use the mic instead" and "Ask what this means".
Show the empty state: the send button quiet outlined, with the small reason "Write one sentence to send." beneath it.
No red, no character counter, no second gold.
```

---

#### L6 — Microphone denied

| | |
|---|---|
| Route | `/recite/:chapterId` |
| Purpose | Recover from a blocked or unavailable microphone without a dead end. |
| Entered from | Permission denial, insecure origin, browser without mic support |
| Exits to | L5, L2 if the mic is restored |
| Primary action | Gold `Type your answer` |

**Mobile, top to bottom**

1. Same app bar and rail. The question and the child's draft stay on the card.
2. The mic dock is replaced by a paper-deep panel, 18px radius, 20px padding:
   - `Mic off` at 13px brick
   - serif 22px `Senpai cannot hear you.`
   - body 16px `Your browser blocked the microphone. Type your answer, or turn the mic back on in
     your browser settings.`
3. Gold `Type your answer`.
4. Text buttons `Try the mic again` and `How to turn it on`.
5. `How to turn it on` opens a small sheet: three numbered steps for Chrome, three for Safari, and
   one line `On a shared phone, ask before changing settings.`
6. No pulsing mic. The words `Tap to answer` appear nowhere while the mic is off.

**Insecure-origin variant:** `Voice needs a secure connection. Type your answer instead.` Same
layout, no settings steps.

**Desktop 1440**

The panel sits at 600px where the dock was, with the same actions. A shortcut line at 12px:
`Microphone settings are in the address bar.`

**Components**

Surface card, notice panel, primary button, text buttons, sheet.

**States**

| State | Behaviour |
|---|---|
| Loading | `Trying the mic again…` on the quiet button; the gold stays available. |
| Empty | Not applicable. |
| Error | If the retry fails, the panel stays and the line becomes `The mic is still off. Typing works.` No second alert. |
| Disabled | None. The typed path is always enabled. |
| Focus | Focus moves to the panel heading when it replaces the dock, and is announced once. |
| 320 px | Panel text wraps, the two text buttons stack, the gold wraps to two lines. |
| Reduced motion | No change. |
| 200% text | Panel grows and the card scrolls; the gold stays above the fold when the panel fits, otherwise it is the first thing after it. |

**Stitch prompt**

```text
Style: STYLE.
Screen: microphone blocked during a question.
Same top bar and numbered coverage rail. The question stays at the top of the card.
Where the mic dock was, a paper-deep panel with 18px radius: brick label "Mic off" at 13px, serif "Senpai cannot hear you." at 22px, body at 16px "Your browser blocked the microphone. Type your answer, or turn the mic back on in your browser settings."
Full-width marigold button "Type your answer". Under it two text buttons: "Try the mic again" and "How to turn it on".
No mic mic, no pulsing ring, no "Tap to answer" text anywhere, no red illustration.
```

---

### S3 · Completion


**All-six variant:** all six rail nodes are jade with no current ring, and the label reads
`6 complete · 100% of words`. The one true line becomes something like
`All six answers came out in order.` Gold `See my summary`, text `Back to home`; no second gold.
No confetti, mascot, trophy, or stamp. The completion cue is the three-note arpeggio (C5–E5–G5,
720ms); the rail fills once, then stills, and reduced motion shows the final frame on first paint.

#### L7 — Held completion card

| | |
|---|---|
| Route | `/recite/:chapterId`, end state |
| Purpose | Mark the chapter once, hold it, and give one next action. No toast, no auto-redirect, no confetti. |
| Entered from | The last card, or an early end |
| Exits to | `/report/session/:id`, `/home` |
| Primary action | Gold `See my summary` |

**Mobile, top to bottom**

1. Paper background, full screen. No app bar.
2. 13px muted `Chapter complete`.
3. Serif 34px, three lines max: `Six questions. Said out loud.`
4. 16px ink `Nutrition in plants`, then 13px muted `6 of 6 answered`.
5. Numbered rail: circles 1, 2, 3 and 5 jade complete; 4 and 6 mustard partial; numbers inside.
   Under the rail: `4 complete · 2 one more pass · 84% of words`.
6. Surface card:
   - week strip, Monday, Tuesday and Friday jade, Wednesday and Thursday unlit, Saturday and Sunday dashed
   - `This week: 3 days` then `3 weeks in a row`
   - the rest line at 12px muted
7. 16px ink-soft `Four definitions came out in order. Two need another pass.`
8. Gold `See my summary`, full width.
9. Text link `Back to home`.
10. Nothing moves after the first 200ms fade, and under reduced motion there is no fade at all. The card holds until the child taps.

**Partial variant, early end:** the label becomes `Session ended`, the headline `Three questions.
Said out loud.`, the count `3 of 6 answered`, and the gold `Continue: Question 4 of 6`. No
completion wording, no week celebration, one line `The rest are still here when you come back.`

**Replay variant:** a completed chapter practised again shows a jade `Practised` chip at 13px,
the same card, and `Practise again` instead of `See my summary`.

**Desktop 1440**

A 420px card centred vertically on paper. The same content; the week strip sits inside the card,
not in a rail. The gold is 420px, not full-bleed.

**Components**

Week strip, node rail, primary button, text link.

**States**

| State | Behaviour |
|---|---|
| Loading | The card renders immediately with the headline and chapter; the counts show `—` until the summary arrives. Label `Saving your summary…` at 13px. After 8s, a quiet `Try again` appears. |
| Empty | Not applicable; completion always has a chapter and a count. |
| Error | `Your summary did not save. Your answers are safe.` Gold `Try again`, text `Back to home`. The card is never replaced by an error page. |
| Disabled | Gold quiet-outlined while saving, reason `Saving your summary…`. |
| Focus | Focus moves to the headline, then to the gold. The headline is the h1. |
| 320 px | Headline 28px, week circles 24px, the card scrolls if needed; the gold is reachable without scrolling past the fold at 320×568. |
| Reduced motion | No fade, no flash. The card is present on the first frame. |
| 200% text | The headline wraps, the week strip wraps to two rows, the gold grows; nothing is clipped or fixed. |

**Stitch prompt**

```text
Style: STYLE.
Screen: held chapter completion card, full screen.
Paper background, centred 340px column. Small muted line "Chapter complete" at 13px. Serif headline at 34px: "Six questions. Said out loud." Then "Nutrition in plants" at 16px and "6 of 6 answered" at 13px muted.
A numbered rail of six 24px circles: 1, 2, 3 and 5 jade complete; 4 and 6 mustard partial; numbers inside; no current ring. Under the rail: "4 complete - 2 one more pass - 84% of words". A surface card with a seven-day strip: Monday, Tuesday and Friday filled jade, Wednesday and Thursday unlit, Saturday and Sunday dashed, labels "This week: 3 days" and "3 weeks in a row".
One line at 16px ink-soft: "Four definitions came out in order. Two need another pass."
Full-width marigold button "See my summary", and a text link "Back to home".
No confetti, no leaf, no mascot, no illustration, no second gold.
```

---

### SR · Spaced review

Senpai brings questions back when they are due (D23). The flow is available whether or not a chapter is
assigned, and home carries one quiet entry to it in both states (H1, H2). A review session is a normal
session in every count that matters — questions practised, words said, and the streak day — and it is
tagged “Senpai recommended” wherever sessions are listed, including the teacher's student view. There is
no XP.

#### SR1 — Spaced review picker

| | |
|---|---|
| Route | `/review` **proposed** |
| Purpose | Choose which due questions Senpai asks now, and for how long. |
| Entered from | Home (H1 or H2) |
| Exits to | SR2 |
| Primary action | Gold `Start review: N questions` |

**Mobile, top to bottom**

1. Brand bar (D21): sprout mark left (home), account chip right.
2. Muted `Spaced review`, then serif `Due for review`, then `6 questions are ready to say again.`
3. Surface card headed `What to review` with one radio group, 44px+ rows:
   - `Mix everything` — `5 questions · Science and Maths` (default selected)
   - group label `By subject`: `Science` (`4 due`), `Mathematics` (`2 due`)
   - group label `By chapter`: `Nutrition in plants` (`Science · 3 due`),
     `Respiration in organisms` (`Science · 2 due`), `Fractions` (`Mathematics · 1 due`)
4. `How long`: two segmented buttons `5 minutes` (default) and `10 minutes`, then the caption
   `5 minutes takes 5 questions. 10 minutes takes all 6 due.` The caption and the gold label follow the
   selection: 5 minutes caps the set at 5 questions, 10 minutes takes up to 10.
5. Muted line: `Senpai picked these from your past answers. Your teacher can see this session.`
6. Gold `Start review: 5 questions`, full width. Nothing else is marigold.

**Nothing due:** the heading stays, the meta becomes `Nothing is due right now.`, the card, length
choice and gold are gone (zero primaries on a state screen), and one muted line remains: `Senpai will
bring the next question back here when it is due.` The mark still goes home. (Designed here; no separate
frame yet.)

**Desktop 1440:** same content in one centred 640px column under the full-width brand bar; the account
chip gains the name.

**States:** loading — skeleton card at final size, gold quiet-outlined: `Finding what is due…`; error —
`Senpai could not load your due questions.` with quiet `Try again`, card retained; focus — radio rows and
segmented buttons carry the 2px ink ring; 320px — rows wrap, gold stays reachable; muted/reduced motion
as L2.

#### SR2 — Spaced review session

| | |
|---|---|
| Route | Live session, same shell as L2 |
| Purpose | Speak due questions one at a time, in Senpai's voice. |
| Entered from | SR1 |
| Exits to | SR3 at the end of the set; L3, L4, L5, L6 as usual |
| Primary action | The mic. No gold button (as L2). |

SR2 **is** L2 with four label changes; every state (loading, checking, partial, model, read-back,
typing, mic denied) and every rule (D6, D7, D13, D22) is inherited unchanged:

1. App-bar centre reads `Review · 2 of 5` (position in set), not the chapter count.
2. The node rail has as many nodes as the set (5 here): 1 jade complete, 2 current with the jade ring,
   3–5 unasked. Under it: `Question 2 of 5 - 100%`.
3. The card eyebrow names the source: `Science · Nutrition in plants`; under the prompt, after
   `Answer in one or two sentences.`, SR2 adds the due line
   `Last practised 3 days ago · landed once before`.
4. Desktop right rail is the review summary, not the chapter summary: `Spaced review`,
   `Due for review`, `5 questions · session length 5 minutes`, the rail, and
   `Senpai picked these from your past answers.`

The frames show the listening state (brick square, `Listening` pill and label, live transcript).
Feedback states L3, L4a and L4b apply verbatim; nothing about grading changes with the source.

#### SR3 — Spaced review complete

| | |
|---|---|
| Route | Live session end state, as L7 |
| Purpose | Mark the review set once, hold it, and give one next action. |
| Entered from | SR2, last question |
| Exits to | `/report/session/:id` (tagged “Senpai recommended”), `/home` |
| Primary action | Gold `See my summary` |

SR3 is the L7 held card with review labels; motion, the D13 completion cue, focus behaviour, and
hold-not-redirect are inherited:

1. Muted `Review complete` instead of `Chapter complete`.
2. Serif headline keeps the L7 shape with the set size: `Five questions. Said out loud.`
3. Ink line names the scopes covered: `Spaced review · Science and Maths`; muted stats gain the words
   said: `5 of 5 answered · 128 words said`.
4. Rail nodes equal the set size; an all-landed set is all jade with `5 complete · 100% of words`;
   mixed sets band exactly as L7 (jade complete, mustard one more pass).
5. Week card as L7 (the session lights today like any practice). Desktop: one centred 420px surface
   card, as L7.
6. Gold `See my summary` opens the E1 report for this session, tagged “Senpai recommended”;
   `Back to home` stays a text link.

**Counting (D23):** the set adds to questions practised and words said everywhere they are shown (home
recent row, My Progress, teacher student detail), and the day counts toward the streak (D11). The report
and teacher session lists carry the “Senpai recommended” tag. No XP, no percentile, no rank, and no
copy about missed days.

---

### S4 · Report

#### E1 — Session report

| | |
|---|---|
| Route | `/report/session/:id` |
| Purpose | The source of truth for what landed and what is pending. Separate what the child said from the model answer. |
| Entered from | L7, a recent row on home |
| Exits to | `/recite/:chapterId`, `/home` |
| Primary action | Gold `Practise the two pending questions` |

**Mobile, top to bottom**

1. Back link `Home`, 44px.
2. Serif 30px `Your recitation`.
3. Meta 13px muted `Nutrition in plants · 6 of 6 answered · Friday`.
4. Summary 16px: `Four questions complete. Two need one more pass. 84% of the words.`
5. Six rows, **needing a pass first**, then complete. Each row:
   - a numbered coverage circle, 28px, jade or mustard, number inside
   - the question, 16px ink, two lines max with a real expand
   - status word: `One more pass` in mustard or `Complete` in jade, 13px
   - the percentage, 13px, right-aligned in a fixed column
   - a 44px disclosure control
6. An open row shows two labelled blocks, never merged:
   - `You said` at 12px muted, then the transcript at 15px ink-soft
   - `The answer` at 12px muted, then the model at 15px ink
   - for a partial row, one line `Words 7 of 10 · Key points 2 of 3 · 69%`
7. Gold `Practise the two pending questions`.
8. Text link `Back to home`.
9. 12px muted `Your teacher can read this report.`

**Desktop 1440**

A 760px column. Rows become a two-column grid inside each row: question and status left, the two
blocks right, so a full report reads in one screen. No ring badge, no XP chip, no mark out of six.

**Poem variant:** the model block keeps line breaks; the transcript is plain prose; the row does not
attempt side-by-side stanzas.

**Components**

Back link, surface row, status word, disclosure, primary button, text link.

**States**

| State | Behaviour |
|---|---|
| Loading | Six skeleton rows at 72px; the summary line is a 16px bar. |
| Empty | `You ended before the first answer.` Body `Nothing is lost. Start again when you are ready.` Gold `Start: Question 1 of 6`. No rows. |
| Error | `This report did not load. Try again.` Quiet `Try again`, text `Back to home`. Never the raw error. |
| Disabled | No disabled control. A pending row is actionable, not blocked. |
| Focus | Summary announced, then each row's disclosure, then the gold. Expanded content is read after the row label. |
| 320 px | Rows stack, status moves under the question, the gold wraps to two lines. |
| Reduced motion | Rows expand instantly; no height animation. |
| 200% text | Rows grow, the disclosure stays 44px, the two blocks stay separate. |

**Stitch prompt**

```text
Style: STYLE.
Screen: session report for one chapter.
Back link "Home" at top. Serif title "Your recitation" at 30px. Meta "Nutrition in plants - 6 of 6 answered - Friday" at 13px muted. Summary at 16px: "Four questions complete. Two need one more pass. 84% of the words."
Six stacked rows, partial first: a 28px numbered circle (jade complete or mustard partial) with the number inside, the question in 16px ink, a 13px status word "Complete" in jade or "One more pass" in mustard, a percentage label right-aligned, and a 44px disclosure. One row is open, showing two labelled blocks: "You said" with a transcript, and "The answer" with the model, kept separate. Under them "Words 7 of 10 - Key points 2 of 3 - 69%".
Full-width marigold "Practise the two pending questions". A text link "Back to home" and a muted line "Your teacher can read this report."
No ring badge, no score out of six, no XP, no second gold.
```

---

## Doubts

**Tutor-first.** The child asks Senpai from the question card, and Senpai answers from the current
question, the model answer, the key points, and the chapter source. A doubt becomes a saved doubt
only when the child taps Save, or escalates it to the teacher; saved doubts are visible to the
teacher, and the child can delete their own. The teacher is the escalation, not the first reader.
There is **no class chat**, no peer reply, no reaction, and no public profile. The teacher can still
pin an anonymized explanation to the class board, and that board is a teacher surface, not in this
pack.

D2 shows one `Answered` status for either answerer. D3 names which one answered, and never shows
both at once.

---

### D1 — In-context doubt sheet

| | |
|---|---|
| Route | Overlay on `/recite/:chapterId`. No route of its own. |
| Purpose | Ask Senpai about the question on screen. She answers from this chapter; the teacher is the escalation. |
| Entered from | `Ask what this means` on L2, L3, L4, L5 |
| Exits to | Back to the same card; the doubt appears in `/doubts` if saved |
| Primary action | Gold `Ask Senpai`; gold `Send to my teacher` only when Senpai cannot ground the answer. One gold at a time. |

Senpai grounds the answer in four things only: the current question, the model answer, the key points,
and the chapter source. She never answers from outside the chapter.

**Mobile, top to bottom**

1. The question card stays behind, dimmed by a 40% ink scrim. No blur, no glass.
2. Bottom sheet, 22px top corners, `#FFFDF7`, grab handle 36×4, max 90vh, body scrolls.
3. Serif 22px `Ask about this question`.
4. Quoted context block on paper-deep, 14px ink-soft: `Q3 · What is chlorophyll?`
5. If the teacher has pinned an explanation for this question, a jade-left notice above the field:
   `Your teacher answered this for the class:` then the explanation at 15px, then `No name is shown.`
   It stays read-only and is never replaced by the tutor's answer.
6. Label `What do you want to know?` at 13px.
7. Field row: a 100px textarea with placeholder `What does pigment mean?`, and a 44px mic button at
   its lower right labelled `Speak`. The child can ask by voice or text. While listening, the button
   becomes `Stop` and the transcript fills the field; the child can edit it before asking.
8. Two chips that fill the field: `What does this word mean?` and `Why is this the answer?`
9. Gold `Ask Senpai`.
10. Footer 12px muted `Senpai answers from this chapter. Saved doubts are visible to your teacher.`

**Grounded answer state.** The field collapses to a single text button `Ask something else`, which
restores the field with the same question context. The answer takes the sheet:

- `Senpai` at 13px muted, then the answer at 16px ink, two or three sentences:
  `A pigment is the colouring matter in a plant. Chlorophyll is the green pigment in a leaf. It
  catches sunlight, and the plant uses that light to make food.`
- 12px muted source line `From question 3 and the chapter text.`
- `Was this helpful?` at 13px muted, with two 44px text buttons `Yes` and `Not really`.
- Quiet `Save this doubt`.
- After saving: `Saved to My doubts.` at 15px ink, with `Delete` in brick text beside it. `Delete`
  opens the same keep-first confirmation as D3, so a saved doubt is never removed by one tap.
- No gold. The ask is done, and the answer is the content.
- `Not really` reveals a quiet `Send to my teacher`. It never becomes gold; the teacher is primary
  only on a grounding failure.

**Ungrounded state.** When Senpai cannot ground the answer:

- `I cannot answer that from this chapter.` at 16px ink.
- `Send it to my teacher, and she will answer after class.` at 16px ink-soft.
- Gold `Send to my teacher`. **This is the only state where the teacher action is primary.**
- Text button `Ask something else`.
- Escalating saves the doubt automatically. The body becomes `Sent. Your teacher will see it.` at
  16px, with a quiet `Back to the question`.

**Desktop 1440**

The same content as a 480px centred dialog, focus trapped, Escape closes, focus returns to the
`Ask what this means` link. The field is 120px tall and the mic sits inside its lower right corner.

**Components**

Sheet, quoted context block, textarea, mic button, chip, primary button, quiet button, helpful row,
inline notice.

**Copy, exact**

- Title: `Ask about this question`
- Context: `Q3 · What is chlorophyll?`
- Label: `What do you want to know?`
- Placeholder: `What does pigment mean?`
- Chips: `What does this word mean?`, `Why is this the answer?`
- Action: `Ask Senpai`
- Footer: `Senpai answers from this chapter. Saved doubts are visible to your teacher.`
- Grounded answer: the three sentences above, then `From question 3 and the chapter text.`
- Helpful: `Was this helpful?`, `Yes`, `Not really`
- Save: `Save this doubt` then `Saved to My doubts.` and `Delete`
- Ungrounded: `I cannot answer that from this chapter.` then `Send it to my teacher, and she will
  answer after class.`
- Escalated: `Sent. Your teacher will see it.`

**States**

| State | Behaviour |
|---|---|
| Loading | Gold label `Asking Senpai…`; field and mic disabled; the question stays visible. |
| Empty | No text yet; the gold is quiet-outlined with `Type a question, or tap Speak.` |
| Error | `Senpai could not answer just now. Your question is still here.` Quiet `Try again` and quiet `Send to my teacher`. Offline: `You are offline. Senpai needs a connection.` No promise of a queue, and the teacher action is never primary here. |
| Disabled | Gold quiet-outlined until three characters or a finished transcript. Reason line visible. |
| Focus | Focus moves into the textarea when the sheet opens; `Speak` is the next stop; Escape closes; focus returns to the trigger. The sheet is a labelled dialog. |
| 320 px | Sheet becomes full height, the action stays pinned above the keyboard, the mic stays 44px, the chips stack. |
| Reduced motion | The sheet fades in place instead of sliding; no listening pulse. |
| 200% text | Sheet scrolls, the action stays pinned, the field grows to 160px, the context block wraps. |
| Mic blocked | `Speak` is disabled with `You can type instead.`; typing stays first-class and the gold is unchanged. |
| Grounded | Answer, source line, helpful row, Save. No gold. |
| Ungrounded | `I cannot answer that from this chapter.` Gold `Send to my teacher`. The only teacher-primary state. |
| Sent | `Sent. Your teacher will see it.` Quiet `Back to the question`. |
| Saved | `Saved to My doubts.` with `Delete` in brick text, no gold. |

**Stitch prompt, ask state**

```text
Style: STYLE.
Screen: ask Senpai about this question, bottom sheet over the recitation card.
The card is dimmed behind a 40% ink scrim. Sheet with 22px top corners, surface fill, a 36×4 grab handle.
Serif title "Ask about this question" at 22px. A paper-deep quoted block: "Q3 · What is chlorophyll?"
Label "What do you want to know?" at 13px, then a 100px textarea with placeholder "What does pigment mean?" and a 44px round mic button labelled "Speak" inside its lower right corner.
Two chips: "What does this word mean?" and "Why is this the answer?"
Full-width marigold "Ask Senpai". A 12px muted footer: "Senpai answers from this chapter. Saved doubts are visible to your teacher."
No chat bubbles, no avatars, no send-to-teacher button, no second gold.
```

**Stitch prompt, grounded answer state**

```text
Style: STYLE.
Screen: Senpai's grounded answer in the same sheet.
Same sheet, with the quoted context "Q3 · What is chlorophyll?" at the top.
A 13px muted label "Senpai", then three sentences at 16px ink: "A pigment is the colouring matter in a plant. Chlorophyll is the green pigment in a leaf. It catches sunlight, and the plant uses that light to make food."
A 12px muted source line: "From question 3 and the chapter text."
A row at 13px muted: "Was this helpful?" with two text buttons "Yes" and "Not really".
A quiet outlined button "Save this doubt". No gold button, no reply field, no chat bubbles, no avatars.
```

---

### D2 — Doubts list

| | |
|---|---|
| Route | `/doubts` **proposed** |
| Purpose | Every doubt the child has asked, with its state, in one private list. |
| Entered from | Home footer row, D1 |
| Exits to | D3, `/home` |
| Primary action | None. This is a read-and-open screen. |

**Mobile, top to bottom**

1. Back link `Home`.
2. Serif 28px `My doubts`.
3. Body 16px muted `Only you and your teacher can see these.`
4. Filter chips, horizontally scrollable, 44px tall: `All`, `Nutrition in plants`, `The Road Not
   Taken`. Selected chip: ink fill, paper text. Unselected: hairline, ink text.
5. Grouped by chapter with a 13px muted section label, then rows in one surface card with hairline
   dividers:
   - `What does pigment mean?` at 15px ink, one line
   - meta 12px muted `Nutrition in plants · 2 days ago`
   - status 13px right: `Answered` in jade
   - the whole row is a 64px link with a 14px chevron
   - second row `Why is the plant called a food factory?` with `Waiting` in muted
   - third row, under `The Road Not Taken`, `What does "ages and ages hence" mean?` with `Answered`
6. No compose button. Doubts start from a question, in context.
7. No reply counts, no reactions, no read ticks, no names of other children.

**Desktop 1440**

A 720px column. Filters in one row, no horizontal scroll. Rows 72px with the status in a fixed
right column.

**Components**

Back link, filter chip, surface card, row, status word.

**States**

| State | Behaviour |
|---|---|
| Loading | Five skeleton rows at 64px; the filter row is visible and usable. |
| Empty | `No doubts yet.` Body `When a word or a question is unclear, ask it from the question card.` Quiet `Back to today's chapter`. No gold. |
| Error | `Your doubts did not load. Try again.` Quiet `Try again`. Filters stay visible. |
| Disabled | Not applicable; there are no write actions here. |
| Focus | Filter chips are a single tab stop with arrow keys; rows are links; the status word is part of the row's accessible name. |
| 320 px | Chips scroll horizontally with a fade edge; rows stack the status under the meta. |
| Reduced motion | No row entrance animation. |
| 200% text | Rows grow; the ellipsis is removed and the full doubt text wraps; the status moves under the text. |

**Stitch prompt**

```text
Style: STYLE.
Screen: my doubts list.
Back link "Home". Serif title "My doubts" at 28px, body "Only you and your teacher can see these." at 16px muted.
A row of filter chips: "All" selected with an ink fill and paper text, "Nutrition in plants", "The Road Not Taken" outlined.
A surface card with three rows and hairline dividers. Row one: "What does pigment mean?" in 15px ink, meta "Nutrition in plants · 2 days ago" at 12px muted, status "Answered" in jade, a small chevron. Row two: "Why is the plant called a food factory?", status "Waiting" in muted. Row three under a small label "The Road Not Taken": "What does ages and ages hence mean?", status "Answered". Rows are 64px tall.
No compose button, no chat, no avatars, no reply counts, no gold button.
```

---

### D3 — Doubt detail

| | |
|---|---|
| Route | `/doubts/:id` **proposed** |
| Purpose | Read the answer, name who answered, ask another question as a new doubt, delete your own doubt. |
| Entered from | D2 |
| Exits to | D2 |
| Primary action | None. Delete is destructive and deliberately not gold. |

**Mobile, top to bottom**

1. Back link `My doubts`.
2. Label `Your doubt` at 12px muted.
3. Serif 24px, the doubt as the title: `What does pigment mean?`
4. Meta 12px muted `Nutrition in plants · Question 3 · 2 days ago`.
5. One answer card, 20px padding. It has exactly one of three states:
   - **Answered by Senpai.** 2px jade left edge. `Answered by Senpai` at 13px jade. The grounded
     explanation at 16px ink, two or three sentences: `A pigment is the colouring matter in a
     plant. Chlorophyll is the green pigment in a leaf. It catches sunlight, and the plant uses that
     light to make food.` Then a 12px muted source line: `From question 3 and the chapter text.`
   - **Answered by your teacher.** 2px jade left edge. `Answered by your teacher` at 13px jade. The
     teacher's pinned explanation at 16px ink. Then a 12px muted line: `No name is shown.`
   - **Waiting for your teacher.** Surface card, plain hairline, no jade edge. `Waiting for your
     teacher` at 13px muted. Then at 16px ink-soft: `Senpai could not answer this from the chapter.
     Your teacher will answer after class.`
6. Text button `Ask another question`, which opens D1 with the same question context as a new
   doubt. It is not a reply and not a thread.
7. At the bottom, separated by 32px, brick text `Delete this doubt`.
8. No reply field, no list of earlier exchanges, no reactions, no seen ticks, no other children's
   names.

**One answerer per doubt.** A Senpai-answered doubt never also shows a teacher answer, and an
escalated doubt is never shown as Senpai-answered. The label, not the edge colour, carries which one
it is.

**Delete confirmation:** a small dialog. `Delete this doubt?` at 20px serif, body `Your teacher will
not see it after you delete it. This cannot be undone.` Default focus on `Keep it` (quiet button).
`Delete` is brick text, not a fill. Deleting returns to D2 with `Doubt deleted.` announced.

**Desktop 1440**

A 640px column. The answered card keeps its 2px jade left edge for either answerer; the waiting
card keeps a plain hairline. Delete stays at the bottom, never beside the answer.

**Components**

Back link, answer card, source line, text button, confirm dialog.

**Copy, exact**

- Label: `Your doubt`
- Meta: `Nutrition in plants · Question 3 · 2 days ago`
- Senpai label: `Answered by Senpai`
- Senpai source: `From question 3 and the chapter text.`
- Teacher label: `Answered by your teacher`
- Teacher note: `No name is shown.`
- Waiting label: `Waiting for your teacher`
- Waiting body: `Senpai could not answer this from the chapter. Your teacher will answer after class.`
- Action: `Ask another question`
- Delete: `Delete this doubt`
- Confirm: `Delete this doubt?`, `Your teacher will not see it after you delete it. This cannot be undone.`, `Keep it`, `Delete`
- Deleted: `This doubt was deleted.`

**States**

| State | Behaviour |
|---|---|
| Loading | Title skeleton and a three-line answer skeleton. |
| Deleted (the empty state) | `This doubt was deleted.` Quiet `Back to my doubts`. |
| Error | `This doubt did not load. Try again.` Quiet `Try again`. |
| Disabled | `Delete` is disabled while the delete request is in flight, label `Deleting…`. |
| Focus | Focus on the doubt title. In the confirm dialog, focus starts on `Keep it`; Escape keeps. |
| 320 px | Title wraps to three lines, the answer card grows, the delete link stays reachable. |
| Reduced motion | The confirm dialog fades; no scale. |
| 200% text | Title and answer wrap; the dialog scrolls; both actions stay visible. |
| Answered by Senpai | Jade edge, `Answered by Senpai`, grounded answer, source line. No teacher name, no `No name is shown.` |
| Answered by your teacher | Jade edge, `Answered by your teacher`, pinned explanation, `No name is shown.` No teacher name, no source line. |
| Waiting | Plain hairline, `Waiting for your teacher`, the two-sentence body. No answer text, no jade edge, no source line. |
| Saved | The page itself is the saved record. No `Save` control, no `Saved to My doubts.` banner; `Delete` is present. |

**Stitch prompt, answered by Senpai**

```text
Style: STYLE.
Screen: one saved doubt, answered by Senpai.
Back link "My doubts". Small muted label "Your doubt" at 12px. Serif question at 24px: "What does pigment mean?" Meta at 12px: "Nutrition in plants · Question 3 · 2 days ago".
A surface card with 20px padding and a 2px jade left edge: "Answered by Senpai" at 13px jade, the explanation at 16px ink: "A pigment is the colouring matter in a plant. Chlorophyll is the green pigment in a leaf. It catches sunlight, and the plant uses that light to make food.", then a 12px muted source line "From question 3 and the chapter text."
A text button "Ask another question". Far below, in brick text, "Delete this doubt".
No reply field, no chat bubbles, no reactions, no seen ticks, no gold button.
```

**Stitch prompt, answered by your teacher**

```text
Style: STYLE.
Screen: the same saved doubt, answered by the teacher instead.
Same back link, "Your doubt" label, serif question, and meta.
A surface card with 20px padding and a 2px jade left edge: "Answered by your teacher" at 13px jade, the pinned explanation at 16px ink, then a 12px muted line "No name is shown."
The same text button "Ask another question" and the brick "Delete this doubt" far below.
No teacher name, no photo, no avatar, no source line, no chat bubbles, no gold button.
```

**Stitch prompt, waiting for the teacher**

```text
Style: STYLE.
Screen: the same saved doubt, waiting for the teacher.
Same back link, "Your doubt" label, serif question, and meta.
A surface card with 20px padding and a plain hairline, no jade edge: "Waiting for your teacher" at 13px muted, then at 16px ink-soft "Senpai could not answer this from the chapter. Your teacher will answer after class."
The same text button "Ask another question" and the brick "Delete this doubt" far below.
No answer text, no teacher name, no chat bubbles, no gold button.
```

---

## Appendix A — Sample chapter A, prose

**Nutrition in plants.** Class 7 Science, CBSE, prose, six questions, about six minutes.
Summary: `How plants make their own food, and how some plants trap insects.`

| # | Question | Expected answer (graded in order) | Key points |
|---|---|---|---|
| 1 | What is photosynthesis? | Photosynthesis is how a green plant makes its own food using sunlight, water and carbon dioxide. | sunlight, water, carbon dioxide, chlorophyll, makes food |
| 2 | Where does a plant get water and minerals from? | A plant gets water and minerals from the soil through its roots. | roots, soil, water |
| 3 | What is chlorophyll? | Chlorophyll is the green pigment in leaves that captures sunlight. | green, in the leaf, catches sunlight |
| 4 | What are stomata and what do they do? | Stomata are tiny pores on the underside of a leaf; carbon dioxide goes in and oxygen comes out. | tiny pores, underside of the leaf, carbon dioxide in, oxygen out |
| 5 | How does a pitcher plant get its food? | A pitcher plant traps insects in a slippery cup and digests them because the soil is poor. | insects, slippery trap, digestive juice, poor soil |
| 6 | Why do farmers add manure to the soil? | Farmers add manure to the soil to give plants nutrients and help them grow. | nutrients, better soil, growth |

**Partial sample, question 3.** Expected is 10 words. The child says:
`Chlorophyll is the green pigment in leaves.`

- Matched prefix: 7 of 10 words. Next: `that captures`.
- Word score: 70%. Key points: `green` yes, `in the leaf` yes, `catches sunlight` no = 2 of 3.
- Coverage: `0.6 x 70 + 0.4 x 67 = 69%` -> mustard, `One more pass`.
- The child sees the first 7 words jade, `that captures` underlined, `sunlight` muted and dashed.

**Report sample:** 6 of 6 answered, 4 complete, 2 need one more pass, 84% of words. The two
partial rows (Q1 and Q5) are shown first, then the complete rows Q2, Q3, Q4, Q6.

**Report sample:** 6 of 6 answered, 4 landed every point, 2 pending. The pending rows (Q1 and Q5)
are shown first, then the landed rows Q2, Q3, Q4, Q6.

---

## Appendix B — Sample chapter B, poem

**The Road Not Taken** by Robert Frost. Class 9 English, CBSE, poem, four stanzas, six questions.
Summary: `A traveller chooses one of two roads and remembers the choice.`

| # | Question | Key points |
|---|---|---|
| 1 | Recite the first stanza. | two roads, yellow wood, sorry I could not travel both, long I stood |
| 2 | Recite the last stanza. | telling this with a sigh, ages and ages hence, two roads diverged, I took the one less travelled by, all the difference |
| 3 | What does `a yellow wood` tell us about the season? | autumn, yellow leaves, a forest |
| 4 | What does the poet mean by `I could not travel both`? | one traveller, two roads, must choose one |
| 5 | Why does he say `that has made all the difference`? | the choice shaped his life, he still wonders, he remembers it |
| 6 | What does the title tell us about the poem? | a choice, the road taken, looking back |

**Partial sample, question 4.** The child says: `He cannot walk on both roads.`
Landed: `one traveller`, `two roads`. Missing: `must choose one`, `cannot come back`.
Model: `The poet is one traveller standing where two roads split. He can see only one road at a
time, so he must choose one, and he cannot take the other later.`

**Two visual rules for the poem.** Question text is never reflowed into a paragraph. The model
answer keeps stanza breaks, 12px between blocks. Recitation questions 1 and 2 are read-back cards
(stanza by stanza), not free answers.

---

## Appendix C — Reject list for Stitch output

Reject and re-run any generated screen that contains:

1. A second marigold button, or a marigold button without ink text.
2. An emoji, an icon-only button, a gradient, a glow, glass, a blob, or decorative illustration.
3. A spinner, a shimmer skeleton, or a progress ring with a percentage.
4. Hearts, lives, energy, coins, gems, XP, a level, a league, a leaderboard, or a shop.
5. The words `wrong`, `failed`, `lost`, `streak`, `score`, `marks`, `test`, or `+10`.
6. A red bar or a red card behind feedback. Pending is a word and a hairline, not a red fill.
7. An all-caps sentence, or an uppercase control label (the brief uses sentence case throughout).
8. A bottom sheet with a text input that is covered by the keyboard at 390 or 320.
9. A desktop layout that is only the mobile card stretched to 1440.
10. A completion screen with confetti, a leaf, a mascot, or an auto-redirect.

**Pass checks for a generated screen.** One gold action. Ink ring on focus. 44px targets. Body at
16px. Hairline dividers. Serif heading, sans control label. Colour never alone. A way back to the
one next action.

---

## Appendix D — Open questions this pack does not settle

1. **Tutor grounding.** What exactly counts as "cannot ground"? This pack allows the current
   question, the model answer, the key points, and the chapter source, and nothing outside the
   chapter. The threshold for refusal needs one test, not a judgement call per answer.
2. **Save semantics.** Does a tutor answer exist only in the sheet until the child taps Save? This
   pack records nothing until Save, and saves automatically only on escalation. Confirm that no
   doubt is created by asking alone.
3. **Helpful signal.** Where is `Was this helpful?` stored, and does `Not really` ever escalate on
   its own? This pack only reveals a quiet teacher link and never turns it gold.
4. **Doubt follow-up.** `Ask something else` asks Senpai again with the same question context. Confirm
   it is not a thread, because a thread becomes a chat.
5. **Two answerers.** If the teacher answers a doubt Senpai has already answered, does the teacher's
   answer replace the tutor's or sit beside it? This pack keeps one answerer per doubt and no
   thread; confirm that a teacher can still add a correction without turning the page into a
   conversation.
6. **Weekend answers.** A weekend answer counts toward the week. Confirm, per D4.
7. **Report audio.** The report shows the transcript by default. Does it also play the child's
   recording, and is that opt-in per row? Not designed here.
8. **Poem read-back.** Stanza-by-stanza read-back is proposed. Confirm before building.
