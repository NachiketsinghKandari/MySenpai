# Feedback patterns for MySenpai: streaks, leaderboards, and amount-spoken milestones

Status: research report, 9 December 2026.
Scope: positive feedback loops for a calm, teacher-led voice recitation tutor for Indian school children in grades 1–10.
Design constraints: Marigold & Ink; paper `#F6EFDF`, surface `#FFFDF7`, ink `#1C1B18`, action `#F2B134`, progress `#2F6B4F`, partial `#C98A00`, error `#B3402E`; serif headings, Nunito body; no emoji, XP, hearts, or confetti; one primary action per view; gold is the action, jade is progress, vermilion is recording/error.

## Three notes before the recommendations

**The enforcement file is stale.** `docs/design/foundation-brief.md` chooses Marigold & Ink and retires the diya and *The Daily Leaf*. `.opencode/skills/interface-craft/references/mysenpai.md` still describes Lamp & Leaf and a diya as the streak. This report follows the foundation brief and the palette in the brief. The reference file needs a separate update; it was not edited here.

**The teacher screen pack currently bans leaderboards.** `docs/design/stitch/teacher-screens.md` lists "Streaks, leaves, lamps, podiums. XP, hearts, levels, leaderboards" as banned. That ban is a good default. This report does not propose a podium. It proposes a teacher-only effort list, a class aggregate, and an optional small-pod experiment. A literal ranked board is the last option, not the first.

**The student screen pack says "No streak number."** That stays true. The week strip is the sign. A small flame mark may sit inside it; it must not become a second hero number or a second gold object.

---

## Executive summary

The evidence does not support a class-visible individual leaderboard for children. A public, absolute rank with a visible bottom reliably creates anxiety and can reduce performance — including among the students who look most successful. In one natural experiment, introducing a leaderboard caused a 24% performance decline; the top quartile of prior performers declined 40%, because they did not want to appear on the board [31]. In another study, an absolute leaderboard raised anxiety and reduced engagement, while a relative (near-neighbour) leaderboard helped the bottom-ranked students [32]. A third study found that a leaderboard reduced female students' social engagement with peers [33].

The safe positive loop is smaller and quieter:

1. A **weekly, rest-aware streak** — the Monday–Sunday strip, weekends as rest, no daily deadline.
2. **Private personal milestones** — questions answered, chapters spoken, minutes, words — shown to the child and teacher, never ranked.
3. A **teacher-only effort list** — who answered questions, who has not started, who needs a nudge. A list, not a podium.
4. A **class aggregate goal** — "Our class answered 146 of 200 questions" — with no names and no individual rank.
5. A **small flame mark** inside the week strip, jade, 16px, not a hero, not gold, not vermilion.

The strongest single recommendation: **rank questions answered, not words spoken; keep the rank teacher-only; make anything class-visible an aggregate.** "You are in the top 10% of speakers" should not ship.

---

## 1. Eight patterns worth learning from

The table separates the mechanic from the marketing. "Why it works" is the mechanism the product relies on; "Risk for children" is the part that does not transfer to a grades 1–10 Indian classroom.

| # | Product | Mechanic | What the user sees | Why it works | Risk for children | MySenpai verdict |
|---|---|---|---|---|---|---|
| 1 | Duolingo | Daily streak flame + milestones | Flame with a day count; grey when today is not done; milestones at a week, a month, 100 days, a year; Streak Society rewards at 7/30/50/100/365 [15]; freeze and repair | One small daily action; loss aversion; a visible count; lowering the bar to one lesson raised the share of daily learners on a 7-day streak by 10.5% in 20 days (19% for new learners) [6][12]. Giving a weekend break made learners 4% more likely to return and 5% less likely to lose the streak [7]. | All-or-nothing; shame when it breaks; midnight deadline; shared phones and power cuts; paid repair; daily cadence ignores exams, festivals, illness [13][14][24] | **Adapt.** Keep the visible sign and the small action; make the unit a week, add rest, remove loss and purchase. |
| 2 | Duolingo | Weekly leagues | About 30 learners; XP rank; promotion and demotion zones; top-three podium; ten tiers | Social comparison and status; Duolingo says it tested leaderboards in 2018 and "a little competition worked for a lot of learners"; a secondary case study reports +17% learning time [9][43] | Public rank, demotion, a visible bottom; top performers may hide effort; low-ranked students report shame and anxiety; under-13 accounts have no leaderboards; classroom boards can be disabled; child accounts get sanitized names [8][10][11][31][32][33] | **Avoid.** No class-visible individual rank, no promotion/demotion, no podium. |
| 3 | Strava | Weekly streak | Flame with a week count; one activity in a 7-day window keeps it; 60-second minimum; 12-week calendar; share sticker | The weekly window fits the recovery rhythm of the activity; less brittle than daily; one qualifying action; the calendar gives history [16] | Still loss aversion; a missed week ends a long run; one activity can be gamed; sharing can turn consistency into performance [19] | **Adopt.** This is the closest cadence to the Monday–Sunday strip with weekends as rest. |
| 4 | Strava | Segments + kudos | A local leaderboard for a named stretch; KOM/QOM; kudos on an activity | Local comparison gives an average user a winnable context; it is asynchronous; kudos is applause after the effort, with no expectation for tomorrow [17][18] | Still a rank; a few people dominate; kudos counts can become popularity; a public feed can turn practice into performance | **Adapt.** "Local" means one class or one pod; "kudos" means one private teacher note, not a public like count. |
| 5 | Apple Fitness | Rings + awards (+ Burn Bar) | Three personal rings; awards for records, streaks, perfect week, 7-workout week, 100–1,000 goals; Trends compares 90 days with the prior year; opt-in sharing; 1:1 competitions; Burn Bar percentile in Fitness+ | Personal goals, not rank; self-comparison over time; awards; sharing is opt-in; rings can be paused up to 90 days [20][21][23] | "Perfect week" can push a sick child; closing rings can become obsessive; sharing invites comparison; the Burn Bar is still a percentile [21][22] | **Adopt the private award and self-comparison.** Adapt the ring to the 7-cell week strip. Do not use "perfect week." |
| 6 | Wispr Flow | Usage insights + percentile | Words per minute and a "Top X%" against keyboard typists; total words; streak heatmap; team leaderboard (enterprise only) with a top-three podium; 500-word milestone | A personal dashboard with concrete usage; a percentile benchmark; the team board is admin-controlled; the current streak only appears after one day [1][2][3] | The percentile is "motivating, not diagnostic"; words are a vanity metric; streak cards have no separate off switch; a public team rank is still a rank [4][5] | **Adapt the private dashboard.** Do not show a percentile to a child. Keep any team view teacher/admin-only and off by default. |
| 7 | Headspace | Gentle streak + "leaderless" buddies | Minutes practiced and a streak; badges; a buddies board that shows who practiced today, with no ranking; a nudge; streak restore | Low-stakes social connection; no ranking; consistency over performance; a calm tone [24][25][26] | Even a gentle streak creates attachment; Headspace itself reports people crying when they miss a day; buddies can become social pressure [24] | **Adopt the tone and the leaderless board.** A teacher-only "who practised today" list, not a rank. |
| 8 | Marco Polo | Voice-first, no comparisons | Asynchronous private video/voice messages in small groups; no likes, no public metrics, no feed; transcripts | The value is the conversation, not a score; private groups reduce performance pressure; asynchronous voice fits busy families [29][30] | No accountability and no progress signal; the teacher has to supply the structure (inference from the design) | **Adopt as a principle.** Voice practice is private by default; the teacher is the audience, not the class. |

### What the table means in one paragraph

The products that feel calm — Strava's weekly streak, Apple's private awards, Headspace's leaderless buddies, Marco Polo's no-comparison voice — all separate **effort** from **worth**. The products that feel loud — Duolingo's leagues, public percentiles, podiums — collapse the two. MySenpai should copy the separation, not the flame.

---

## 2. Three leaderboard models for a teacher-led class

The word "leaderboard" hides three different jobs:

- **Teacher noticing:** who needs help this week?
- **Class belonging:** are we doing this together?
- **Child comparison:** am I getting better?

A single board cannot do all three without becoming a scoreboard. Give each job its own surface.

### Model A — The teacher's list (default)

**What is ranked.** Questions answered aloud this week. A secondary column is chapters finished. Not words spoken. Not minutes. Not a composite score.

**What is private.** Everything with a name on it. Only the teacher sees the list. The child sees their own count on their own home screen: `You answered 4 questions this week.`

**What is shown to the class.** Nothing individual. If the teacher also turns on Model B, the class sees only the aggregate.

**How ties are handled.** Same count, same row. No speed tie-break, no "who got there first." The teacher view sorts by count, then alphabetically inside a tie. It shows groups, not rank numbers:

- `Answered every assigned question` — 8 students
- `Answered some` — 11 students
- `Not started` — 5 students

**How a child who is behind is protected.**

- There is no bottom half and no last place.
- A zero is not shown as a row of shame; "Not started" is a teacher prompt, not a child label.
- The teacher gets a private next step: `Meera has not started. Ask her which question felt hard.` Not `Meera is 24th.`
- A `Rest week` toggle removes a child from the week for illness, family travel, exams, or a shared phone. The streak pauses; it does not break.
- Low effort is never brick red. Brick is for recording and errors, not for a child.
- The child never sees another child's count.

**Can the teacher hide it.** Yes. The list is a teacher tool; it can be collapsed, the metric can be changed, the window can be this week or the last four weeks, and a child can be excluded. It is never visible on a student device.

**Exact teacher copy.**

- `8 of 24 answered every assigned question this week.`
- `5 have not started.`
- `Questions answered, not words spoken.`
- `Rest week: Meera. Not counted.`

**Why this model.** It gives the teacher the one thing a rank is actually good for — noticing — without giving the class a status order. It is also the easiest model to defend under India's DPDP Act: the child's data stays with the teacher who already has a legitimate educational relationship, and it is not shared with other children [38][39].

---

### Model B — The class tide (class-visible aggregate)

**What is ranked.** Nothing individual. The class has one goal: a number of questions answered aloud this week, or a number of chapters finished. The goal is set by the teacher and shown as one number.

**What is private.** Every child's individual count. The teacher sees who contributed; the class does not.

**What is shown to the class.** One aggregate line and one simple fill:

- `Our class answered 146 of 200 questions.`
- `One answer adds one.`
- When the goal is met: `Class goal met: 200 questions.`

No names, no top three, no "most improved," no podium. The fill is jade on paper; no gold, no confetti, no sound.

**How ties are handled.** There are no individual ties. If the class is split into teams, teams can tie and both get the same mark. No tie-break.

**How a child who is behind is protected.**

- The child cannot be identified from the aggregate.
- Every answer moves the same number by one; a child who answers one question is not "behind."
- The teacher sees a private "not started" list and reaches out.
- There is no minimum contribution and no public "did you do your part?" message.
- If the class does not reach the goal, the copy is neutral: `146 of 200. The goal stays open next week.` No blame.

**Can the teacher hide it.** Yes. It is off by default. The teacher can turn it on per class, change the goal, pause it for exam week or festivals, and hide it again. When it is off, the child sees only their own week strip.

**Exact class copy.**

- `Our class answered 146 of 200 questions.`
- `One answer adds one.`
- `Class goal met: 200 questions.`
- `The goal stays open next week.`

**Why this model.** It gives belonging without comparison. It works in a mixed-ability class, a multi-grade class, and a class where some children share a phone. It also avoids sharing one child's data with another child, which is the riskiest part of a class-visible board.

---

### Model C — The pod (opt-in, small-group, relative)

This is the only model that ranks children against each other. It is an experiment, not a default.

**What is ranked.** Questions answered this week inside a pod of 5–6 children who have had similar recent activity. The pod is the comparison set, not the whole class. An optional second column is improvement over the child's own previous four weeks.

**What is private.** Real names are visible only to the teacher. The pod sees initials or a chosen alias. A child can opt out without losing the pod's other content.

**What is shown to the class.** Only if the teacher turns it on, and only inside the pod:

- `Your pod: 3 of 6 practised today.`
- `Top movers this week: A., R., S.`
- `No last place. Every pod has six.`

No whole-class individual rank. No bottom two. No demotion. No "you moved down."

**How ties are handled.** Same count, same place. No speed tie-break. If more than three children tie at the top, show a band rather than picking three: `8–10 questions: 4 students.`

**How a child who is behind is protected.**

- Pods are matched by recent activity, so a child is not compared with the class topper. This is the "relative leaderboard" design that helped bottom-ranked students in the research [32].
- The bottom two are never shown as a bottom two. The pod shows only the top movers and a participation line.
- The child sees a private next step, not a rank: `Next: Question 3 of 6.`
- The teacher gets a private nudge list.
- The child can opt out; the teacher can exclude a child for a rest week.
- Pods are reshuffled every two weeks so a bad week does not become an identity.

**Can the teacher hide it.** Yes, and it is off by default. Per class. Paused for exam week. A child can be excluded. The teacher chooses whether names are initials or aliases.

**Exact pod copy.**

- `Your pod: 3 of 6 practised today.`
- `Top movers this week: A., R., S.`
- `8–10 questions: 4 students.`
- `Next: Question 3 of 6.`

**Why this model is last.** Relative leaderboards are less harmful than absolute ones, but they are still rank. They should be piloted with two willing teachers, grades 6–10, for one term, with a stop rule: if any child asks to leave, if participation drops among girls or low-activity children, or if the teacher sees distress, stop.

---

### Model comparison

| | Model A: Teacher's list | Model B: Class tide | Model C: Pod |
|---|---|---|---|
| **Ranked** | Questions answered, per child | Nothing individual; class total | Questions answered, within a pod |
| **Private** | All names and counts | Every child's count | Real names; child opt-out |
| **Class sees** | Nothing individual | One aggregate number | Top movers and participation, inside the pod |
| **Ties** | Same count, same row | None; teams may tie | Same count, same place; band if many |
| **Behind child** | "Not started" only teacher-side; rest week | Cannot be identified; every answer counts | Matched by activity; no bottom two; private next step |
| **Teacher can hide** | Yes; it is a teacher tool | Yes; off by default | Yes; off by default; pilot only |
| **Default** | On for the teacher | Off | Off |
| **Grades** | 1–10 | 1–10 | 6–10, pilot only |

### What the evidence says about a whole-class individual rank

Do not ship one. The details matter:

- **It can hurt the students who look most successful.** In Bursztyn and Jensen's natural experiment, a leaderboard that revealed the top three performers caused a 24% performance decline; the top quartile declined 40%, and the decline came from attempting fewer questions, not getting more wrong. The authors read it as an active choice to avoid visibility [31].
- **It can hurt the students who are behind.** In Bai and Hew's study, the absolute leaderboard group reported higher anxiety and lower engagement; the bottom-ranked students in the absolute group felt upset and stressed. The relative leaderboard group's bottom-ranked students did better on four of six engagement measures [32].
- **It can reduce social engagement.** Michinov and Michinov found that exposure to a leaderboard reduced female students' social engagement with peers, independent of their competitive orientation [33].
- **Primary-school children are not immune.** A study of 434 Irish primary children found that enjoyment of a leaderboard depended on rank and maths anxiety; anxious and lower-performing children were more likely to be discouraged [35]. The big-fish–little-pond effect is already present in first and third graders: children use social comparison to form academic self-concept [42]. The effect is weaker when students have positive relationships with their teachers and receive differentiated instruction [41], which is an argument for keeping the comparison in the teacher's hands.
- **Design can reduce the harm, but not to zero.** A systematic review of leaderboard studies recommends anonymising low-ranking students and pairing the board with clear rules and goal-related feedback [34]. That is a harm-reduction checklist, not a reason to give a child a public rank.
- **The Indian classroom is not a neutral comparison set.** A Class 7 student in Vellore put it plainly: "The problem with leaderboards is that the smartest students always stay at the top. For the rest of us, it just shows exactly how far behind we are. It makes you want to quit when everyone can see you are struggling" [36].
- **The evidence is not uniformly negative.** A randomized trial with 10,000 students on an English-learning app in India found that a time-boxed reading contest with leaderboard rankings and prizes increased story completion by 45% during the contest and 76% twelve weeks after the incentives were removed [37]. That is a real counterpoint. But it is a contest with prizes, not a permanent class rank; it did not measure anxiety or low-performer wellbeing; and it is not a reason to put a permanent bottom on a child's home screen.

### The metric: questions answered, not words spoken

The user asked for a board showing "questions done or words spoken." Rank questions. Words are a private stat and a milestone, never a rank.

- A word count rewards verbosity. A child who says "um" and repeats the question wins; a child who gives one precise answer loses.
- A word count penalizes shy children, children with speech disabilities, children who use AAC, and children whose answers are short because they understood the question.
- A word count is noisy. Microphone quality, background noise, shared rooms, and network dropouts change the number.
- A word count is not learning. The product already scores ordered words and key points; the leaderboard should not turn the weakest proxy into a status symbol.
- Questions answered is equal-weight, tied to the learning loop, and works for a typed answer too. If the teacher wants effort, "days practised" is the second-best metric.

### The privacy constraint

India's Digital Personal Data Protection Act, 2023 defines a child as anyone under 18. It requires verifiable parental consent before processing a child's personal data, bars processing likely to cause a detrimental effect on a child's well-being, and bars tracking or behavioural monitoring of children [38]. The core obligations commence on 13 May 2027; the design should meet them now [39]. A class-visible individual rank is processing one child's data and showing it to other children. A teacher-only list and a class aggregate are materially safer. This is not legal advice; it is a design constraint that should go to counsel before a public launch.

Device access is part of the same constraint. ASER 2024 found that 89.1% of rural 14–16-year-olds have a smartphone at home, but only 31.4% own one, and only 65.9% could bring one to do a digital task; ownership is 36.2% for boys and 26.9% for girls [40]. A board that rewards practice at home will reward the children who have a phone, not the children who need practice. Prefer in-class practice, or a teacher-controlled window, or a "days practised" measure that can be completed at school.

---

## 3. Five milestone framings for "amount spoken"

"Amount spoken" is an effort metric, not a learning metric. Use it to say "you showed up and spoke," not "you are better than the child next to you." The primary milestone should be **questions answered**. Chapters and minutes are second. Words and books are occasional, private, and never ranked.

All copy below is in Indian classroom English: plain, specific, no Americanisms, no reassurance filler. `{n}`, `{m}`, `{chapter}`, and `{q}` are placeholders.

### 3.1 Chapters-equivalent

**Headline:** `{n} chapters spoken`
**Subline:** `You have answered questions aloud in {n} chapters.`

If the child answered every question in a chapter, the stronger version is:
**Headline:** `{n} chapters finished`
**Subline:** `You have answered every question in {n} chapters aloud.`

**Use when:** end of term, report card, teacher note.
**Guardrail:** "spoken in" is not "finished." Do not count a chapter that was opened but not answered. Chapters vary in length, so do not compare chapters across subjects or classes. Never say "chapter-equivalent"; it is a unit the child cannot see.

### 3.2 Books-equivalent

For grades 1–5:
**Headline:** `{n} storybooks spoken`
**Subline:** `You have said enough words to fill about {n} storybooks.`

For grades 6–10:
**Headline:** `{n} notebooks filled`
**Subline:** `You have spoken enough words to fill about {n} notebooks.`

**Use when:** once a term, as a fun fact on the report. Not on the home screen, not in a weekly loop.
**Guardrail:** say "about," round down, and state the conversion in a teacher note or a small line: `About 200 words a page.` Never say "read" — speaking is not reading. Never use it for a child who types, uses AAC, or speaks very little; offer the questions milestone instead. This is the framing most likely to feel like a gimmick, so use it sparingly.

### 3.3 Minutes

**Headline:** `{n} minutes spoken`
**Subline:** `You have practised speaking aloud for {n} minutes this term.`

If a comparison is true and useful:
**Subline:** `That is {m} minutes more than last term.`

**Use when:** monthly or termly effort summary; teacher note.
**Guardrail:** time is not quality. A one-minute precise answer can be better than a five-minute ramble. Do not show a timer during the session; the product promises no timer pressure. Round to five minutes. Never praise a longer answer just because it is longer.

### 3.4 Words

**Headline:** `{n} words spoken`
**Subline:** `You have said {n} words in your own answers.`

If the product counts typed answers too, use the inclusive version:
**Headline:** `{n} words in your answers`
**Subline:** `You have said or typed {n} words in your own answers.`

**Use when:** a private stat on the child's own progress page; an occasional milestone; never a rank.
**Guardrail:** words reward verbosity and penalize shyness, disability, and precise short answers. Do not compare words between children. Do not use words as the class goal. Do not say "words you know" — the count is words spoken, not vocabulary.

### 3.5 Questions

**Headline:** `{n} questions answered`
**Subline:** `You have answered {n} questions aloud this term.`

If a comparison is true and useful:
**Subline:** `That is {m} more than last term.`

**Use when:** the primary milestone. Home, report, teacher note, end of term.
**Guardrail:** count only answered questions, not opened ones. One question is one, regardless of how long the answer was. Typed answers count as answered. Do not rank by speed. Do not show a question count next to a class rank.

### Recommended order

1. **Questions answered** — primary. Equal weight, no verbosity bias, works for typed answers.
2. **Chapters spoken / finished** — second. Ties the milestone to the content the child recognises.
3. **Minutes** — third. Effort and consistency, not quality.
4. **Words** — private only. Useful as a "you spoke more than you think" note, not as a status.
5. **Books / notebooks** — once a term, as a playful fact. Never a rank, never a target.

### Thresholds that do not become noise

Fire a milestone at a round number, not every session. One milestone per screen, one per week at most.

| Framing | Thresholds | Then |
|---|---|---|
| Questions | 10, 25, 50, 100, 200 | Every 100 |
| Chapters | 1, 3, 6, 12 | Every 12 |
| Minutes | 30, 60, 120, 300 | Every 300 |
| Words | 1,000, 5,000, 10,000 | Every 10,000 |
| Books / notebooks | 1, 3, 6 | Once a term, no more |

### The percentile trap

Do not ship `You are in the top 10% of speakers.` It fails on six counts:

1. **The comparison set is unclear.** Top 10% of the class? The grade? The school? All MySenpai users? A child cannot verify it, and the product cannot defend it.
2. **The denominator is small.** In a class of 30, top 10% is three children. The other 27 are told, implicitly, that they are not.
3. **It is unstable.** A child can be top 10% one week and not the next; the label becomes an identity, not a fact.
4. **It requires others to lose.** The praise is zero-sum. That is the opposite of a teacher-led classroom.
5. **It measures quantity, not quality.** The child who repeats an easy question five times can beat the child who answers one hard question well.
6. **It is a well-being risk.** A percentile identity claim is exactly the kind of processing that Section 9(2) of the DPDP Act asks a data fiduciary not to do [38]. Even if it is legal, it is not calm.

If the teacher needs a cohort view, show it **to the teacher only**, with the sample size and a caveat: `Class of 24. Small group; treat as a nudge, not a percentile.` Never show a percentile to the child.

**Replace it with:**

- `You have answered {n} questions aloud this term.`
- `That is {m} more than last term.`
- `You finished every assigned question this week.`
- `Your next step: Question {q} of {total}.`

---

## 4. The fire / streak visual

### Verdict

**A flame is not right as the hero. It is right as a 16px mark inside the week strip.**

The week strip is already the sign: seven cells, Monday to Sunday, weekends as rest, `This week: 3 days`, `3 weeks in a row`. A flame should be a legend for "kept," not a second object with its own number. Do not add a dark streak card, a 39px number, a glowing orb, or a flame in the header. Those were the old Lamp & Leaf streak card, and they would be a second hero on a screen that already has one action.

The reason is not only taste. Duolingo owns the flame. Copying it is the fastest way to read as Duolingo-coded, which the foundation brief explicitly forbids: use Duolingo as a design language, not a screenshot [foundation brief]. Fire also reads as alarm, anger, or danger; the product is calm. And a marigold flame would compete with the primary action, while a vermilion flame would read as recording or error.

A small **wick** shape — one asymmetric flame with a paper cutout, no face, no double flame — is Indian without being a diya, and it is quieter than a campfire. That is the shape to draw.

### Colour

| Element | Colour | Why |
|---|---|---|
| Kept mark, inline on paper | Jade `#2F6B4F` | Progress. 5.49:1 on paper, 6.19:1 on surface. Passes 3:1 for a graphical object and 4.5:1 for a label. |
| Kept mark inside a jade cell | Paper `#FFFDF7` knockout | The cell is the fill; the flame is negative space. No second colour. |
| Unlit day | Hairline `rgba(28,27,24,0.14)` | An empty cell, not a grey flame. |
| Today, not lit | Muted `#5E5A50` 1px ring; no flame | A grey flame reads as dead. An empty cell is honest. |
| Today, lit | Jade cell + paper wick + 1.5px ink underline | The underline is the "today" marker; the fill is the progress. |
| Never | Marigold `#F2B134` | It is the action. 1.65:1 on paper — fails as text or a thin icon. A gold flame is a second action-coloured object. |
| Never | Vermilion `#B3402E` | It means recording/error. A red flame reads as lost or dangerous. |
| Never | Mustard `#C98A00` | It means partial. A streak is kept or not; it is not partial. |
| Never | Any new hue, gradient, orange, glow | No new hue; no decorative glow. |

If the product owner insists on a gold flame on a screen with no other gold, the quietest version is `action text #7A4E00` at 16px, not a `#F2B134` fill. But the recommendation is jade. A jade wick reads as a seal, not a campfire. That is the point.

### Size

| Context | Size | Notes |
|---|---|---|
| Inline with `This week: 3 days` | 16×16px | Aligned to the cap height of the 11–12.5px label. |
| Inside a 28px week cell | 12×12px | Simplified wick; 24px cell at 320px still fits. |
| Standalone on a report card | 20×20px | Next to a 16px text label, not a 39px number. |
| Hero / header / card | **Do not** | The week strip is the hero. |
| Maximum per screen | **One** | No flame on the chapter card, the greeting, the button, or the teacher roster. |

At 320px, the strip is 7 × 24px + 6 × 4px = 192px, so a 12px wick still fits. At 200% text, the wick stays 16px and the label wraps; the strip can wrap to two rows. The flame never scales with the text.

### Where it sits

- **Home:** in the week card, at the left of `This week: 3 days`; the today cell gets the 12px wick. The week card is in the rail on desktop and below the chapter card on mobile. Not in the header, not next to the greeting.
- **Report:** one 16px wick in the meta row next to `This week: 3 days`. Not in the headline. The headline is what the child said, not the streak.
- **Recite:** no flame. The child is speaking; the streak is not a distraction.
- **Teacher:** no flame. Use text: `3 of 5 days`, muted. The teacher surface is a work surface, not a game.
- **Login / join:** no flame. The child has no streak yet.
- **Completion card:** one flame at most, jade, next to the week strip. The one gold is the next action.

### Accessible label

The SVG is decorative; the text carries the meaning.

```html
<!-- Week strip, static -->
<div role="group"
     aria-label="This week: 3 days. Monday, Tuesday and Friday. Saturday and Sunday are rest days. 3 weeks in a row.">
  <svg aria-hidden="true" focusable="false">…</svg>
  <span>This week: 3 days</span>
  <span>3 weeks in a row</span>
</div>
```

- If the flame is a link or button: `aria-label="Streak: 3 days this week. 3 weeks in a row. Open streak details."`
- Today cell: visually hidden `Today, Friday, not yet practised.` or `Today, Friday, practised.` Use `aria-current="date"`.
- Each day cell: `Monday, practised.` `Saturday, rest day.` `Sunday, rest day.`
- Do not label the icon "fire" or "flame." A screen reader should hear "streak" or "days practised," not "fire."
- If the strip is interactive, each cell needs a 44px hit area. The 28px circle is the visual; the target can be a 44px transparent box. If that is not possible, make the whole strip one button that opens a details sheet, and keep the individual cells static.

### States

| State | What happens |
|---|---|
| Loading | Seven hairline circles; `This week: —`; no flame. |
| Empty | `This week: 0 days`; `One answer lights this week.`; weekends dashed; no flame. |
| Error | Keep the strip; `Your week did not load. Check your connection and try again.` No fake data, no flame. |
| Rest week | `Rest week. Your streak is paused.` Muted; no flame; no loss. |
| Today lit | Jade cell, paper wick, 1.5px ink underline. |
| Today not lit | Empty hairline cell; `Today is not lit yet.` No grey flame. |
| 320px | 24px cells, 4px gaps, 192px; 12px wick; label wraps. |
| 200% text | Label wraps; strip wraps to two rows; wick stays 16px; nothing clips. |
| Reduced motion | No flicker, no loop. A single 200ms opacity fade when today lights; `prefers-reduced-motion: reduce` disables it. |
| Focus | 2px ink ring; 44px target if interactive. |

### The one accessory to remove

If the flame is added, remove the standalone streak number. One sign, not two. The week strip plus a 16px wick is enough. If the screen already has a gold primary action, the flame cannot be gold; if it already has a dark hero card, the flame cannot have its own card.

---

## 5. What NOT to do

These are the five most likely ways this becomes Duolingo-coded or anxiety-inducing. Each has a quieter alternative.

### 5.1 A flame that dies

**Do not:** grey or skeleton flame when the child misses a day; `You lost your streak`; a countdown to midnight; a paid freeze or repair; a daily requirement; a flame that changes expression or breaks.

**Why:** This is loss aversion aimed at a child. Duolingo's own users describe anxiety, guilt, and feeling "bullied" by the streak; one writer describes a 550-day streak kept alive with 42-second lessons and paid freezes [13][14]. Headspace, a calm product, reports people crying when they miss a day [24]. Calm lets a user add a missed session to repair a streak, and excludes music from the count [27][28]. A child has less control over a missed day: shared phone, power cut, exam, festival, illness, a parent who needs the phone.

**Instead:** a weekly strip with weekends as rest; a `Rest week` pause; no loss state; no purchase; no countdown. If a week is missed, the copy is `This week: 0 days. One answer lights this week.` Not `You lost it.`

### 5.2 A class-visible individual rank with a bottom

**Do not:** a top-10 podium with real names; a last-place row; a live-updating class rank; promotion and demotion; a "class topper" badge; a parent-visible rank.

**Why:** The 24% decline and the 40% top-quartile decline [31]; the anxiety and shame in the absolute leaderboard group [32]; the drop in female students' social engagement [33]; the primary-school leaderboard study [35]; the Class 7 quote from Vellore [36]. Duolingo itself does not give leaderboards to under-13 accounts, and its classroom leaderboard can be disabled by the teacher [8][10]. If Duolingo is more conservative in the classroom than the proposed design, the design is too loud.

**Instead:** Model A (teacher-only list) and Model B (class aggregate). If a rank is absolutely required, Model C (pods, opt-in, pseudonyms, no bottom), piloted, not shipped by default.

### 5.3 Percentile praise

**Do not:** `You are in the top 10% of speakers`; `You beat 8 classmates`; `Class topper`; `Top 3 in the school`; any percentile with a small denominator.

**Why:** It is zero-sum, unstable, unverifiable, and measures quantity. It turns a child's effort into an identity. It is the kind of well-being risk the DPDP Act asks data fiduciaries to avoid [38]. It also invites parents to compare children, which makes the teacher's job harder.

**Instead:** `You have answered {n} questions aloud this term. That is {m} more than last term.` If the teacher needs a cohort view, show a private distribution with `n` and a small-group caveat, never a percentile to the child.

### 5.4 A second economy

**Do not:** XP, coins, gems, levels, hearts, leagues, quests, streak society, badges for every action, confetti on every answer, variable rewards, "perfect week," a shop, a freeze purchase.

**Why:** It is Duolingo cosplay. It adds a second score to a product whose promise is one chapter, one question at a time, one summary. It teaches children to chase the currency, not the answer. The foundation brief already bans XP, hearts, leagues, and confetti; this is the line to hold.

**Instead:** one milestone, one held card, one next action. The week strip is the only persistent progress object. The completion card is the only celebration. No currency, no shop, no loot.

### 5.5 Push pressure and teacher surveillance

**Do not:** `1 hour left to save your streak`; `Your friends are ahead`; `Your teacher can see you have not practised`; a daily rank pushed to parents; a class WhatsApp leaderboard; a red badge on the app icon; a notification that names a child's position.

**Why:** Notifications are a finite trust budget. A child cannot consent to a push that shames them, and a parent may not have the context. A teacher-visible rank can become a surveillance tool even when the teacher means well. The teacher relationship is the accountability; the app does not need to manufacture it.

**Instead:** one weekly teacher note; one neutral reminder at a time the child chose; no streak-loss notification; no parent rank. The teacher can see `Not started` and reach out privately.

### Also avoid

- Ranking words spoken.
- Comparing across classes, grades, mediums, or boards.
- Public kudos counts.
- Brick red for low effort. Brick is for errors and recording.
- "Perfect week" language. A sick child is not imperfect.
- Streak repair purchases.
- Auto-sharing to parents or class groups.
- A leaderboard on the recite screen.
- A flame in the header.
- A second big number.

### Stop signals

If the feature ships, watch for these and stop if they appear:

- A child asks to hide the board.
- A teacher turns it off and leaves it off.
- Participation drops among girls or low-activity children.
- Children answer with one word to climb, not to explain.
- Parents complain about comparison.
- A child is anxious at drop-off about the streak.
- The board becomes the first thing children check.

---

## Recommendation in one page

1. **Keep the week strip. Add a 16px jade wick, not a hero flame.** No grey flame, no gold flame, no red flame, no 39px number. One per screen.
2. **Rank questions answered, not words spoken.** Words are a private stat and an occasional milestone.
3. **Default to the teacher-only list.** A teacher needs to notice; the class does not need a rank.
4. **Make the class-visible version an aggregate.** `Our class answered 146 of 200 questions.` No names, no bottom.
5. **Do not ship a whole-class individual rank.** If a rank is unavoidable, pilot pods, grades 6–10, opt-in, pseudonyms, no bottom, one term, stop rules.
6. **Replace percentile praise with countable facts.** `You have answered {n} questions aloud. That is {m} more than last term.`
7. **Use the five framings in this order:** questions, chapters, minutes, words, books. Books once a term, with "about."
8. **Design the loss state as a rest state.** `Rest week. Your streak is paused.` No loss, no purchase, no countdown.
9. **Keep the teacher's copy private and specific.** `Meera has not started. Ask her which question felt hard.` Not `Meera is 24th.`
10. **Run the audit.** 320px, 200% text, reduced motion, focus, empty, error, muted, and a screen reader label that says "streak," not "fire."

---

## Sources

### Product mechanics

1. Wispr Flow Help Center, "Your Usage tab: Track your dictation stats in Wispr Flow." https://docs.wisprflow.ai/articles/8760230576-your-usage-tab-track-your-dictation-stats-in-wispr-flow
2. Wispr Flow, "What's new" (Insights; leaderboard enterprise-only; top-three podium). https://wisprflow.ai/whats-new
3. Wispr Flow Help Center, "Team Insights: Measuring the Impact of Wispr Flow Rollout." https://docs.wisprflow.ai/articles/5936327641-team-insights-measuring-the-impact-of-wispr-flow-rollout-admin-usage-page
4. Wispr Flow Help Center, "How to Manage Wispr Flow Notifications on iOS" (streak cards have no separate off switch). https://docs.wisprflow.ai/articles/9454889914-How-to-Manage-Wispr-Flow-Notifications-on-iOS
5. Wispr Flow Field Guide, "Usage and Insights" (third-party; percentile caveat). https://github.com/vkorost/wispr-flow-field-guide/blob/main/book/chapters/22-usage-and-insights.md
6. Duolingo Blog, "Improving the streak: Forming habits one lesson at a time." https://blog.duolingo.com/improving-the-streak
7. Duolingo Blog, "How Streaks keep Duolingo learners committed to their language goals" (Weekend Amulet). https://blog.duolingo.com/how-streaks-keep-duolingo-learners-committed-to-their-language-goals
8. Duolingo Help Center, "What are leaderboards and leagues?" (under-13 note). https://www.duolingo.com/help/leaderboards-and-league
9. Duolingo Blog, "How Duolingo Leaderboards and Leagues Work." https://blog.duolingo.com/duolingo-leagues-leaderboards
10. Duolingo for Schools, "How do I use classroom Leaderboards?" (teacher can disable; >50 students auto-off). https://duolingoschools.zendesk.com/hc/en-us/articles/6845184076173-How-do-I-use-classroom-Leaderboards
11. Duolingo Privacy Policy, "Child Users" (sanitized leaderboard names; leaderboards can be disabled). https://www.duolingo.com/privacy
12. Duolingo Blog, "Animating the Duolingo Streak" (milestone art at a week, a month, 100 days, a year). http://blog.duolingo.com/streak-milestone-design-animation
13. Android Authority, "6 reasons it might finally be time to give up on my 550+ day Duolingo streak." https://www.androidauthority.com/reasons-give-up-duolingo-streak-3543009
14. UX Magazine, "The Psychology of Hot Streak Game Design: How to Keep Players Coming Back Every Day Without Shame." https://uxmag.com/articles/the-psychology-of-hot-streak-game-design-how-to-keep-players-coming-back-every-day-without-shame
15. DuolingoGuides, "Streak Calculator / Streak Society" (secondary; milestone list). https://duolingoguides.com/tools/streak-calculator/
16. Mechanics Playbook, "Strava — case study" (weekly streak; 12-week calendar). https://gamification.gamebizconsulting.com/case-studies/strava
17. Strava Help Center, "Strava Segments." https://support.strava.com/hc/en-us/articles/216918167-Strava-Segments
18. DontSnooze, "What Strava's Kudos Button Actually Does to Your Motivation." https://dontsnooze.io/blog/strava-kudos-button-teardown
19. Strava Stories, "What's New on Strava: More Languages, Annual Best Efforts, and Weekly Streak Stickers." https://stories.strava.com/articles/whats-new-on-strava-new-languages-annual-best-efforts-and-weekly-streak-stickers
20. Apple, "Close Your Rings." https://www.apple.com/watch/close-your-rings
21. Apple Support, "Change onscreen metrics during an Apple Fitness+ activity" (Burn Bar). https://support.apple.com/guide/fitness-plus/change-onscreen-metrics-during-an-apple-fitness-activity-apdf8a229f34/ios
22. Wareable, "Apple Watch Activity awards: Limited edition badges revealed" (secondary; award list). https://www.wareable.com/apple/how-to-view-earn-apple-watch-awards-challenges-badges-achievements
23. iTechGuides, "Apple Watch and Activity: Rings, Goals, Accuracy, and Tips" (secondary; pause rings up to 90 days; Trends). https://www.itechguides.com/apple-watch-and-activity-everything-you-need-to-know
24. Headspace, "Your Headspace run streak — it's not about the number." https://www.headspace.com/articles/building-a-meditation-practice
25. StriveCloud, "Gamification Features | Headspace Reward System" (secondary; leaderless buddies board). https://www.strivecloud.io/blog/headspace-gamification-features
26. Paul Cohen, "How Headspace Hacked Social Proof" (secondary; buddy board, no rank). https://paulcohen.com/headspace-and-the-nuance-of-social-behavior-design
27. Calm Help Center, "How to View Your Meditation Stats, History, and Streak." https://support.calm.com/hc/en-us/articles/115002473827-Viewing-Meditation-Stats-and-History
28. Calm Help Center, "Fix Broken Calm Streak: How to Add & Edit History." https://support.calm.com/hc/en-us/articles/360008704893-Fix-Broken-Calm-Streak-How-to-Add-Edit-History
29. Marco Polo, App Store listing ("no likes or comparisons... no tricks to keep you on the app"). https://apps.apple.com/us/app/marco-polo-video-messenger/id912561374
30. Marco Polo, "Fact Sheet" (asynchronous, private groups). https://www.marcopolo.me/docs/marco-polo-fact-sheet.pdf

### Research and policy

31. Leonardo Bursztyn and Robert Jensen, "How Does Peer Pressure Affect Educational Investments?" *Quarterly Journal of Economics* 130(3), 2015. https://academic.oup.com/qje/article-abstract/130/3/1329/1935006
32. Shurui Bai and Khe Foon Hew, "How different gamified leaderboards affect individual students' learning engagement, strategies, performance, and perceptions in online classes." *Educational Technology & Society* 28(4), 2025. https://hub.hku.hk/bitstream/10722/368255/1/content.pdf
33. Nicolas Michinov and Estelle Michinov, "More competition, less interaction: gamifying lectures using a leaderboard reduces female students' social engagement." *Journal of Computing in Higher Education* 38, 2026. https://link.springer.com/article/10.1007/s12528-025-09438-4
34. Q. Li, "The use of leaderboards in education: A systematic review of empirical evidence in higher education." *Journal of Computer Assisted Learning*, 2024. https://onlinelibrary.wiley.com/doi/full/10.1111/jcal.13077
35. "Not (Only) a Matter of Position: Player Traits Which Influence the Experience with the Leaderboard in a Digital Maths Game." 2023 (434 Irish primary children). https://link.springer.com/chapter/10.1007/978-3-031-49065-1_18
36. *The Hindu*, "Gamification in classroom: How the game overshadows the lesson," 24 April 2026 (Class 7 student quote). https://www.thehindu.com/education/gamification-in-classroom-how-the-game-overshadows-the-lesson/article70900881.ece
37. "Contests, gamification, and persistent engagement in educational technology." *Quantitative Marketing and Economics*, 2026 (10,000 students in India; leaderboard contest). https://link.springer.com/article/10.1007/s11129-026-09311-3
38. The Digital Personal Data Protection Act, 2023, India Code (Section 9, children). https://www.indiacode.nic.in/bitstream/123456789/22037/1/a2023-22.pdf
39. DPDP Atlas, "The DPDP Act for schools, edtech and learning platforms" (child under 18; exemptions; commencement). https://www.dataprotectionactindia.com/industries/edtech
40. ASER Centre, "ASER 2024 National Findings" (smartphone access, ownership, gender gap). https://asercentre.org/wp-content/uploads/2022/12/ASER-2024-National-findings.pdf
41. Christopher A. Stockus and Ethan Zell, "Moderators of the big-fish-little-pond effect in educational settings: A scoping review." *Social and Personality Psychology Compass* 18(1), 2024. https://compass.onlinelibrary.wiley.com/doi/10.1111/spc3.12860
42. Lindie van der Westhuizen et al., "The big-fish-little-pond effect on academic self-concept and interest in first- and third-grade students." *Learning and Instruction* 87, 2023. https://www.sciencedirect.com/science/article/abs/pii/S0959475223000713
43. AppWinners, "How Duolingo Grew to 100M+ Monthly Users" (secondary; leagues +17% learning time). https://appwinners.eu/guides/how-duolingo-grew
44. Duolingo Wiki, "Streak" (secondary; grey flame when today is not done). https://duolingo.fandom.com/wiki/Streak

### Methodology and limits

Searched product help centers, official blogs, app store listings, peer-reviewed studies, Indian policy, and ASER 2024. Product mechanics are taken from official documentation where possible; secondary sources are labelled. No user interviews, no classroom observation, and no A/B test were run for this report. Most leaderboard research is higher education or adult; primary-school evidence is thinner. The India RCT is a time-boxed contest with prizes, not a permanent class board. The DPDP Rules are not yet fully in force. Treat this as a reasoned design brief and a set of hypotheses to test with teachers and children, not as a clinical trial.
