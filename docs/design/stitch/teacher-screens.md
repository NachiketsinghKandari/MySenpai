# Teacher surface: Stitch prompt pack

Status: design input, 9 Dec 2026.
Direction: Marigold & Ink (`docs/design/foundation-brief.md`).
Sources: `teacher-journeys/docs/journeys/teacher.md`,
`chapter-to-recitation/docs/product/PRODUCT-BRIEF.md`,
`chapter-to-recitation/docs/product/content-model.md`,
`calm-cactus/docs/research/mysenpai-ux-audit.md`,
`duolingo-research/docs/research/duolingo-clone/04-architecture-and-data-model.md`,
`duolingo-research/docs/research/duolingo-clone/07-decision-log.md`.

**How to use this pack.** Paste §1 once at the start of a Stitch project. Then paste one screen
block at a time. Every prompt opens with `Style: the SHARED STYLE BLOCK.` — if Stitch drifts, re-paste
§1 above the screen block; it is under 250 words. Generate in screen order S1 → S12 so the shared
shell accumulates.

**Desktop.** Stitch returns one screen per prompt. Mobile is the first prompt (390×844). Where the
desktop layout differs, the prompt ends with a `1440:` line; run it as a second prompt that starts
`Same screen as before, now 1440×900:` and repeats that line.

---

## 1. Shared style block

```text
A warm paper school surface, not a SaaS dashboard and not a game.

COLOUR. Paper #F6EFDF page. Surface #FFFDF7 cards. Ink #1C1B18 text. Ink-soft #3E3A33. Muted #5E5A50 metadata. Action #F2B134 as a button fill only, always with an ink #1C1B18 label. Action-text #7A4E00 for links and accent text on paper. Progress #2F6B4F for complete and done. Partial #C98A00 for one more pass. Error #B3402E for errors, recording, and low coverage. Hairline rgba(28,27,24,0.14). Gold is never small text on paper, never a glow, never a gradient.

TYPE. Serif display — Iowan Old Style, Palatino, Georgia — for screen titles and for the chapter's own quoted text (summary, question prompt). Nunito or the system sans for all controls, labels, tables, and body. Body 16px, metadata 13px, control label 15-16px semibold, tiny field label 11px tracked uppercase. No third family.

SHAPE. Cards 18-22px radius, controls 13px, chips 999px, 1px hairlines, one soft card shadow at most, 3px press ledge on the primary button. Minimum target 44px. 20px mobile gutters, 390px mobile column, 1080px desktop column. No horizontal scroll at any width.

BANNED. Emoji. Character icons. Gradients. Glass. Blobs. Decorative illustration. Confetti. Streaks, leaves, lamps, podiums. XP, hearts, levels, leaderboards. Duolingo green, owl, or league language. More than one filled button per screen. Text shadows. Colour carrying meaning without a word beside it.
```

---

## 2. Pack boundaries

- This pack owns the twelve teacher screens only. Cross-surface screens — sign in, create account,
  join, expired code, account popover, not found, offline, loading, generic error, install — belong to
  `stitch-global.md` and are not repeated here.
- This pack closes the teacher gaps that file lists as missing: class progress and follow-up
  (its T-08) in S2 and S4, the doubt board (T-09) in S11, subject creation (T-10) in S5 and S6, and
  the no-classes first run (T-12) in S1. Its `T-04/T-05` map to S5/S6 plus S7, and `T-11` maps to S8.
- Screen IDs here are S1–S12; the global file indexes screens as T-01–T-12. Use the mapping above
  when merging, and do not read its T-numbers as journeys.
- Typography is fixed: Iowan/Palatino/Georgia for display, Nunito or the system sans for controls. No substitution.
- Desktop: this pack keeps the teacher surface to one content column with a top bar. If the global
  teacher measure (240px rail plus 880px column) is adopted, the rail replaces top-bar navigation and
  the content order below stays as specified.

## 3. Decisions this pack locks

The journey doc left six questions open. The pack answers them so the screens do not drift:

| Open question | Decision in this pack |
|---|---|
| T1 — what a teacher with no classes sees | One action: `Create your first class`. A quiet text link below for the chapter-only path. Nothing else. |
| T2 — what a class asks for at creation | Name, grade, medium, board. No subject: a class receives chapters from several subjects through assignments. No default chapter. The code is made with the class. |
| T3 — a code revoked mid-join | The code stops new joins. The child already enrolled keeps their seat. Copy says so; no silent eviction. |
| T4 — who owns a chapter | The teacher who uploaded it. Edit is author-only; assignment is per class. A shared-library chapter is read-only with a line saying why. |
| T5 — smallest useful student view | Latest session plus that student's doubts. Two blocks. No chapter ladder, no third summary. |
| T6 — audio or transcript | Transcript first, audio one tap away. No recording is a stated fact, not an error. |

Rules the whole surface obeys:

1. **Assignment is the publish gate.** There is no draft state and no Publish button. A chapter exists
   unassigned and is invisible; the only screen that makes it visible is `Assign to class` (S8). Say
   it in words: `Not assigned. No student can see this yet.`
2. **One primary action per screen**, chosen by state, and only one marigold fill is rendered.
3. **Follow-up queue, not podium.** Students are ordered by need: not started → stuck → ended early →
   landed. Never by XP, score, or completion speed. No rank is shown to anyone.
4. **Numbers are questions, never points or marks.** `4 of 6 questions`, `84 of 168 questions`.
5. **Subjects are teacher-creatable and belong to the chapter, not the class.** A class is a grade,
   medium, and board; it receives chapters from several subjects through assignments. The chapter
   upload picker offers catalog names whose grade range includes the chosen grade, plus `New subject`.
   A created subject is local until an admin shares it.
6. **Doubts are child-private, teacher-visible.** An open doubt shows the teacher who asked. A pinned
   explanation never carries a name. No reply box, no chat.
7. **UI copy is English.** Hinglish appears only inside a child's transcript, because that is what she
   said. No Hinglish chrome.
8. **No streak, leaf, lamp, or celebration on the teacher surface.** The teacher's reward is the queue
   getting shorter.

---

## 4. Journey → screen matrix

| ID | Journey | The teacher's question | Screens | Ends when |
|---|---|---|---|---|
| T1 | Teacher onboarding | What needs me today? | S1 → S3 → S4 | the class exists with a code and one next action is named |
| T2 | Create a class | Where do these students go? | S2 → S3 → S4 | the class exists with a code and a link |
| T3 | Add students | How do they get in? | S4 → invite sheet | the code or link is shared |
| C1 | Chapter ingestion | How does my textbook become questions? | S2/S4 → S5 → S6 → S7 | 6 questions are checked and saved, still invisible |
| G1 | The gate | How do they get it? | S7/S4 → S8 → S4 | the assignment exists; 28 students can see it |
| T5 | Review a student | How is Meera doing? | S4/S2 → S9 | the teacher sees progress and 2 doubts |
| T6 | Review a session | What did she actually say? | S9/S4 → S10 | the teacher has heard or read it and has the next step |
| D1 | Doubt board | What is the class asking? | S2/S4 → S11 → pin sheet | an explanation is pinned with no name |
| A1 | Shared content (later) | What does the school own? | S12 | later; operator script today |

### Screen index

| ID | Screen | Purpose | Route | Entry | Exit |
|---|---|---|---|---|---|
| S1 | Studio, no classes | start the first class | `/teacher` | first teacher sign-in, 0 classes | S3, S5 |
| S2 | Studio, working | choose who to look at | `/teacher` | after S3, S4, S10 | S4, S8, S9, S10, S11 |
| S3 | Create class | make the class and its code | `/teacher/new-class` (route-backed sheet over S2) | S1 or S2 `New class` | S4 |
| S4 | Class detail | roster, assignment, invite | `/teacher/classes/:id` | S3, S2, S8 | S8, S9, S11 |
| S5 | Upload | get the page in | `/teacher/upload` | S2 `Add a chapter`, S4 empty state | S6 |
| S6 | Review extraction | check the model's reading | `/teacher/upload`, step 2 | S5 `Read questions` | S7 |
| S7 | Chapter editor | read and edit the chapter | `/teacher/chapters/:id` | S6 save, S2 chapter row | S8 |
| S8 | Assign to class | make the chapter visible | `/teacher/chapters/:id/assign` | S7 primary, S4 `Assign a chapter` | S4 |
| S9 | Student detail | how is this child doing | `/teacher/students/:id` | S4 roster, S2 student row | S10 |
| S10 | Session detail | what did she actually say | `/teacher/sessions/:id` | S9 primary, S2 recent row | back to S9 |
| S11 | Doubts board | answer once, pin without a name | `/teacher/doubts?class=&chapter=` | S2 doubt count, S4 doubts link | S11 pinned state |
| S12 | Admin, shared content | see what is shared | `/admin/chapters` | operator only, later | — |

Routes S1, S2, S4, S5, S7, S9, S10 exist today. S3, S8, S11, S12 are proposed and marked below.

---

## 5. Component vocabulary

| Component | Where | Shape |
|---|---|---|
| `StudioHeader` | S1, S2, S4–S11 | 56px bar, serif wordmark left, current class breadcrumb, teacher name muted right. Never holds a primary action. |
| `GateStrip` | S7, S8, S4 | One line, 13px, paper-deep fill, 1px hairline, 13px radius, brick text when unassigned, jade when assigned. Always names the consequence. |
| `ActionBar` | all mobile | Sticky bottom, paper fill, top hairline, one marigold button, safe-area inset, 12px fine print above when needed. |
| `NeedTag` | S2, S4, S9 | Words first: `Not started`, `Stuck on question 4`, `Ended at question 2`, `Landed 6 of 6`. Muted, brick, brick, jade. |
| `RosterRow` | S4 | Mobile: name, `4 of 6 questions`, `2 days ago`, need tag. Desktop: table row. Whole row is one 44px+ target. |
| `FollowupRow` | S2 | One student, one reason, one age. No avatar image, no score. |
| `QuestionRow` | S7, S9, S10 | Number, serif prompt, `4 key points`, state word. One tap opens. |
| `DoubtCard` | S11, S9 | Author line, chapter chip, serif question, age, `Open`/`Resolved`, one quiet action `Answer and pin`. |
| `SubjectPicker` | S5, S6, S7 | Grade-filtered name with range (`Science · grades 1-8`) plus a `New subject` row. Never a free-text subject field. |
| `SourceTabs` | S5 | Three segmented tabs: `Photos`, `PDF`, `Paste text`. Ink underline on the active tab, no fill. |
| `Sheet` | S3, S4 invite, S8 on mobile, S11 pin | Full-height mobile sheet with a 20px gutter; 480px centred dialog on desktop; paper background, hairline top edge, no backdrop blur. |

---

## 6. State contract

Every screen designs these eight. Per-screen notes below only say what differs.

- **Loading** — skeleton with the final geometry (rows, cards, table lines), never a lone spinner.
  One polite line names the object: `Opening the class roster`. No layout shift when data lands.
- **Empty** — one sentence of fact, then the screen's action if the screen has nothing else. No
  illustration, no mascot, no "Oops".
- **Error** — one sentence naming the object and the next act: `The roster did not load. Try again.`
  Stale content stays on screen under a 44px strip with `Try again`. Never print transport text
  (`Failed to fetch`, `Request failed (500)`), never replace a loaded screen with a full-page error.
- **Disabled** — paper-deep fill, muted label, no press ledge, `aria-disabled`, and the reason in text
  beside the control, never in a tooltip. Disabled is not a tooltip's job.
- **Focus** — 2px ink ring, 2px offset, plus a 1px paper inner ring so it reads on paper and on
  surface. On a marigold fill the ring is ink with a paper gap. Never removed, never gold on gold.
- **320px** — one column, 16px gutters, tables become stacked label/value rows, the primary action is
  full width, long names wrap and never ellipsize, no horizontal scroll.
- **Reduced motion** — sheets appear, rows settle, and numbers change with no transition. No
  celebration exists on this surface, so there is nothing to disable but easing.
- **200% text** — no fixed row heights, everything reflows, the roster becomes a list at 150% and
  above, the primary action keeps 44px, labels wrap without truncation. Test the gate strip at three
  lines and the assignment consequence at four.

---

## 7. Screens

### S1 · Teacher Studio, no classes

**Route** `/teacher` · **Journey** T1 · **State** zero classes.

**Purpose** Answer the first five minutes: what is this, and what is the one thing to do. A teacher
who signs up on a phone between periods must be able to start a class without reading a tour.

**Mobile** 20px gutters. Header bar 56px. Eyebrow at 40px from the bar. Serif headline 30/34. One
body line at 16/24, max 34ch. Marigold button full width at 48px, 16px below the body. A single quiet
text link 14px under it. Bottom 40% is empty paper. The screen should look unfinished in the way a
blank page looks unfinished, not empty in the way a broken screen does.

**Desktop** Same column, 560px, left-aligned at 12% from the top. Button 320px, not full width.
Nothing added to fill the width: no feature grid, no sample screenshot, no illustration.

**Components** `StudioHeader`, serif headline, body, primary button, quiet text link.

**Copy**
- Eyebrow: `Teacher studio`
- Headline: `Start with one class.`
- Body: `A class takes a name, a grade, a medium, and a board. You get a join code the moment it exists.`
- Primary: `Create your first class`
- Quiet link: `Add a chapter without a class`

**States**
- Loading — skeleton 3 lines plus a 48px block, `Opening the studio`.
- Empty — this screen is the empty state; it does not repeat "no classes" in a second place.
- Error — `The studio did not open.` + `Try again`; the quiet link stays visible.
- Disabled — never; the only action here navigates and cannot be disabled.
- Focus — primary takes the ink ring on paper; verified against the marigold fill.
- 320px — headline drops to 28/32, body to 15/23, gutters 16px, button full width 48px.
- Reduced motion — the page renders in place; no fade, no slide.
- 200% text — headline three lines, body five, link wraps to two; nothing clipped, button still 44px.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Teacher Studio, first run with zero classes. Mobile 390×844.
Top bar 56px: 28px sprout app mark left (no text wordmark), muted "Sunita Rao" right, hairline under.
One column, 20px gutters, content starts 40px below the bar.
Eyebrow 11px tracked: "TEACHER STUDIO".
Serif headline 30/34: "Start with one class."
Body 16/24, max 34ch: "A class takes a name, a grade, a medium, and a board. You get a join code the moment it exists."
16px gap, then one marigold button, full width, 48px, 13px radius, ink label: "Create your first class".
14px below, a quiet ink text link with an action-text underline: "Add a chapter without a class".
Lower 40% is plain paper. No card, no illustration, no icon, no second button.
1440: same column 560px wide, left aligned, button 320px.
```

---

### S2 · Teacher Studio, working

**Route** `/teacher` · **Journeys** T1, T5, D1 · **State** one or more classes.

**Purpose** Answer "what needs me today" in one screen: who to look at, what is running, what is
waiting. This is a queue with a class list under it, not a dashboard and not a scoreboard.

**Mobile** Header. Serif headline plus a one-line fact strip. Follow-up block: an 11px label, then four
rows of 64px, name 16px semibold, reason 13px, age 12px muted, first row on paper-deep. `Classes`
section: three cards 84px tall, name 18px serif, fact line 13px, code chip and `Open`. `Your chapters`
collapses to three rows with a `Not assigned` tag where true. `Recent recitations` last, three rows,
never more. Sticky `ActionBar` with one marigold `Review Meera first`.

**Desktop** 1080px, two columns: 720px left holds follow-up then classes; 320px right holds recent
recitations then a `3 open doubts` link. No sidebar, no top nav expansion.

**Components** `StudioHeader`, `FollowupRow`, class card, chapter row, `GateStrip`-style `Not
assigned` tag, `ActionBar`.

**Copy**
- Eyebrow: `Teacher studio`
- Headline: `What the class said.`
- Facts: `3 classes · 71 students · 12 recitations this week`
- Queue label: `Follow-up · 4 students`
- Row 1: `Meera` / `Class 7B · stuck on question 4: stomata` / `2 days ago`
- Row 2: `Aryan` / `Class 7B · not started` / `Assigned Monday`
- Row 3: `Ishan` / `Class 6C · ended at question 2` / `Yesterday`
- Row 4: `Fatima` / `Class 7B · 6 of 6 complete` / `Monday`
- Primary: `Review Meera first`
- Class card: `Class 7B` / `28 students · 84 of 168 questions this week · 3 open doubts` / code
  `7B-K4M2` / `Open`
- Chapter row: `Nutrition in plants` / `6 questions · 1 class · 1 assignment`
- Unassigned row: `The Road Not Taken` / `6 questions · not assigned` + tag `Not assigned`
- Recent: `Meera · Nutrition in plants · 4 of 6 · 2 days ago`

**States**
- Loading — four 64px skeleton rows, then two 84px card skeletons, `Opening the studio`.
- Empty — never reached; zero classes renders S1 instead. Zero queue shows `Everyone has been heard
  this week.` and the primary becomes `Assign the next chapter`.
- Error — strip above the queue: `The studio did not load. Showing the last copy.` + `Try again`;
  cards stay.
- Disabled — primary is disabled only while a row is opening, label `Opening Meera…`, reason line
  `One moment.`
- Focus — row focus uses the ink ring inset by 2px so the row does not jump.
- 320px — facts wrap to two lines, class card grows to 96px, code chip truncates the label but never
  the code.
- Reduced motion — rows do not animate in; the queue is simply present.
- 200% text — four queue rows become eight lines each; the sticky bar keeps 44px and the page
  scrolls under it.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Teacher Studio, working. Mobile 390×844.
Top bar: 28px sprout app mark left (no text wordmark), muted "Sunita Rao" right.
Eyebrow "TEACHER STUDIO", serif headline "What the class said.", fact line 13px: "3 classes · 71 students · 12 recitations this week".
Follow-up block: label 11px tracked "FOLLOW-UP · 4 STUDENTS". Four rows, 64px, hairline between. Row 1 on paper-deep: "Meera" bold, "Class 7B · stuck on question 4: stomata" 13px, "2 days ago" 12px muted. Row 2 "Aryan · Class 7B · not started". Row 3 "Ishan · Class 6C · ended at question 2". Row 4 "Fatima · Class 7B · 6 of 6 complete" with the reason in jade.
Section "Classes": three cards, name 18px serif, fact "28 students · 84 of 168 questions this week · 3 open doubts", code chip "7B-K4M2", quiet "Open".
Section "Your chapters": three rows, one tagged "Not assigned" in brick.
Sticky bottom bar: one marigold button "Review Meera first".
1440: 1080px, two columns. Left 720px queue and classes. Right 320px three recent recitations and a "3 open doubts" link.
No streak, no leaf, no rank, no XP, no second filled button.
```

---

### S3 · Create class

**Route** `/teacher/new-class`, rendered as a route-backed sheet over S2 · **Journey** T2.

**Purpose** Create the class in under a minute on a phone: name, grade, medium, board. The class is
deliberately not tied to a subject; it receives chapters from several subjects through assignments.

**Mobile** Full-height sheet, paper, 20px gutters. Serif title 24 with a quiet `Cancel` at the right,
44px target. Four fields, 13px radius, 48px tall, 16px apart, label 12px semibold. Name prefilled
`Class 7B`. Grade select shows `Class 7`. Medium and board share one row of two selects, `English` and
`CBSE`. Helper at 13px muted, then one 12px line about subjects. Sticky bar: `Create Class 7B`,
enabled when the name is present.

**Desktop** 480px dialog, centred, 24px padding, paper, hairline, no backdrop blur (dim paper at 40%).
Button right-aligned 180px. Same four fields; medium and board stay on one row.

**Components** `Sheet`, field, select, `ActionBar`.

**Copy**
- Title: `New class`
- Fields: `Class name` / `Grade` / `Medium` / `Board`
- Values: `Class 7B` · `Class 7` · `English` · `CBSE`
- Helper: `A code and a link are made with the class. You can share either one.`
- Subject note: `Chapters bring their subject. This class can take chapters from more than one.`
- Primary: `Create Class 7B`

**States**
- Loading — no initial read; the sheet opens fully formed. On submit the primary becomes
  `Creating Class 7B…`, the fields lock with their values kept, then S4 opens.
- Empty — the blank form is the empty state: name empty, grade `Class 7`, medium `English`, board
  `CBSE`; the primary is disabled with its reason.
- Error — inline above the primary: `Could not create the class. Try again.` Field values stay.
- Disabled — name empty: paper-deep fill, muted `Create Class 7B`, reason line `Add a class name.`
  Never a tooltip.
- Focus — first field focused on open; focus ring on selects matches inputs.
- 320px — sheet full height, 16px gutters, all four fields stack, the button stays above the safe
  area.
- Reduced motion — sheet appears without a slide; the dialog does not scale.
- 200% text — labels wrap to two lines, selects grow past 48px, the helper and subject note become
  three lines each, the sticky button stays visible above the safe area.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Create class, a full-height sheet. Mobile 390×844.
Header: serif "New class" left, quiet text "Cancel" right, 44px target.
Four fields, 16px apart, 13px radius, 48px tall, 12px semibold labels:
1 "Class name" text, value "Class 7B".
2 "Grade" select, value "Class 7".
3 One row, two selects: "Medium: English", "Board: CBSE".
Helper 13px muted: "A code and a link are made with the class. You can share either one."
Second line 12px muted: "Chapters bring their subject. This class can take chapters from more than one."
Sticky bottom: marigold button full width "Create Class 7B", enabled.
1440: 480px centred dialog on paper dimmed 40%, same fields, button right aligned 180px. No blur.
No subject field. No illustration, no second button, no emoji, no gradient.
```

---

### S4 · Class detail

**Route** `/teacher/classes/:id` · **Journeys** T3, G1, T5, D1.

**Purpose** The class's home: who is in it, how to get them in, what is assigned, and who needs a look.
The primary action is chosen by class state so the screen always has exactly one next step.

**Mobile** Back link `Studio`. Eyebrow with the curriculum line. Serif headline 28. Fact strip 13px.
Code chip plus quiet `Invite students`. Primary full width. `Needs a look` — three rows, need-ordered.
`Assignment` card: chapter, `22 of 28 submitted`, due, tag `Open`. `Roster · 28` — stacked rows:
name 16px semibold, `4 of 6 questions` 13px, age 12px muted, need tag right. `3 open doubts` as the
last quiet link.

**Desktop** 1080px, two columns: roster table 680px left with columns Student / Last recitation /
Progress / Open; right rail 320px with the assignment card, invite block with code and link, and the
doubts link. `Needs a look` spans the top of the left column as four compact rows.

**Components** `StudioHeader`, `GateStrip` (assigned state), `NeedTag`, `RosterRow`, `ActionBar`,
invite `Sheet`.

**Primary action by state**
- 0 students → `Share the invite` (opens the sheet)
- students, no open assignment → `Assign a chapter`
- open assignment → `Review 3 pending` (filters the roster to pending)
Never render two of these. The label is the visible answer to "what now".

**Copy**
- Eyebrow: `Class 7 · CBSE · English`
- Headline: `Class 7B`
- Facts: `28 students · 1 open assignment · 84 of 168 questions this week`
- Code: `7B-K4M2` · `Invite students`
- Primary (open assignment): `Review 3 pending`
- Needs: `Meera · stuck on question 4` / `Aryan · not started` / `Ishan · ended at question 2`
- Assignment: `Nutrition in plants` / `22 of 28 submitted · due Friday` / `Open`
- Assignment edit (author only): quiet `Edit` on the assignment card — title, due date, and
  close (`Closed` tag replaces `Open`). The endpoint exists today; the UI is pending. Closing
  never deletes submitted work.
- Roster header: `Roster · 28` / `Ordered by need`
- Row: `Meera` / `4 of 6 questions` / `2 days ago` / `Stuck on question 4`
- Empty roster: `No one has joined yet. Share the code 7B-K4M2 or the link.`
- Invite sheet: `Class 7B` / `Code 7B-K4M2` / `Link mysenpai.app/join/7B-K4M2` / `Copy code`,
  `Copy link`, `Make a new code` (quiet, with `The old code stops working. Enrolled students stay.`)

**States**
- Loading — four 64px rows on mobile, three table skeletons on desktop, `Opening the class roster`.
- Empty — roster: the copy above plus the primary `Share the invite`. Assignments: `Nothing is
  assigned to Class 7B yet.` + `Assign a chapter`.
- Error — strip under the header: `Part of the class did not load.` + `Try again`; loaded sections
  stay.
- Disabled — `Review 3 pending` is never disabled; `Make a new code` is disabled for 3 seconds after
  use with `A new code was just made.`
- Focus — the first roster row and the invite chip both take the ink ring; the row ring is inset.
- 320px — table becomes stacked rows, the curriculum eyebrow wraps to two lines, the primary is full
  width, code chip stays 44px.
- Reduced motion — no row entrance; the filtered roster re-renders in place.
- 200% text — columns drop at 150%, each row becomes five lines, `Ordered by need` moves under the
  header instead of beside it.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Class detail for Class 7B. Mobile 390×844.
Back link "Studio". Eyebrow 12px: "Class 7 · CBSE · English". Serif headline "Class 7B". Facts 13px: "28 students · 1 open assignment · 84 of 168 questions this week".
Chip row: paper-deep chip "7B-K4M2" with a copy glyph, and a quiet text link "Invite students".
Primary full width, marigold: "Review 3 pending".
Section "Needs a look": three rows, first "Meera · stuck on question 4" with the reason in brick, then "Aryan · not started", "Ishan · ended at question 2".
Section "Assignment": card with serif "Nutrition in plants", "22 of 28 submitted · due Friday", tag "Open" in jade outline.
Section "Roster · 28" and a 12px muted "Ordered by need". Stacked rows, each 64px: name, "4 of 6 questions", "2 days ago", need tag right.
Last line: quiet text link "3 open doubts".
1440: two columns. Left 680px roster table with Student / Last recitation / Progress / Open. Right 320px rail with the assignment card, invite block, doubts link.
No podium, no rank number, no streak, no leaf, no XP, no second filled button.
```

---

### S5 · Upload a chapter

**Route** `/teacher/upload` · **Journey** C1 · **State** step 1 of 2.

**Purpose** Turn a textbook page into a reviewable extraction with the least work: photos from a phone,
a PDF from a laptop, or pasted text. This is where the chapter takes its subject; the class never does.

**Mobile** Back link `Studio`. Serif headline 30. Lead 16/24, two lines. Segmented tabs 44px. Drop
area: paper surface, 1px dashed hairline, 18px radius, 160px, icon-free, `Choose photos` in ink
semibold plus a 13px line. File chips below, each 44px with a remove target. Grade and subject row.
Optional name field. Sticky `Read questions`. 12px fine print above the button.

**Desktop** 720px column. Tabs horizontal, drop area 220px, grade, subject, and name share one row of
three. Button 280px left-aligned, fine print under it.

**Components** `SourceTabs`, drop area, file chip, `SubjectPicker`, field, `ActionBar`.

**Copy**
- Headline: `Add a chapter.`
- Lead: `Photograph the pages, upload the PDF, or paste the text. We read the questions; you check
  them.`
- Tabs: `Photos` / `PDF` / `Paste text`
- Photos: `Add up to 8 photos` / `Straight, bright pages read best.`
- PDF: `Choose a PDF` / `Up to 20 pages. Text PDFs are read directly; scanned pages fall back to
  photos.`
- Paste: `Questions and answers` / placeholder `Q1. What is photosynthesis?` then `Ans. Photosynthesis
  is the process in which green plants make food using sunlight.`
- Fields: `Grade: Class 7` · `Chapter name (optional)`
- Subject: `Science · grades 1-8` · `New subject`
- Subject data, offered for Class 7: `Mathematics 1-10`, `Science 1-8`, `Social Science 1-8`,
  `History 6-10`, `Geography 6-10`, `English 1-10`, `Hindi 1-10`, `Marathi 1-10`. Hidden because the
  range excludes grade 7: `Physics 9-10`, `Chemistry 9-10`, `Biology 9-10`.
- New subject: `Name` / `Grades from` / `Grades to` / `Add subject` /
  `Only you can see this subject until it is shared.`
- Grade change: `Changing the grade re-filters the subject list.`
- Placeholder: `We name it from the page.`
- Primary: `Read questions`
- Fine print: `A model reads the page. Nothing is saved until you check it.`

**States**
- Loading — button becomes `Reading your questions…` at 70% opacity, inputs are disabled with their
  values kept, plus `This takes about 20 seconds for 4 pages.`
- Empty — no file, no text: primary disabled, reason `Add pages or paste the text first.`
- Error — two kinds, deliberate: `That file is larger than 20 MB.` (field-level, brick, under the
  chip) and `That material could not be read. Try again.` (above the button). Raw errors never shown.
- Disabled — see empty; also subject empty shows `Choose a subject to continue.`
- Focus — drop area is a real button with the ink ring and a 44px target; file remove is 44px.
- 320px — tabs keep three equal columns at 13px, drop area 140px, the three fields stack.
- Reduced motion — no drag-over animation; the drop area changes hairline colour and border only.
- 200% text — tabs wrap to two rows or become a stacked list, drop area grows to fit, the fine print
  becomes four lines above the button.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Upload a chapter, step 1. Mobile 390×844.
Back link "Studio". Serif headline "Add a chapter." Lead 16/24: "Photograph the pages, upload the PDF, or paste the text. We read the questions; you check them."
Segmented control, three equal tabs, ink underline on active: "Photos", "PDF", "Paste text". PDF selected.
Drop area: surface fill, 1px dashed hairline, 18px radius, 160px tall, centred: "Choose a PDF" 16px semibold, and 13px muted "Up to 20 pages. Text PDFs are read directly; scanned pages fall back to photos."
Below: one 44px file chip "nutrition-in-plants.pdf · 4 pages · 2.1 MB" with a 44px remove button.
Row: "Grade: Class 7" select and "Science · grades 1-8" subject picker with "New subject" under it.
Field "Chapter name (optional)" with placeholder "We name it from the page."
Sticky bottom: marigold "Read questions" full width; 12px muted note above: "A model reads the page. Nothing is saved until you check it."
1440: 720px column, tabs in one row, drop area 220px, fields in one row of three, button 280px.
No illustration, no gradient, no upload mascot, no second filled button.
```

---

### S6 · Review extraction

**Route** `/teacher/upload`, step 2, same route · **Journey** C1 · **State** extraction returned.

**Purpose** The teacher's real work: check what the model read, fix it, and see the page it came from.
Nothing is saved yet, and the copy says so.

**Mobile** Back link `Change material`. Kicker `6 questions found · Nutrition in plants`. Serif
headline 28 `Check what we read.` Name field. Class and subject row. `Check against the page`: a
horizontal strip of page thumbnails 72px, tap to open full screen, with a 13px note under it when a
page fell back to an image. `Summary` editable paragraph. `Notes` chips with `Add a note`. Six question
cards separated by hairlines, each with `Question 1` label, serif prompt 20, answer 15 ink-soft,
`4 key points` expandable, quiet `Edit` and a 44px mic button on the right. Card 3 carries a brick note when the answer looks
short. Muted voice hint under the cards. Sticky `Save and continue`.

**Desktop** Two columns: 420px left sticky holds page thumbnails and the summary; 620px right holds
the question cards. The voice hint sits under the summary; every question card carries its mic beside `Edit`. The single save action sits top right in the
header; there is no second docked action on desktop.

**Components** `QuestionRow` (editable, per-question mic), thumbnail strip, `SubjectPicker`, chips,
`ActionBar`.

**Copy**
- Kicker: `6 questions found · Nutrition in plants`
- Headline: `Check what we read.`
- Fields: `Grade: Class 7` · `Science · grades 1-8` · `Chapter name`
- Page strip label: `Page 2 of 4` · `Open`
- Page fallback: `Page 3 had no text. We read it as an image.`
- Summary: `Green plants make food using sunlight, water and carbon dioxide.`
- Notes: `chlorophyll` · `stomata` · `guard cells` · `Add a note`
- Question 1: `What is photosynthesis?` / answer / `4 key points`
- Question 3 note: `The answer is short. Check the page.`
- Voice: a 44px mic on every question card (`Say the change for question N`); hint
  `Tap a mic and say the change, or tap Edit to type it.` (Replaces the pilot's disabled voice row,
  12 Dec 2026.)
- Primary: `Save and continue`
- Blocker: `Write the question and answer for every item before saving.`

**States**
- Loading — six 120px skeletons and a 72px thumbnail strip, `Reading the pages`. Framed mobile +
  desktop as Review Extraction — Reading the Pages, the screen this loading state sits on.
- Empty — extraction found nothing: `We could not find questions on these pages.` + `Paste the text
  instead` (switches to the paste tab with the pages kept).
- Error — per item: the short-answer note is a warning, not an error. Save failure: `The chapter was
  not saved. Your edits are still here.` + `Try again`.
- Disabled — `Save and continue` is paper-deep while any question has an empty prompt or answer, with
  the blocker line above it. While saving, the per-question mics disable with the fields.
- Focus — editing a question moves focus to its prompt and back to `Edit` on save.
- 320px — the page strip becomes two thumbnails plus `+2 pages`, question cards lose the side `Edit`
  and gain a full-width quiet `Edit` at the bottom.
- Reduced motion — no accordion easing; `4 key points` opens instantly.
- 200% text — answer and key points reflow, the 72px thumbnails stay 72px, the per-question mic row
  wraps under the prompt.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Review extraction, step 2. Mobile 390×844, long scroll.
Back link "Change material". Kicker 13px: "6 questions found · Nutrition in plants". Serif headline "Check what we read."
Name field "Chapter name", value "Nutrition in plants". Row: "Grade: Class 7", "Science · grades 1-8" with "New subject" under it.
Block "Check against the page": a horizontal strip of three 72px page thumbnails with a 1px hairline, caption "Page 2 of 4".
Block "Summary": an editable two-line paragraph "Green plants make food using sunlight, water and carbon dioxide."
Block "Notes": three chips "chlorophyll", "stomata", "guard cells", plus a quiet "Add a note".
Six question cards, hairline separated: label "Question 1", serif prompt 20px "What is photosynthesis?", answer 15px ink-soft, "4 key points" expandable, quiet "Edit" right. Question 3 shows a brick note "The answer is short. Check the page."
Each card header also carries a 44px mic button beside Edit (aria-label "Say the change for question N"); muted hint under the cards: "Tap a mic and say the change, or tap Edit to type it."
Sticky bottom: marigold "Save and continue".
1440: 420px sticky left column with pages and summary, 620px right with the question cards.
No illustration, no confetti, no second filled button.
```

---

### S7 · Chapter editor

**Route** `/teacher/chapters/:id` · **Journeys** C1, G1 · **State** saved, not assigned.

**Purpose** The chapter's permanent home: source, summary, notes, questions. The gate strip is the
most important element on the screen, because this is where a teacher would expect a Publish button
and there isn't one.

**Mobile** Back link `Studio`. Eyebrow curriculum line. Serif headline 28. `GateStrip` directly under
the title. Four cards: `Source` (three thumbnails, `Read the source text`), `Summary` (two lines),
`Notes` (two groups, chips), `Questions · 6` (six rows). Quiet `Edit questions` under the list.
Sticky `Assign to class` plus a 12px line `Assignment is the only publish. There is no draft.`

**Desktop** 760px column. Questions in two columns of three. Source card holds four thumbnails on one
row. The gate strip spans the full column width and sits in line with the eyebrow on wide screens.

**Components** `GateStrip`, `QuestionRow`, page thumbnails, notes chips, `ActionBar`.

**Copy**
- Eyebrow: `Science · Class 7 · CBSE · English`
- Headline: `Nutrition in plants`
- Gate strip: `Not assigned. No student can see this yet.`
- Gate strip, assigned: `Assigned to Class 7B and Class 8A. 52 students can see it.`
- Source: `4 pages` · `18 lines of text` · `Read the source text`
- Summary: `Green plants make food using sunlight, water and carbon dioxide.`
- Notes: `Key points` — `chlorophyll`, `stomata`, `guard cells`; `Vocabulary` — `transpiration`,
  `starch`
- Questions: `1` `What is photosynthesis?` `4 key points` … `6` `Why do stomata close at night?`
  `3 key points`
- Primary: `Assign to class`
- Fine print: `Assignment is the only publish. There is no draft.`
- Shared-library note (when not the author): `This chapter is in the shared library. You can read it
  here; only its author can edit it.`

**States**
- Loading — gate strip skeleton 44px, then four card skeletons, `Opening the chapter`.
- Empty — no questions: `This chapter has no questions yet.` + `Add questions` (returns to S5 with
  the source kept).
- Error — strip: `The chapter did not save.` + `Try again`; edits stay in the fields.
- Disabled — not the author: `Assign to class` stays enabled (assignment is per class), `Edit
  questions` is hidden, and the shared-library note explains it. This is the only screen where an
  action is absent rather than disabled, because a read-only affordance would be a lie.
- Focus — gate strip link and each question row take the ink ring; rows are 56px.
- 320px — thumbnails 56px, three per row, question rows grow to 72px, the gate strip wraps to three
  lines, fine print moves above the button.
- Reduced motion — cards render in place; no stagger.
- 200% text — the gate strip becomes four lines, question rows six, the sticky bar keeps 44px and
  covers one row less of content.

#### Edit by instruction (S7 state) — added 13 Dec 2026

The app shipped this before the design knew: a teacher says or types what should change, Senpai
proposes the edit, the teacher checks the diff and applies it. Spec caught up to the app; frames
follow (Batch 10 in `REVIEW.md`).

**Route** `/teacher/chapters/:id` (state of S7) · **Entered from** quiet `Edit by instruction`
beside `Edit questions`, author only — hidden for shared-library non-authors, same rule as manual
edit. **Exits to** S7 with the change applied, or discarded unchanged.

**Mobile** A sheet over the editor (sticky `Assign to class` hidden while open — one gold at a
time). Instruction field 15px, min 3 rows, with a 44px mic at its right edge (D7 inline voice):
tap the mic and dictate, or type — one correction path, never two copies. Below: quiet `Discard`
and gold `Suggest a change`. While suggesting, one status line: `Reading your instruction…`.
On proposal, the sheet lists each changed field as `Current` (muted, struck only where the words
actually change) against `Suggested`, for the one question the instruction names. Two warnings
can appear above the gold button:
- Traps cleared by the proposal: `This clears the trap on question 3.` in brick, 13px.
- New wording not in the chapter source: checkbox `Use this wording even though it is not from
  the page.` — gold `Apply change` stays disabled until it is ticked.
Gold `Apply change` applies through the same save path as manual edits and writes an audit record
(instruction, author, time, override used) that never reaches a child screen. If the question
changed since the suggestion was made: `This question changed since you asked. Ask again.` —
instruction kept, proposal dropped. While a manual draft is dirty anywhere on S7, the sheet opens
with `Finish or discard your edits above first.` and the field disabled. `Discard` keeps the typed
instruction in the field if the sheet is reopened in the same visit.

**Desktop** Same sheet, 560px centred; Current/Suggested as two columns on surface cards.

**States** Proposing (status line, field locked) · Proposal (above) · Stale (above) · Error —
`Senpai could not use that instruction.` + server reason in 13px brick; instruction and field
kept · Unsupported STT — mic hidden, typing only (same rule as S6) · Reduced motion — sheet
renders in place.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Edit by instruction, a sheet over the chapter editor. Mobile 390x844.
Sheet headed "Edit by instruction", serif 20px. One field, 3 rows, placeholder "Say what should
change, for example: make the answer shorter." A 44px rounded-square ink mic button at the
field's right edge. Below the field, two rows: label "Current" muted with the old answer text;
label "Suggested" with the new answer text, changed words in jade. A brick 13px line: "This
clears the trap on question 3." An unchecked checkbox row: "Use this wording even though it is
not from the page." Bottom: quiet "Discard" left, one marigold button "Apply change" right,
disabled-looking at 45% opacity. Behind the sheet, the editor is dimmed; no sticky bar visible.
1440: sheet 560px centred, Current and Suggested side by side in two cards.
No chat bubbles, no avatar, no second gold button.
```

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Chapter editor. Mobile 390×844.
Back link "Studio". Eyebrow 12px: "Science · Class 7 · CBSE · English". Serif headline "Nutrition in plants".
Directly under the title, a gate strip: paper-deep fill, 13px radius, 1px hairline, a 3px brick left edge, text 13px in brick: "Not assigned. No student can see this yet."
Card "Source": three 64px page thumbnails and a quiet "Read the source text" link, caption "4 pages · 18 lines of text".
Card "Summary": two lines 15px.
Card "Notes": label "KEY POINTS" with chips "chlorophyll", "stomata", "guard cells"; label "VOCABULARY" with chips "transpiration", "starch".
Card "Questions · 6": six rows, number, serif prompt, "4 key points" 13px muted. Quiet "Edit questions" under the list.
Sticky bottom: marigold "Assign to class" full width, and 12px muted centred below it: "Assignment is the only publish. There is no draft."
1440: 760px column, questions two columns of three.
No publish button, no draft badge, no illustration, no second filled button.
```

---

### S8 · Assign to class — the publish gate

**Route** `/teacher/chapters/:id/assign` · **Journey** G1 · **State** the only visible transition.

**Purpose** The single screen where content becomes visible to children. It must read as a
consequence, not a formality: who gets it, when, and that nobody sees it until this happens.

**Mobile** Back link with the chapter name. Serif headline 28. Chapter summary card with a 48px
thumbnail. Class checkbox rows 64px, whole row a target, ink checkbox, selected row on surface with a
hairline. Optional title and due date. Consequence block: paper-deep, 3px brick left edge, 14px/22
text. Sticky primary whose label names the class and count. Quiet `Cancel` above as a text link.
One class is the default; a second tap makes it two, which is why the rows are checkboxes and not
radios.

**Desktop** 560px centred column. Checkbox rows become a 3-row list with student counts
right-aligned. Button 320px, left-aligned, consequence block directly above it.

**Components** `Sheet` on mobile, checkbox row, date field, `GateStrip` variant (pre-assignment),
success card, `ActionBar`.

**Copy**
- Headline: `Assign to a class.`
- Chapter card: `Nutrition in plants` / `6 questions · Class 7 · Science`
- Field: `Class`
- Options: `Class 7B · 28 students` / `Class 8A · 24 students` / `Class 6C · 19 students`
- Field: `Assignment title` / value `Nutrition in plants`
- Field: `Due` / value `Friday, 12 December` / quiet `Clear`
- Consequence: `When you assign, 28 students in Class 7B can open this chapter tonight. Until then, no
  one can.`
- Consequence, two classes: `When you assign, 52 students in 2 classes can open this chapter tonight.
  Until then, no one can.`
- Primary: `Assign to Class 7B`
- Primary, two classes: `Assign to 2 classes`
- Cancel: `Cancel`
- Success: `Assigned to Class 7B.` / `28 students can see it now.` / primary `Open Class 7B` /
  quiet `Assign to another class`

**States**
- Loading — chapter card and checkbox rows skeleton, `Opening the chapter`; the primary is absent
  until data lands rather than disabled and then enabled.
- Empty — no classes: `You have no class to assign to yet.` + `Create a class`.
- Error — `The assignment was not made.` above the button + `Try again`; selections stay.
- Disabled — no class chosen: label `Choose a class`, paper-deep fill, reason `Pick who can see this
  chapter.` Only one class is required; multiple is allowed.
- Focus — checkbox rows take the ink ring inset; the ring does not move layout.
- 320px — consequence block becomes four lines, checkbox rows 72px, the primary label wraps to two lines
  and keeps 48px total height minimum.
- Reduced motion — no confirmation animation; the success card replaces the form in place.
- 200% text — checkbox rows stack the count under the name, consequence block six lines, sticky bar
  still reachable and scrollable underneath.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Assign to class — the publish gate. Mobile 390×844.
Back link "Nutrition in plants". Serif headline "Assign to a class."
Card "The chapter": 48px page thumbnail, serif "Nutrition in plants", "6 questions · Class 7 · Science".
Field "Class": three checkbox rows, 64px, hairline separated. Selected row on surface: "Class 7B · 28 students" with an ink checkbox checked. Others: "Class 8A · 24 students", "Class 6C · 19 students".
Field "Assignment title", value "Nutrition in plants". Field "Due", value "Friday, 12 December" with a quiet "Clear".
Consequence block: paper-deep, 13px radius, 3px brick left edge, 14px/22: "When you assign, 28 students in Class 7B can open this chapter tonight. Until then, no one can."
Sticky bottom: marigold "Assign to Class 7B" full width; quiet text link "Cancel" above it, 44px target.
1440: 560px centred column, counts right aligned on checkbox rows, button 320px left aligned.
No draft button, no publish button, no illustration, no second filled button, no table of options.
```

---

### S9 · Student detail

**Route** `/teacher/students/:id` · **Journey** T5 · **State** one student.

**Purpose** The smallest useful answer to "how is Meera doing": her latest chapter's six questions,
what is complete, what needs one more pass, and her own doubts. Not a report card, not a chart.

**Mobile** Back link `Class 7B`. Eyebrow class line. Serif headline 28. Facts 13px. Primary
`Open latest recitation`. Progress card: chapter name, `4 of 6 questions`, a numbered coverage rail,
then two chip rows, `Complete` in jade and `One more pass` in mustard. Doubts block: two cards, open then resolved.
Sessions block: four rows, newest first.

**Desktop** 720px column. Progress card and doubts side by side at 360px each under the header; the
session list spans the full column below. No charts, no sparkline, no percentage ring.

**Components** `StudioHeader`, numbered coverage rail, chip row, `DoubtCard` (compact), session row.

**Copy**
- Eyebrow: `Class 7B · CBSE`
- Headline: `Meera`
- Facts: `4 recitations · last spoke 2 days ago`
- Primary: `Open latest recitation`
- Progress: `Nutrition in plants` / `4 of 6 questions` / `71% of words` /
  `Complete: chlorophyll, guard cells` / `One more pass: stomata, transpiration`
- Rail cells: `1`–`4` jade with `complete` as the accessible label, `5`–`6` mustard with
  `one more pass`; the percentage is a separate label.
- Doubts: `Why do stomata close at night?` / `Nutrition in plants · Open · 2 days ago` and
  `What is transpiration?` / `Resolved · last week`
- Sessions: `Mon 7 Dec · Nutrition in plants · 4 of 6` / `Fri 4 Dec · Nutrition in plants · 6 of 6` /
  `Wed 2 Dec · Nutrition in plants · ended at question 2`
- Empty: `Meera has not finished a recitation yet. The first completed session will appear here with
  what is complete.`

**States**
- Loading — headline block skeleton, then two card skeletons, `Opening the student record`.
- Empty — no sessions: the copy above; primary hidden, replaced by `Assign a chapter` if the class
  has none open.
- Error — `That student did not load.` + `Try again`; back link stays.
- Disabled — none on this screen; the primary is a navigation.
- Focus — coverage rail cells are not individually focusable; the progress card is one link with one
  ring, so keyboard order stays short.
- 320px — chip rows become two stacked lines, rail cells 36px, the doubts cards lose the chapter chip and
  keep the state word.
- Reduced motion — no change; numbers and cells are static.
- 200% text — cells grow to 44px, chip rows become bullet lines, session rows five lines each.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Student detail. Mobile 390×844.
Back link "Class 7B". Eyebrow "Class 7B · CBSE". Serif headline "Meera". Facts 13px: "4 recitations · last spoke 2 days ago".
Primary full width marigold: "Open latest recitation".
Card "Nutrition in plants": serif 20px title, "4 of 6 questions" 13px. A numbered coverage rail, 40px circles, 6px gaps: 1-4 jade complete with paper numbers, 5-6 mustard one more pass with ink numbers, plus "71% of words" beside the rail. Two chip rows: "Complete: chlorophyll, guard cells" chips jade outline, "One more pass: stomata, transpiration" chips mustard outline.
Section "Doubts · 2": card "Why do stomata close at night?" with "Nutrition in plants · Open · 2 days ago"; second card muted "What is transpiration? · Resolved · last week".
Section "Sessions · 4": rows "Mon 7 Dec · 4 of 6", "Fri 4 Dec · 6 of 6", "Wed 2 Dec · ended at question 2".
1440: 720px column, progress and doubts side by side 360px, sessions full width below.
No streak, no leaf, no rank, no XP, no percentage ring, no chart, no second filled action.
```

---

### S10 · Session detail

**Route** `/teacher/sessions/:id` · **Journey** T6 · **State** one recitation.

**Purpose** Let the teacher hear what the child actually said and see what is complete. Summary first,
because the teacher has 40 seconds; audio and transcript second, because that is the evidence.

**Mobile** Back link `Meera`. Eyebrow with date and time. Serif headline 26 (chapter name can be
long). Facts. Summary card: complete chips, one-more-pass chips, one next-step line. Player card: marigold
`Play the recording`, speed chips, part chips. Transcript: one question group open, the rest folded
`Question by question · 6`. Each turn: speaker 11px caps, time, pause tag, text 15/23, question prompt
above in serif when present. `4 of 6` shown as words, never a ring.

**Desktop** Two columns: left 520px summary and player, sticky while scrolling; right 480px transcript
with question groups. Speed chips right-aligned in the player head.

**Components** `QuestionRow` (transcript), audio player, speed chip, part chip, one-more-pass chip row.

**Copy**
- Eyebrow: `Recitation · Mon 7 Dec, 4:12 pm`
- Headline: `Nutrition in plants`
- Facts: `Meera, Class 7B · 4 of 6 questions · 6 min 40 s`
- Complete: `chlorophyll`, `guard cells`
- One more pass: `stomata`, `transpiration`
- Score: `Words 34 of 48 · Key points 9 of 14 · 71%`
- Next step: `Ask Meera when stomata close, in one sentence.`
- Player: `Play the recording` · `1×` `1.5×` `2×` · `Questions 1-2 · 2:10` /
  `Questions 3-4 · 2:40` / `Questions 5-6 · 1:50`
- Turn: `MEERA · 11:42 · 1.5 s pause` — `Stomata woh pore hain, sir, leaf ke neeche.` — `in order`
- Turn: `TUTOR · 11:48` — `Good. Now say what closes them.`
- No audio: `No recording was saved for this session. The transcript is complete.`
- No transcript: `No transcript was saved. The recording is still here.`

**States**
- Loading — summary and player skeletons, `Opening the recitation`.
- Empty — the no-audio and no-transcript lines above, each in place of its block, never both as one
  error.
- Error — `This recitation did not load.` + `Try again`; back link stays.
- Disabled — the player's `Play` becomes `Loading audio…` with a 3-second cap, then `Try again`; it
  never sits disabled indefinitely without a message.
- Focus — player is focusable, speed chips are a `role=group` with `aria-pressed`, the transcript is a
  labelled scroll region with its own focus stop.
- 320px — facts wrap to two lines, part chips scroll horizontally inside the card only, transcript
  lines wrap without clipping the pause tag.
- Reduced motion — the audio element is native; no custom animation exists.
- 200% text — headline 24, the summary card becomes one column, chips wrap to three rows, the player
  controls stack.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Session detail. Mobile 390×844.
Back link "Meera". Eyebrow "Recitation · Mon 7 Dec, 4:12 pm". Serif headline "Nutrition in plants". Facts 13px: "Meera, Class 7B · 4 of 6 questions · 6 min 40 s".
Block "Summary": label "COMPLETE" with jade outline chips "chlorophyll", "guard cells"; label "ONE MORE PASS" with mustard outline chips "stomata", "transpiration"; a 13px line "Words 34 of 48 - Key points 9 of 14 - 71%"; one 15px line "Next step: ask Meera when stomata close, in one sentence."
Player card: one marigold button "Play the recording", speed chips "1×", "1.5×", "2×" right aligned, then part chips "Questions 1-2 · 2:10", "Questions 3-4 · 2:40", "Questions 5-6 · 1:50".
Transcript: one question group open. Turn: 11px caps "MEERA", "11:42", tag "1.5 s pause", text 15/23 "Stomata woh pore hain, sir, leaf ke neeche." with a jade "in order" tag. Next turn: "TUTOR", "11:48", "Good. Now say what closes them."
Below, folded rows: "Question 3 · nothing landed yet" and "Question by question · 6".
1440: left 520px summary and player sticky, right 480px transcript.
No waveform decoration, no gradient, no confetti, no second filled button.
```

---

### S11 · Doubts board

**Route** `/teacher/doubts?class=&chapter=` · **Journey** D1 · **State** class board.

**Purpose** See what the class is asking, answer once, and pin an explanation the whole class can
read without exposing the child who asked. One board per class, filtered by chapter.

**Mobile** Serif headline 28. Facts line. Two filter chip rows: class, then chapter. `Open · 3` list,
newest first, each card 18px radius on surface, 16px padding: author 12px muted, chapter chip, serif
question 18, footer age plus `Open` in brick, one quiet action `Answer and pin`. `On the board · 1`
below, muted cards with no author, explanation 15px, `Pinned 2 days ago`, quiet `Unpin`. Footer note:
`Names are removed from the board.`

**Desktop** 720px column, filters in one row of two groups. Cards full width. A 320px right rail is
deliberately not used; the board is a reading surface and a second column would invite a reply box.

**Components** `DoubtCard`, filter chip group, pin `Sheet`. No reply input exists.

**Copy**
- Headline: `Doubts`
- Facts: `3 open · 1 on the board · Class 7B`
- Filters: `Class 7B` (selected) / `Class 8A` / `All classes` · `Nutrition in plants` (selected) /
  `All chapters`
- Open card 1: `Meera · Class 7B` / `Nutrition in plants` / `Why do stomata close at night?` /
  `2 days ago` / `Open` / `Answer and pin`
- Open card 2: `Aryan · Class 7B` / `Nutrition in plants` / `What is the difference between
  chlorophyll and chloroplast?` / `Yesterday` / `Open`
- Open card 3: `Ishan · Class 7B` / `Nutrition in plants` / `Do plants respire at night?` / `3 days ago` / `Open`
- Pinned: `A student · Class 7B` / `Stomata close to save water at night.` / `Pinned 2 days ago` /
  `Unpin`
- Pin sheet: `Answer Class 7B` / `Meera asked: "Why do stomata close at night?"` / textarea with
  `Stomata close to save water at night.` / `Meera's name is removed. 28 students can read this.` /
  primary `Pin to class board` / quiet `Keep it private`
- Board note: `Names are removed from the board. Open doubts still show you who asked.`

**States**
- Loading — three 132px card skeletons, `Opening the doubts`.
- Empty — `No doubts in Class 7B yet.` + `Doubts appear here when a student asks one during a
  session.` No action, because there is nothing the teacher can do to make one.
- Error — `The doubts did not load.` + `Try again`; filters stay.
- Disabled — `Pin to class board` is paper-deep while the explanation is under 20 characters, reason
  `Write at least one sentence.` `Keep it private` is a quiet text link, not a second button.
- Focus — the pin sheet traps focus, `Escape` closes, the trigger regains focus.
- 320px — filter rows wrap to two lines each, cards lose the chapter chip and keep the question.
- Reduced motion — the sheet appears without a slide; pinned cards move without a reorder animation.
- 200% text — cards grow, the footer wraps age and state to separate lines, the sheet scrolls with
  the primary reachable.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Doubts board for Class 7B. Mobile 390×844.
Serif headline "Doubts". Facts 13px: "3 open · 1 on the board · Class 7B".
Two filter rows of chips: "Class 7B" selected ink on paper, "Class 8A", "All classes"; then "Nutrition in plants" selected, "All chapters".
Section "Open · 3": three cards, surface fill, 18px radius, 16px padding. Card 1: 12px muted "Meera · Class 7B", a chapter chip "Nutrition in plants", serif 18px "Why do stomata close at night?", footer "2 days ago" and "Open" in brick, one quiet action "Answer and pin". Card 2 from "Aryan", card 3 from "Ishan".
Section "On the board · 1": muted cards with no author: "A student · Class 7B", explanation 15px "Stomata close to save water at night.", footer "Pinned 2 days ago" and quiet "Unpin".
Footer note 12px muted: "Names are removed from the board. Open doubts still show you who asked."
1440: 720px column, filters in one row of two groups, cards full width.
No reply box, no chat input, no avatar photo, no emoji, no second filled button.
```

---

### S12 · Admin, shared content — later

**Route** `/admin/chapters` (proposed) · **Journey** A1 · **Status** later. Not in the pilot; the
operator runs a script today. The screen is specified so the scope model is not invented twice.

**Purpose** Operator view of what is global or school-scoped: who owns it, how many classes use it, and
whether it should be promoted from a teacher's local subject or chapter.

**Desktop-first** 1440×900. Operator bar: wordmark, `Operator`, and a muted environment tag `Pilot`.
Serif headline 28. Facts. One filter row: search, grade, board, scope. Table with hairline rows and
13px cells. Row action `Open`. Marked read-only in the header: `Read-only in the pilot.`

**Mobile** Secondary: 390px, table becomes stacked rows, filters collapse to two selects. The same
read-only banner sits under the title.

**Components** operator bar, filter row, table, scope tag, empty state.

**Copy**
- Headline: `Shared content`
- Facts: `412 chapters · 38 schools · 9 subjects`
- Banner: `Read-only in the pilot. Edits run from the operator script.`
- Filters: `Search title` · `All grades` · `All boards` · scope chips `Global` (selected) / `School` /
  `Class`
- Columns: `Chapter` / `Grade` / `Subject` / `Scope` / `Owner` / `Classes` / `Updated`
- Rows: `Nutrition in plants` / `7` / `Science` / `Global` / `S. Rao` / `4` / `2 days ago`;
  `Photosynthesis` / `7` / `Science` / `School · KV Pune` / `R. Iyer` / `2` / `5 days ago`;
  `The Road Not Taken` / `9` / `English` / `Global` / `S. Rao` / `12` / `3 weeks ago`
- Scope tags: `Global` jade outline, `School · KV Pune` ink outline, `Class` muted outline
- Empty: `No global chapter matches this filter.` + quiet `Clear filters`

**States**
- Loading — twelve 44px table skeleton rows, `Opening shared content`.
- Empty — the line above, filters kept, no action beyond `Clear filters`.
- Error — `Shared content did not load.` + `Try again`; filters stay.
- Disabled — no write action exists. `Open` is a link. This is the designed state, not a gap.
- Focus — table rows are links with the ink ring inset by 2px; the sortable header is a button with
  `aria-sort`.
- 320px — stacked rows: title, then `Class 7 · Science · Global`, then `4 classes · 2 days ago`.
- Reduced motion — none; tables do not animate.
- 200% text — the table switches to stacked rows at 150% rather than scrolling horizontally.

**Stitch prompt**
```text
Style: the SHARED STYLE BLOCK.

Screen: Admin shared content. Desktop-first 1440×900, mobile secondary. Mark it as later work.
Operator bar 56px: 28px sprout app mark left (no text wordmark), "Operator" and a muted "Pilot" right.
Serif headline "Shared content". Facts 13px: "412 chapters · 38 schools · 9 subjects". A banner line 13px in brick: "Read-only in the pilot. Edits run from the operator script."
Filter row: search "Search title", select "All grades", select "All boards", scope chips "Global" selected, "School", "Class".
Table, hairline rows, 13px cells: Chapter / Grade / Subject / Scope / Owner / Classes / Updated. Rows: "Nutrition in plants · 7 · Science · Global · S. Rao · 4 · 2 days ago"; "Photosynthesis · 7 · Science · School · KV Pune · R. Iyer · 2 · 5 days ago"; "The Road Not Taken · 9 · English · Global · S. Rao · 12 · 3 weeks ago". Scope as outline tags: global jade, school ink, class muted. Quiet "Open" at the row end.
Mobile 390: stacked rows, filters collapse to two selects.
No create button, no delete, no bulk edit, no illustration, no chart, no gradient.
```

---

## 8. Generation order and carry-over

Generate in this order so Stitch keeps the shell: S1 → S2 → S3 → S4 → S5 → S6 → S7 → S8 → S9 → S10
→ S11 → S12. After each screen, re-paste §1 if the paper colour or the single-fill rule slipped.

Carry-over checks before accepting a frame:

1. One marigold fill, and it is the named primary.
2. No streak, leaf, lamp, XP, heart, rank number, or podium anywhere.
3. Gold never appears as small text; links are ink with an action-text underline.
4. Every status is a word first: `landed`, `pending`, `not assigned`, `open`.
5. `28 students`, `6 questions`, `Class 7B`, `Meera`, `Nutrition in plants` used consistently.
6. The assign screen still reads as a consequence, not a formality.
