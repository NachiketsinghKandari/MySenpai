# Duolingo feedback research → MySenpai

Status: research note for the design foundation. Not a spec.
Date: 9 Dec 2026.
Scope: the seven local sources listed in §0 only. No external browsing.
Contract: `.opencode/skills/interface-craft/SKILL.md` (Lamp & Leaf principles, still in force) and
`docs/design/foundation-brief.md` (Marigold & Ink palette, chosen 9 Dec 2026).

This note extracts the *feedback* layer of Duolingo: streaks, praise, progress framing,
leaderboards, notifications. It deliberately does not extract the visual language; the brief
already rules that out.

---

## 0. Method and citation key

The four `.txt` files are auto-generated DownSub transcripts. They have **no timestamps**; the
text is hard-wrapped at ~40 characters, so the only stable locator is the line number. Citations
below are `(KEY, line–line)`. Open the file, search the quoted phrase. Punctuation in quotes is
cleaned; words are unchanged.

| Key | File | What it is | Evidential weight |
|---|---|---|---|
| UX | `[English (auto-generated)] UX Tricks Duolingo Uses That You Can Steal For Your App` | Designer breakdown of mechanics | High for *what the app does*, low for *why it works* (creator interpretation) |
| SEC | `[English (auto-generated)] The Secret Behind Weirdly Addictive Apps` | Agency essay on emotional design | Medium; secondary claims, some numbers |
| WSJ | `[English] How Duolingo Turned a Free Language App Into a $7.7B Business` | Business journalism with Duolingo staff quotes | Medium–high; reporter-sourced |
| ONB | `[English (auto-generated)] The Worlds Best Mobile App Onboarding (Duolingo)` | Developer teardown of the onboarding flow | High for flow, medium for psychology |
| DES | `duolingo-design.md` | Design-token extraction of the marketing site | Visual language only; **not** app mechanics |
| ANI | `[English] How we animate the Duolingo world` | Duolingo animators' conference talk | High for intent, low for effect sizes |
| DEST | `[English (auto-generated)] Using My Programming Skills To DESTROY Duolingo` | Satire: automating the app | Useful only as an integrity warning |

**What the corpus is not.** It contains no primary research with children, no Indian classroom
context, no data on shared devices or low bandwidth, and no coverage of Duolingo's leagues. Every
claim below is labelled as *observed mechanic*, *claimed effect*, or *my inference*. Where the
corpus is silent, it says so rather than filling the gap from memory.

**The design doc is not a mechanics source.** `duolingo-design.md` describes the marketing site,
not the app. It is also internally inconsistent about the primary action: line 14 says green is
"not the primary CTA color", line 98 describes "Filled green button for 'Get started'", and line
199 says "no distinct CTA color". Use it for type, spacing, and radius language only. Its 12px
radius also conflicts with Marigold & Ink (18–22px cards, 13px controls), so do not import either
its radii or its green.

---

## 1. The one transferable idea: the teacher replaces the character

Duolingo's single largest lever is not the streak. It is that the app is a *character*.

> "Most other apps have a logo, Duolingo has a character, and the difference matters more than it
> sounds. A logo sits in the corner of your screen and does nothing. A character has moods, it
> reacts, it remembers." (UX, 23–29)

The creator describes the resulting obligation plainly:

> "I always feel as though I'm trying to uphold a promise to this character instead to this app."
> (UX, 61–63)

Duolingo's own brand language, quoted in the same source, is "biggest cheerleader, but also very
persistent", "not shy about checking in or laying on a guilt trip" (UX, 40–43). That is the whole
trade: warmth plus social pressure, delivered by a fictional being.

MySenpai has no mascot by product decision, and should not get one. But the *function* the
character performs — a real person who notices whether you showed up — is already filled, better,
by the class teacher. The strategic conclusion is not "add a character". It is:

1. The teacher is the promise-holder. The app must never pretend to be one.
2. Therefore the app's voice is a teaching assistant: it states facts, gives the next task, and
   gets out of the way. It does not coax, miss you, or guilt-trip.
3. The emotional beat that Duolingo buys with animation (SEC, 84–93) MySenpai must buy with
   *specificity*: the exact point that landed, the exact words the child said, the exact thing to
   try next. Specific beats cute, and it survives a 320px screen and a slow connection.

This is also why the corpus's biggest numbers do not transfer. Duolingo's animation system is
credited with DAU rising "from 14.2 million to over 34 million within 2 years" (SEC, 56–67). That
is a correlation in a consumer app whose product *is* the character. MySenpai's product is a
teacher's assignment. Copying the cause without the context would be cargo cult.

---

## 2. Streak mechanics

### 2.1 What Duolingo does

A day with at least one lesson extends the streak. The streak is born during onboarding, before
the account exists:

> "a streak is born. Practice every day to help it grow." (ONB, 290–292)

Each day gets an animation and a claimable reward; longer streaks unlock chests, gems, and double
XP "to come back tomorrow" (UX, 476–486). The icon is a flame, and the metaphor is doing work:

> "fire needs to actively be maintained or it goes out. So, imagine this is like your little flame
> that will go out if you leave it alone." (UX, 511–517)

A **streak freeze** preserves the chain for a missed day, but the creator notes it is deliberately
less satisfying than doing the lesson: "it's not as rewarding as just doing a lesson that day
because you've put your fire out or frozen for that sec and you put it back up" (UX, 520–526).
Repair is a consumable, not a right.

### 2.2 Why the flame works

Three mechanisms, in order of strength:

**Loss aversion.** The corpus gives the standard ratio and then the confession:

> "humans they kind of don't like losing things more than they like gaining things... roughly
> losing $20 hurts twice as much as finding $20 feels good." (UX, 487–495)

> "Once you have a 47-day streak, you're not motivated by learning anymore, you're motivated by
> not losing that streak." (UX, 499–502)

> "A visible growing streak makes users afraid to break their progress." (UX, 542–544)

**Identity.** The onboarding teardown ties streaks to social identity theory: the user wants to be
"someone who's actually maintaining and keeping up with that streak" (ONB, 299–312). The streak is
not a number; it is a claim about who you are.

**Maintenance metaphor.** Fire is uniquely good at this because it is *consuming*: it requires
fuel, it visibly dies, and it cannot be banked. A checkmark does not have that property. This is
also why the metaphor is dangerous for a child: it converts a missed Tuesday into a small death.

### 2.3 Milestones and social proof

Milestones are used to sell the habit, not just reward it:

> "you'll be two times more likely to complete the course if you get to this 50-day streak or
> 30-day streak" (ONB, 313–318)

That is a marketing claim delivered to a user who has not yet started. Treat the number as
unverified. The structural point stands: Duolingo spaces milestones far apart (7, 30, 50, 100,
365) so that the *next* one is always visible but rarely reached.

### 2.4 What breaks when you move this into a school

| Duolingo condition | MySenpai condition | Consequence |
|---|---|---|
| Adult chooses to use the app | Child is assigned by a teacher | Consent for persuasion is absent |
| Missing a day costs only the user | Missing a day can mean a teacher's remark, a parent's scolding | The loss is social, not personal |
| 365-day horizon | 10-month school year with exams, festivals, holidays | A long chain is guaranteed to break for reasons the child cannot control |
| One user, one device | Shared parent phone, sibling use | Notifications are read by the wrong person |
| Streak repair is purchasable | No payments for a child | The ethical escape valve (freeze) must be free and automatic |
| App opens count | Only a completed recitation should count | Opens and taps must never extend the streak |

The corpus itself supplies the test:

> "This only works ethically when the underlying behavior is generally good for the user. So, just
> don't build artificial streaks just to manipulate engagement metrics." (UX, 527–535)

Reciting a textbook answer aloud is good for the child. But the child did not choose the
persuasion, cannot leave the class, and bears the social cost of a broken chain. So the *fact* of
consistency may be shown; the *threat* of losing it may not.

### 2.5 Translation: the weekly school streak

The brief already says it: seven-day strip, weekends rest, "3 weeks in a row" (foundation brief,
lines 45–48). The research adds the rules that make it humane.

| Rule | Value | Reason |
|---|---|---|
| Unit of the chain | **Week**, not day | Caps loss at five days; a bad Wednesday does not erase 47 days |
| Required days | **5** (Mon–Fri) | The built-in freeze is the weekend; it is free and automatic |
| Weekend display | **Rest**, not empty | An empty outline reads as failure; a rest mark reads as the calendar |
| What counts | One **completed recitation** (all six questions answered) | App opens and partial sessions must not extend it |
| Rollover | Monday 00:00 IST | Matches the school week; no midnight countdown copy |
| Milestones | 1, 3, 6, 12 weeks | Spaced enough to mean something, close enough for a Class 3 child |
| Repair | **None for sale.** Teacher can mark a week "no recitation" (exams, festivals, holidays) | The only legitimate freeze is a school calendar event, not a purchase |
| Missed week | "Start again this week." Never "You lost 12 weeks." | Loss framing aimed at a child is coercion |
| History | Last week's shape, small, factual | Shows consistency without threatening it |
| Saturday school | Per-class setting for schools that work Saturdays | Do not label a school day "Rest" |

Two additions the corpus does not have and the Indian context requires:

- **Exam and festival weeks.** A teacher control that excludes a week from the chain. Without it,
  the streak calls a child a quitter for observing Diwali or sitting an exam.
- **No hours, no minutes, no countdown.** The "11:50pm panic" is a documented Duolingo behaviour
  (UX, 503–509). A school product should never create it. The reminder, if any, goes at 5pm.

### 2.6 Copy

Approved strings (sentence case, no emoji, no exclamation):

- Strip header: `This week`
- Strip fraction: `3 of 5 days`
- Weekend cells: `Rest`
- Monday: `New week. One recitation starts it.`
- Milestone: `3 weeks in a row.`
- Milestone detail: `Five days each week.`
- Missed week: `Start again this week.`
- History: `Last week: 4 of 5.`
- Teacher-excluded week: `No recitation this week.` (the strip shows a dash, not an empty day)

Rejected: `Don't lose your streak`, `Your streak is about to end`, `Day 12!`, `Keep the flame
alive`, any countdown. Those are Duolingo's loss frame, not a school's.

---

## 3. Positive feedback loops

### 3.1 The loop Duolingo runs

Observed sequence, assembled from the corpus:

1. **Trigger** — widget, notification, character in the icon (ONB, 221–240; WSJ, 109–118).
2. **Action** — a two-minute, low-friction exercise: tap, drag, pick. "none of these require any
   typing on a tiny keyboard... almost none of them require more than a second or two of thought"
   (UX, 308–319).
3. **Reward** — deliberately variable: XP, gems, chests, animations. "the exact same mechanism
   that makes slot machines so compelling" (UX, 362–367). The chest's contents are hidden until
   opened, and "90% of the time one of your quests is going to be spend a certain amount of time
   on the app. That is purely psychology" (UX, 396–400).
4. **Investment** — streak, profile, custom character, friend streaks. "personalization creates a
   psychological ownership" (UX, 419–437).

Steps 1, 2, and 4 are usable. Step 3 is the manipulation layer, and it is the one the corpus
spends the most words on. MySenpai should take the loop and replace the variable reward with a
*predictable, truthful* one: the point that landed.

### 3.2 Praise copy

The most useful finding in the corpus is negative: Duolingo avoids the word "wrong".

> "it doesn't just say wrong... it says let's correct this. This is the correct solution. It's not
> really these red tones, but it is the yellow tones so that we know this is a warning. You got
> this a little wrong. This isn't quite right, but it's not red like stop." (UX, 266–277)

The design intent is explicit: remove shame from failure without hiding the correction (UX,
288–300). Note the precise mechanism: **amber, a joint task ("let's correct this"), the correct
answer shown immediately**. Not praise. Not "great try". The child is told what happened and what
to do.

That maps cleanly onto Marigold & Ink's `mustard #C98A00` partial role and `brick #B3402E` error
role. Mustard is "not yet said"; brick is reserved for recording failure and true errors, not for
a missing key point.

What the corpus does *not* support is generic praise. There is no evidence that "Good job!" helps;
there is evidence that *specific, immediate* feedback does ("They're emotional feedback. They
create loops" — SEC, 84–93). So the rule is: name the act, not the child's worth.

| Do | Don't |
|---|---|
| `Said it.` + the matched words | `Excellent!` |
| `Four of six points.` | `Great effort!` |
| `You said this without hints.` | `You're a star!` |
| `Next time, add this point: …` | `Keep going, champion!` |
| `Not yet.` | `Wrong.` |

### 3.3 Progress framing

Duolingo's progress is countable and always visible: "Lessons have progress bars and are laid out
in a journey" (WSJ, 34–35), and the brief's "countable progress" is the same instinct. The usable
version for MySenpai is to count the *real unit*: six questions, six key points, one chapter. Never
a synthetic XP bar, because XP is a currency that can be inflated and compared; points are the
child's own work.

> "success states don't need to be huge, but they should feel intentional." (SEC, 105–106)

A fraction of the actual task is intentional. A percentage is a grade. `4 of 6 points` is
information; `67%` is a judgement, and it invites the child to stop at "passing".

### 3.4 Comparison and "top X%"

The corpus contains social proof aimed at *buyers*, not learners: "learners with our widget are 60%
more likely to keep their streak" (ONB, 323–327), "two times more likely to complete the course"
(ONB, 313–318). These are marketing claims with no visible methodology, delivered before the user
has any data of their own. They are not a model for child-facing feedback.

"Top X%" does not appear in the corpus at all. Do not import it. For a child it fails every test:
it is relative (the cohort changes), unstable (a good week can lower your rank), non-actionable
(knowing you are 23rd does not tell you which point to say), and it converts the goal from
"say the answer" to "beat Rohan". The only comparison worth showing a child is to their own last
attempt:

- `Last time: 3 points. Today: 5.`
- `You used two hints last time. None today.`

For the class, compare the class to its own last week, never to another class by name.

### 3.5 Milestone badges

Duolingo's badges are visual currency: tiers, chests, gems. MySenpai should keep the milestone and
drop the badge art. A line of text in the streak block carries the same information without
creating a collectible set to complete. "One celebration per chapter" (SKILL.md, motion) already
caps the volume; the milestone should not be a second celebration.

Milestones worth naming, in order: first recitation; first full coverage (`6 of 6`); first week
complete; 3 weeks; 6 weeks; 12 weeks. The first two are immediate and are what a young child
actually needs. The rest are for the habit.

### 3.6 Celebratory moments

Duolingo ends a lesson with a sequence of screens: accuracy, time, XP claim, quest chest, streak
(UX, 356–394). That is at least four celebration beats for one lesson. MySenpai's contract allows
one, at the chapter boundary, as a held card (foundation brief, 47–49).

The design rule that follows: **celebrate the completion of work, not the size of the score.** A
child who finished six questions at 2/6 did the work and should get the card. A child who got 6/6
in two questions did less. If the card's visual intensity tracks the score, the product teaches
that the number is the point.

### 3.7 Healthy vs manipulative: a five-question test

My synthesis, built from the corpus's own ethical caveat (UX, 527–535) and the school context.

1. **Truth** — does it tell the child something true about their own work?
2. **Next action** — does it change what the child does next in a useful way?
3. **Manufactured loss** — if ignored, is the loss real, or did the product invent it?
4. **Exit** — can the child stop without losing learning or standing?
5. **Beneficiary** — does the child benefit, or only the metric?

A mechanic that fails 1 or 2 is decoration. Fails 3 or 4 is coercion. Fails 5 is extraction.

| Duolingo mechanic | Evidence | Verdict for children | MySenpai use |
|---|---|---|---|
| Immediate right/wrong feedback | UX 266–306; ANI 218–231 | Healthy | Point chip flips to jade, `Said it` |
| Specific error correction | UX 266–306 | Healthy | `Not yet` + the missing point, mustard |
| Progress bar / fraction | WSJ 34–38 | Healthy | `4 of 6 points` |
| Streak | UX 467–554 | Conditional | Weekly strip, no threat, free rest |
| Milestone | ONB 313–318 | Conditional | Text at 1/3/6/12 weeks |
| Character praise | SEC 84–112 | Conditional | Teacher's line, not the app's |
| XP / levels | WSJ 34–38; UX 378–386 | Unhealthy on the child surface | Report only, or omit |
| Variable reward chest | UX 362–414 | Manipulative | Reject |
| Guilt notification | WSJ 123–135 | Manipulative | Reject |
| Streak freeze purchase | UX 520–526 | Manipulative | Reject; calendar exclusion instead |
| Leaderboard rank | (not in corpus) | Unhealthy | Class read-out, no rank |
| Social-proof percentages | ONB 313–340 | Marketing only | Never to a child |
| Fake personalization questions | ONB 156–172 | Manipulative | Ask only what changes the product |
| Confetti / celebration inflation | UX 356–394 | Manipulative at volume | One held card per chapter |

---

## 4. Leaderboards

### 4.1 Corpus status: a real gap

**The local corpus does not describe Duolingo's leagues at all.** It covers friend streaks (UX,
455–465) and social proof (ONB, 123–132, 313–340), but not tiers, promotion, demotion, or weekly
XP groups. Anything below marked *external* is general knowledge, not evidence from these files.
Verify it against Duolingo's own documentation before putting it in a spec.

### 4.2 How leagues work (external, unverified)

Duolingo groups roughly 30 learners into a weekly league by tier (Bronze through Diamond). Rank is
by XP earned that week. The top handful promote; the bottom handful demote; the group resets every
week. XP is awarded for lessons, quests, and streak milestones, so the ranking measures *volume of
activity*, not learning. Because the group is fixed at 30 and promotion slots are fixed at ~10,
one learner's promotion is another's non-promotion: it is a fixed-sum game. The reset means a bad
week is erased, which is merciful, but it also means the treadmill never ends.

### 4.3 What they optimize

Volume and frequency of app use. XP is a proxy for time-in-app, and the ranking rewards the
cheapest way to produce XP, not the hardest learning. The corpus shows the same incentive in the
quest system: "90% of the time one of your quests is going to be spend a certain amount of time on
the app" (UX, 396–400). A league built on XP will always drift toward the behaviour that farms XP.

### 4.4 Anxiety and competition risks for children

- **Public rank is public shaming for the bottom half.** A Class 6 child can see, weekly, that
  they are 28th of 30.
- **The metric becomes the goal.** Children learn to farm the easiest XP, which is the opposite of
  reciting a hard answer aloud.
- **Fixed-sum competition.** There is no version of "top 10 promote" where everyone can win.
- **Cohort effects.** A strong class makes a good child look average; the number says nothing
  about their own progress.
- **Parent pressure.** Shared phones mean a rank is seen by the family, not just the child.
- **Gaming and cheating.** The corpus's own satire shows how easily the exercises are automated
  (DEST, 91–98), and a league is exactly the incentive that makes cheating rational.
- **Anxiety for the anxious.** A live scoreboard during class raises the cost of speaking, which
  is the behaviour MySenpai is trying to make safe.

### 4.5 The teacher-led class read-out

The teacher needs to know who needs help. That is a *teaching* view, not a leaderboard. The
difference is the sort order and the audience.

**Should show (teacher only, or projected as aggregate):**

- Class coverage for the assigned chapter: `Class 7B: 41 of 54 points said this week.`
- The teaching gap: `Three points nobody has said yet: …`
- The action list: `Four students have not started.` Names visible to the teacher, sorted by need.
- Class trend against its own last week: `Last week: 36. This week: 41.`
- Per-student detail on tap: points said, hints used, last session, the teacher's own note.

**Should not show:**

- Individual rank, podium, top three, promotion/demotion.
- `Top 10%` or any percentile to a child.
- A live scoreboard during a lesson.
- Names of low performers on a projected screen.
- Points for time in app, opens, or speed.
- A public "most improved" that reveals who was worst.
- A class-vs-class league with named children.

**Rules:** default sort is "not started", then "fewest points said"; the child surface never shows
another child's name or number; if the teacher projects, only aggregates; the board resets with the
chapter, not with a calendar week of XP; individual scores are visible to that child and that
teacher only.

### 4.6 Copy

- Aggregate: `Class 7B: 41 of 54 points said this week.`
- Gap: `Three points nobody has said yet.`
- Action: `Four students have not started.`
- Trend: `Last week: 36. This week: 41.`
- Privacy promise (child report): `Only you and your teacher see this.`

Rejected: `You are 12th in your class`, `Top 5 this week!`, `Promotion zone`, `You're about to be
demoted`.

---

## 5. Notification and return triggers

### 5.1 Evidence

Duolingo treats notifications as a bandit problem: hundreds of candidate messages, an algorithm
that learns which one brings the user back, and per-language timing (WSJ, 139–188). The company
runs "hundreds of A/B tests" at any moment, with "around 5% of its user base act[ing] as unknowing
guinea pigs", and has run "more than 10,000" tests (WSJ, 204–225).

The most effective message was a guilt trip:

> "We decided that the last notification we would send you was telling you, 'Hey, these
> notifications don't seem to be working. We're gonna stop sending them for now.' Sending that got
> people to come back a lot because they felt guilty. It's like your mother telling you like,
> 'Okay, well, I'll stop, like, guilt tripping you.'" (WSJ, 123–133)

Duolingo says this produced a 3% rise in retention (WSJ, 134–135). It works. That is the problem.

The onboarding teardown shows the *acceptable* version of the same lever: ask at the moment of
value, and say what the user gets.

> "Don't ask for notifications as soon as they hop in, but tie it to some type of value. So I'd
> remind you to practice so that it becomes a habit." (ONB, 213–219)

### 5.2 Rules for a school product

| Rule | Detail |
|---|---|
| Trigger | A teacher assigned a recitation. Nothing else. |
| Volume | Max 2 per assignment (one the evening before, one on the due morning); max 1 per day per child |
| Time | 5–7pm IST on school days; none after 8pm; none Saturday or Sunday |
| Content | Task, chapter, duration. No persona, no streak, no emotion. |
| Channel | Push if installed, otherwise the home banner. No direct messaging to a child. |
| Consent | Teacher enables per class; parent/guardian consent per school policy; child can mute without penalty |
| Exam/festival weeks | Teacher marks the week; no notification fires |
| Measurement | Completion of the assignment, not open rate. No copy experiments on minors. |
| Failure | If the child does not return, the teacher sees it. The app does not escalate. |

One legal note outside the corpus: under India's DPDP Act 2023, under-18 users are children,
verifiable parental consent is required, and behavioural tracking/targeted advertising at children
is restricted. Confirm with counsel before shipping any engagement instrumentation.

### 5.3 Copy

- Evening before: `One recitation for tomorrow: "The water cycle". About 4 minutes.`
- Due morning: `Due today: "The water cycle". You can say it after school.`
- Teacher-excluded week: no notification.
- Never: `Your streak will end`, `Duo misses you`, `You haven't practised in 5 days`, `We'll stop
  reminding you`, `Come back for a reward`.

### 5.4 Why the guilt notification must not ship

It imposes a social obligation the child never agreed to, from a being that does not exist, on a
device the family may share. In a school product the obligation is already real: the teacher
assigned the work and will notice. Simulating a second, sadder teacher adds nothing and teaches
the child that affection is conditional on compliance. That is the exact opposite of a calm
classroom.

---

## 6. Ten patterns MySenpai could adopt

Summary first; details follow. Each is written to be buildable on existing surfaces
(`StudentHomePage`, `RecitePage`, `SessionReportPage`, `TeacherClassPage`).

| # | Mechanic | Surface | Main risk |
|---|---|---|---|
| 1 | Weekly strip replaces the day count | Home, report | A reset feels like loss; empty days read as failure |
| 2 | `Said it` on the key point, with the matched words | Recite, report | Generous grading makes the stamp a lie; six stamps dilute it |
| 3 | Coverage as a named fraction, not a percentage | Report, recite end | Reads as marks; 2/6 can shut a child down |
| 4 | Exactly one next step | Report, home | Rehearsing one line; next score drops; feels like homework |
| 5 | Week milestones, not day counts | Home, teacher | Too slow for a young child; one miss delays recognition |
| 6 | One held completion card per chapter | End of recite | Celebrates finishing at low coverage; one more screen to skip |
| 7 | The teacher's one-line note is the praise | Report, teacher | Teachers won't write it; generic praise trains indifference |
| 8 | `Without hints` is the achievement; hints are free | Report, recite | Shame around help-seeking |
| 9 | Class read-out, never a class rank | Teacher class | Aggregates hide the invisible child; teachers sort by score anyway |
| 10 | One assignment notification, no streak guilt | Push, home | Daily pressure; shared phones; teacher-driven spam |

### 6.1 Weekly strip

**Mechanic.** Mon–Sun strip. A day fills jade when a recitation is completed. Saturday and Sunday
are drawn as rest (muted dash), not as empty slots. The chain is counted in weeks; the current week
shows days. The strip replaces `N day streak` as the object on home.

**Copy.**
`This week` / `3 of 5 days` / `Rest` / `New week. One recitation starts it.` / `3 weeks in a row.`

**Where.** Home, above the today card; report footer, small.

**Risk.** A weekly reset can feel like losing progress every Monday, and an empty Tuesday reads as
failure. Mitigate: rest marks are visually distinct from missed days; no red; last week's shape is
shown as history; exam weeks are excluded by the teacher, not the child.

### 6.2 `Said it` on the point

**Mechanic.** When the transcript covers a key point, that point's chip flips to jade and reads
`Said it`. Under it, the matched words from the child's own speech, in quotes. Unsaid points read
`Not yet` in mustard. One state change per point, no sound loop, no stamp animation beyond a 340ms
flip.

**Copy.** `Said it.` / `Not yet.` / matched phrase: `"…it changes into water vapour"`.

**Where.** Recite, point list beneath the question; carried to the report unchanged.

**Risk.** If grading is generous, the stamp is false and the child memorises a wrong answer. Show
the matched words so the claim is checkable, and keep the threshold at the teacher's key point, not
a fuzzy semantic match. Six stamps per chapter is the cap; do not stamp individual words.

### 6.3 Named coverage

**Mechanic.** The report's first line is a fraction of key points, followed by the missing points in
the teacher's own wording. No percentage, no grade, no colour on the number itself.

**Copy.** `4 of 6 points.` / `Two left:` / `"It is measured in litres."` / `"It has no fixed shape."`

**Where.** Report, top block; end-of-recite sheet.

**Risk.** It reads as marks. At 2/6 a child may stop trying. Mitigate: the headline sentence is what
was said, the missing points appear once in a quiet list, and the next step is one item, not four.
Do not put the fraction in brick.

### 6.4 One next step

**Mechanic.** Exactly one missing point is promoted to `Next time`. The rest are deferred to the
report, not repeated. The teacher can pin which point.

**Copy.** `Next time, add this point:` / `"It is measured in litres."`

**Where.** Report, after the coverage block; home, in the last-recitation line.

**Risk.** The child rehearses one sentence and ignores the chapter; the next score can drop because
the promoted point was the easy one. Rotate the promoted point by question order, and let the
teacher pin the one that matters.

### 6.5 Week milestones

**Mechanic.** At 1, 3, 6, and 12 consecutive weeks, one line appears in the strip block. No badge
art, no modal, no sound.

**Copy.** `First full week.` / `3 weeks in a row.` / `Five days each week.`

**Where.** Home streak block on Monday; teacher class page as a class-level count.

**Risk.** Too slow for a Class 3 child, and a single missed day delays recognition by a week.
Mitigate: first recitation and first `6 of 6` are separate, immediate moments that do not depend on
the streak.

### 6.6 Held completion card

**Mechanic.** After the sixth question, one held card: chapter name, `6 of 6`, the week strip, one
action. Static-first; motion is a 300–380ms fade, never confetti. No second screen, no reward to
claim.

**Copy.** `Chapter done.` / `You said all six points.` / `This week: 4 days.` / `See my summary`

**Where.** End of recite, replacing any per-answer celebration.

**Risk.** Celebrating completion at 2/6 teaches that finishing is the goal. The card must state
coverage plainly and celebrate the work, not the score. If coverage is below the teacher's
threshold, the heading is still `Chapter done.` and the next line is the truth.

### 6.7 Teacher's line

**Mechanic.** One editable sentence at the top of the report, written or picked by the teacher from
three templates. The child sees it before any number. Optional; absence is better than `Good job`.

**Copy.**
`Well said, Riya. You said all six points without hints. Speak a little slower next time.`
`Four points said. Practise the last two aloud before Friday.`
`You started again this week. That is the difficult part.`

**Where.** Report, above the coverage block; teacher student page, one field.

**Risk.** Teachers will not write it, and a generic template trains the child to ignore praise.
Cap at three templates, one editable line, and let the teacher send without a note.

### 6.8 `Without hints`

**Mechanic.** Track hint use per question. The report names the stronger result in text. Hints never
reduce a visible score and never lock the next question.

**Copy.** `Said without hints.` / `You used two hints. Say it once more without them.`

**Where.** Report, one line under coverage; recite hint sheet, neutral.

**Risk.** A child who needs hints daily sees a permanent failure label and stops asking for help.
Mitigate: hints are unscored, the teacher sees the count, and the child sees an invitation to retry,
not a penalty.

### 6.9 Class read-out

**Mechanic.** Teacher view aggregates the class for the assigned chapter: points said, points nobody
has said, students not started, trend against last week. Default sort by need. Child surface shows
no other child's data.

**Copy.**
`Class 7B: 41 of 54 points said this week.`
`Three points nobody has said yet.`
`Four students have not started.`
`Last week: 36. This week: 41.`

**Where.** Teacher class page; optional projector mode with aggregates only.

**Risk.** Aggregates hide the child who said nothing, and teachers will sort by score if the control
exists. Default sort is `not started`; individual detail requires a tap; no exportable ranking.

### 6.10 One assignment notification

**Mechanic.** One notification the evening before, one on the due morning, both tied to a
teacher-assigned task. No notification for streak, re-engagement, or "we miss you". None on
weekends or excluded weeks.

**Copy.**
`One recitation for tomorrow: "The water cycle". About 4 minutes.`
`Due today: "The water cycle". You can say it after school.`

**Where.** Push; home banner if push is denied.

**Risk.** A teacher who assigns daily turns this into daily pressure, and a shared phone means the
whole family reads it. Cap per class, show the teacher how many notifications the class received
this week, and never escalate when the child does not return.

---

## 7. What not to adopt

| Pattern | Evidence | Why it fails here |
|---|---|---|
| Variable-reward chest | UX 362–414 | Gambling mechanic; teaches the child to chase the reveal, not the answer |
| Quest that rewards time in app | UX 396–400 | Rewards presence, not recitation; directly gameable |
| Guilt notification | WSJ 123–135 | Works on adults; coercive to a child and corrosive to the teacher relationship |
| Streak-freeze purchase | UX 520–526 | Monetises a child's anxiety; the free equivalent is a school-calendar exclusion |
| XP on the home hero | UX 378–386; WSJ 34–38 | Currency that invites comparison and inflates; SKILL.md already bans it on home |
| League / promotion / demotion | (not in corpus) | Fixed-sum public rank; anxiety, gaming, and shame for the bottom half |
| `Top X%` | (not in corpus) | Relative, unstable, non-actionable; makes the metric the goal |
| Fake personalization questions | ONB 156–172 | Asks for data that changes nothing; teaches the child the app is pretending |
| Deceptive paywall framing | ONB 422–426 | "It looks like $7.99 per month but it's actually for 12 months" — a dark pattern, not a model |
| A/B tests on children's copy | WSJ 204–225 | No consent, no oversight; fix the copy and review it instead |
| Per-answer celebration | UX 356–394 | Four celebration beats per lesson; contract allows one per chapter |
| Mascot / character voice | UX 23–82; SEC 56–112 | Product decision; the teacher already holds the relationship |

---

## 8. Contract conflicts already in the code

These are observations from the current worktree, not recommendations. They matter because they
show the Duolingo pull is already in the product, in exactly the forms the contract bans.

`app/src/pages/StudentHomePage.tsx`:

- Lines 187–196: a `Flame` icon, `{user.streak} day streak`, and `Small steps every day`.
  `Small steps every day` is named in SKILL.md's hard ban #10 as AI-voice filler.
- Lines 197–211: an XP stat card, `{user.xp} XP`, and `Your first recitation earns XP`. XP on the
  home hero is hard ban #2.
- Lines 169–184: the tutor bubble, `"There is no rush. Say what you remember, and we'll build from
  there."` Both `No rush` and `built from there` are literal examples in hard ban #10.
- The block is three stat cards in a row (streak, XP, class), which the SKILL.md table explicitly
  replaces with "one streak object + one line of facts".

`app/src/pages/RecitePage.tsx` already has the right primitive: `recite-points-said` and
`pointsSaid(correctPoints.length, saidTotal)` (lines 2135–2137). Patterns 2 and 3 are copy and
placement work on top of it, not new machinery.

Conclusion: the first migration is subtractive. Remove the flame, the day count, the XP card, and
the reassurance line; the weekly strip and the point fraction can take their place without a new
component.

---

## 9. Evidence ledger

| Claim | Source | Quote or paraphrase | Confidence |
|---|---|---|---|
| Character, not logo, creates obligation | UX 23–82 | "A character has moods, it reacts, it remembers." | High (mechanic), low (causal) |
| Duolingo's brand embraces guilt | UX 40–43 | "biggest cheerleader, but also very persistent" | High |
| Losses hurt ~2x gains | UX 487–495 | "losing $20 hurts twice as much as finding $20 feels good" | Medium (popular claim) |
| 47-day streak switches motive to loss | UX 499–502 | "you're motivated by not losing that streak" | High (user testimony) |
| Flame metaphor requires maintenance | UX 511–517 | "fire needs to be actively maintained or it goes out" | High |
| Freeze is less rewarding than the lesson | UX 520–526 | "it's not as rewarding as just doing a lesson" | High |
| Ethical streak test | UX 527–535 | "only works ethically when the underlying behavior is generally good" | High (design opinion) |
| Error copy avoids red and says "let's correct this" | UX 264–306 | "It's not really these red tones, but... yellow tones" | High |
| Variable reward = slot machine | UX 350–414 | "the exact same mechanism that makes slot machines so compelling" | High (mechanics), medium (psychology) |
| Quest rewards time in app | UX 396–400 | "90% of the time... spend a certain amount of time on the app" | Medium |
| Streak born in onboarding | ONB 288–312 | "a streak is born. Practice every day to help it grow." | High |
| Streak as identity | ONB 299–312 | "we want to be someone who's actually maintaining... that streak" | Medium (interpretation) |
| Signup framed as protecting progress | ONB 341–346 | "Don't lose your progress. Let's create a profile." | High |
| Notifications tied to value | ONB 213–219 | "tie it to some type of value" | High |
| Guilt notification raised retention 3% | WSJ 123–135 | "Sending that got people to come back a lot because they felt guilty" | Medium–high |
| Bandit algorithm for notifications | WSJ 139–188 | "named after... a slot machine in a casino" | High |
| 5% of users in A/B tests unknowingly | WSJ 204–225 | "around 5% of its user base act as unknowing guinea pigs" | Medium–high |
| App is "more like a game" | WSJ 26–38 | "Users have lives... experience points and streaks" | High |
| Animation correlated with DAU doubling | SEC 56–67 | "14.2 million to over 34 million within 2 years" | Low (correlation) |
| Small success states should be intentional | SEC 102–106 | "success states don't need to be huge, but they should feel intentional" | High (design opinion) |
| Speaking exercises can be spoofed | DEST 374–427 | "to Duolingo, it sounds like someone is speaking" | High (demonstrated) |
| Completion ≠ learning | DEST 334 | "100% is what I love to see. I am fluent in this language, after all." | High (satire) |
| Social-proof percentages | ONB 313–340 | "60% more likely to keep their streak" | Low (marketing claim) |

---

## 10. Gaps in the corpus

1. **Leagues.** No description of tiers, promotion, demotion, or XP grouping. Section 4.2 is
   external and marked. If leagues matter to the decision, get Duolingo's own help-centre pages.
2. **Children.** No child-specific evidence. Every psychological claim is from adult consumer
   products. Treat all of it as a hypothesis to test with teachers, not a finding about children.
3. **India.** No evidence on shared devices, parent phones, low bandwidth, or code-switching
   (Hinglish). The notification and privacy rules above are inferences from the context, not data.
4. **Learning outcomes.** Nothing in the corpus measures whether streaks or praise improve
   retention of the material. The WSJ piece is about revenue; the UX video admits "I don't think
   Duolingo actually has taught me much" (UX, 562–565).
5. **Teacher labour.** No evidence on whether teachers will write notes, pin points, or exclude
   weeks. Pattern 7 in particular is a bet on teacher time.
6. **Voice integrity.** The corpus shows the spoof, not the defence. MySenpai needs a separate
   decision on whether a TTS playback should pass grading; do not treat a clean transcript as proof
   of understanding.

---

## 11. Recommended order

1. **Subtract** the flame, day count, XP card, and reassurance copy from home (§8).
2. **Ship the strip** (pattern 1) and the point stamps (pattern 2) together; they are the same
   story: this week, and this point.
3. **Rewrite the report** around named coverage (3) and one next step (4). The primitive exists.
4. **Add the teacher line** (7) and `without hints` (8) only if teachers will use them; pilot with
   two classes before building the editor.
5. **Build the class read-out** (9) before any leaderboard idea returns. It answers the teacher's
   real question: who needs help.
6. **Ship one notification** (10) and measure assignment completion, not opens.
7. **Do not build** leagues, chests, freeze purchases, or per-answer celebration. Revisit only with
   child-specific evidence and a parent/teacher consent path.

Each step stays inside Marigold & Ink: no new hue, no mascot, no gradient, one gold action, one
celebration per chapter.
