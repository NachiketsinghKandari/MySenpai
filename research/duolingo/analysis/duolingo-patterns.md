# Duolingo web library — design observations

> Flow references below point at the full Duolingo library on `research/duolingo-asset`.
> This branch carries only the required subset; see `../REQUIRED.md` for the mobile-to-desktop map.

Source: `research/duolingo/web/`, 82 flows, 471 placements, 480px-wide WebP captures.
Every screenshot is a downscale of roughly a 1440px desktop viewport, about 1:3. Layout,
color, and component structure are reliable; type below roughly 14px and fine print are not.
Notes below come from the pixels, not from the manifest alt text alone. Where a claim depends
on unreadable detail it is marked **unclear**. The mobile library was still downloading and is
not used here, so there is no evidence for true phone breakpoints; the desktop layout keeps
mobile proportions, which is noted where it matters.

The point of this document is structure, not surface. MySenpai is paper, ink, jade, gold, one
vermilion stamp; Duolingo is white, green, blue, gold, purple, and a cartoon owl. What transfers
is sequencing, feedback anatomy, state language, and copy discipline.

---

## 1. Onboarding — `web/001-onboarding`, `web/003-answering-the-welcome-questions`

**Sequence.** Landing (`001/01`) → course grid (`001/02`) → loading (`001/03`) → mascot hello
(`001/04`) → motivation question (`001/05-06`) → proficiency question (`001/07-08`) → benefits
(`001/09`) → daily goal (`001/10-11`) → notification ask (`001/12`) → start choice (`001/13`).
Flow `003` is the same interview with a referral question and a different intro line
(`003/01-10`); the two captures overlap almost entirely.

**What works.**
- One question per screen. A thin full-width progress bar at the top, a back arrow at the left,
  and one primary button at the bottom right. No screen asks two things.
- The mascot's speech bubble is the question itself: "Why are you learning Korean?" (`001/05`),
  "How much Korean do you know?" (`001/07`). When an answer is picked the bubble swaps to a
  reaction in the same position ("Yay! Fun is my specialty!", "Okay, we'll build on what you
  know!"). The layout never jumps, and the prompt and response share one anchor.
- Cards are large and few: a 2-column grid of seven reason cards (`001/05`), a single column of
  five proficiency rows with bar-glyph icons of increasing height (`001/07`), four goal rows
  with a right-aligned word ("Casual", "Regular", "Serious", "Intense", `001/10`).
- Selected state is pale blue fill plus a blue border, so it survives grayscale (`001/06`).
- Disabled Continue is a real, designed state: flat grey pill, no border, no shadow. It becomes
  green only after a choice. The commit is explicit, never inferred.
- The notification permission ask has a reason first: "I'll remind you to practice so it becomes
  a habit!" (`001/12`). The OS dialog is shown in-page with an arrow pointing at ALLOW, and
  Continue still lets you skip.
- Benefits screen (`001/09`) is three rows with a colored icon chip, a bold claim, and a grey
  qualifier: "Converse with confidence / Stress-free speaking and listening exercises",
  "Build a large vocabulary / Common words and practice phrases", "Develop a learning habit /
  Smart reminders, fun challenges, and more". The third is the habit promise, not a feature.

**What MySenpai should take.**
- The interview rhythm: one decision per screen, the tutor's line at the top, one commit at the
  bottom. This maps cleanly to a voice onboarding where the question is spoken and the caption
  is the bubble.
- Reaction in place. The tutor should answer the learner's choice in the same slot, not navigate
  to a new screen to say "Great".
- Explicit disabled to enabled commit. For voice this is how you avoid grading a half-finished
  answer or a cough.
- Reason before permission, skip always available. The microphone ask deserves the same
  treatment: "I'll listen while you recite. You can type instead."
- The benefits list as a place to state the habit contract, one line per benefit.

**What not to copy.**
- The owl as the personality of every screen. MySenpai's tutor is a voice; the caption should
  be what was said, not a character's mood.
- `001/11` reacts "That's 15 words in your first week!" while the highlighted goal is 5 min/day.
  The numbers do not reconcile. Do not ship estimated outcomes you cannot stand behind.
- The 10-tile referral grid (`003/02`) is market research before the learner has seen the product.

---

## 2. Picking a course — `web/002-picking-a-course`

**Sequence.** The same course grid as `001/02`, then the hello (`002/02`). Two screens, both
duplicates from Onboarding.

**What works.** Twelve cards in four columns, each with a flag, a language name, and
"41.5M learners". The grid is the entire page. No secondary navigation, no filter, no search.
Scanning is instant because there is exactly one visual anchor per card.

**What MySenpai should take.** A card grid only when there are six or more choices. Each card
needs one anchor, a name, and one factual line. Fewer than six choices should be a list, not a
grid.

**What not to copy.** Learner-count social proof. Flags as the only differentiator; here they
are at least paired with names, which is the minimum.

---

## 3. Finding your level and the placement quiz — `web/004`, `web/005`, `web/006`

**Sequence.** Two-door start choice (`004/01`) → choice selected (`004/02`) → recommendation
(`004/03`) → placement exercise shell (`005/01`) → selected card (`005/02`) → correct banner
(`005/03`) → fill-in-the-blank (`005/04-05`) → incorrect sheet (`005/06`) → translation with
hint (`005/07`) → word tiles (`005/08-09`) → correct (`005/10`) → matching pairs (`006/01-03`)
→ typed translation (`006/04-06`) → typed correct (`006/07`) → typed answer (`006/08-09`) →
"Another correct solution" (`006/10`).

**What works.**
- The two doors are honest about effort and outcome: "Start from scratch / Take the easiest
  lesson of the Korean course" against "Find my level / Let Duo recommend where you should
  start learning" (`004/01`). The icons do the differentiating: a pin on a card versus a target.
- Placement reuses the lesson shell exactly (X, help, progress, Skip, Check), so nothing new has
  to be learned. What it adds is a calibration row under every result: TOO EASY / TOO DIFFICULT
  / REPORT (`005/03`, `006/03`). That row is the entire reason a placement test exists, and it
  is normally buried in settings.
- The result is framed as a provisional suggestion with an escape hatch: "Section 2 looks like
  the right level! Let's start there and we'll adjust later if we need to." (`007/10`).
- Correct feedback never covers the question. It is a pale green band across the bottom quarter
  with a white check circle, a two-word verdict, and the answer restated: "Nice job!" then
  "fried chicken" in Korean with romanization (`005/03`). The exercise above stays visible.
- Incorrect feedback is a bottom sheet with the question still visible above it: a red X circle,
  "Correct solution:" in red, the target sentence, then "Meaning:" and the translation
  (`005/06`). The learner compares instead of remembering.
- "Another correct solution:" (`006/10`) is an explicit admission that translation has more
  than one right answer. It is the only place in the library that admits grader fallibility.
- Typing has a visible fallback: "USE WORD BANK" (`006/08`), and word-bank exercises offer
  "USE KEYBOARD" (`006/04`). Two input modes, one toggle, same exercise.
- Matching pairs resolve in place, one pair at a time, with a green fill and a check per pair
  (`017/13`). No banner interrupts the matching.

**What MySenpai should take.**
- The two-door start: "Start at the beginning" versus "Check my level".
- The calibration row. For a voice tutor the equivalents are "Too easy / About right / Too
  hard" after a line, plus a separate "It didn't hear me" state that is not a difficulty signal.
- "We'll adjust later" copy. Placement must not read as a verdict on the learner.
- The correction sheet anatomy: what you said, what was expected, what it means. This is the
  single most reusable component in the library for MySenpai.
- The input-mode toggle. Voice needs the same: "Speak" versus "Type", always visible, never a
  penalty.

**What not to copy.**
- Twenty exercises to place a learner. Three read-aloud lines and one comprehension question
  would place a recitation student faster.
- The gold progress bar on typed questions (`006/04-06`). Its meaning is never explained
  anywhere in the flow. Do not use color as an unexplained mode signal.
- Per-card romanization at roughly 10px (`005/01`). It is unreadable at this capture size and
  probably at 1x on a laptop; if pronunciation support matters, it needs its own line, not a
  third line inside a 150px card.

---

## 4. After the placement quiz — `web/007-after-the-placement-quiz`

**Sequence.** Lesson complete (`007/01`) → scorecard modal (`007/02`) → score unlocked
(`007/03`) → score scale (`007/04`) → one-day streak (`007/05`) → streak goal (`007/06-07`) →
daily quests (`007/08`) → gems (`007/09`) → section recommendation (`007/10`).

**What works.**
- The scorecard is a grid of small tiles, green with a check or red with an X, under "Check out
  your scorecard!" and "Click the tiles below to reveal the solutions" (`007/02`). It is a
  review index, not a chart: every tile is a door back to one question.
- The score scale is one bar with the current and next values at the ends, plus a plain
  sentence about what the number means: "Your Score connects course progress to real-life
  skills" (`007/04`).
- The streak screen is object-first: a flame, then a very large "1", then "day streak", then a
  seven-dot week row (`007/05`). One number, one object, one week.
- The streak-goal picker is four rows with a word on the right (Good, Great, Incredible,
  Unstoppable). No paragraphs (`007/06`).

**What MySenpai should take.**
- The scorecard-as-index idea, reduced to one screen: tiles for each line with a state, tappable
  to replay.
- The two-part stat presentation: one big number, one object, one qualifier.
- The goal picker rows with a plain-language label on the right.

**What not to copy.**
- Ten screens between the end of the lesson and the path, most of them full-screen
  celebrations. Each has its own primary action. This is the clearest violation of "one primary
  action per view" in the library.
- "You'll be 2x more likely to complete the course!" (`007/07`). Unverifiable, and the kind of
  claim a tutor should never make.
- `007/08` is internally inconsistent in the capture: the header says "All Daily Quests
  complete!" while the only card shows 33/50 and an unopened chest. Whatever the intended
  state, the two signals are not reconciled.
- `007/03` and `007/04` use a different primary color (blue) for score screens. A third action
  color with no user-facing meaning.

---

## 5. Creating a profile and auth — `web/008`, `web/009`, `web/049`

**Sequence.** "Time to create a profile!" (`008/01`) → age (`008/02-03`) → method choice
(`009/04`) → form (`009/05-06`) → submitting (`008/07`) → inline error (`009/08`) → home
(`008/08`). Login (`049/02`) and wrong-provider recovery (`049/04`) are the same system.

**What works.**
- Account creation is optional at the point of first value: "CREATE A PROFILE" is primary, but
  "LATER" is a real, equal-width ghost button (`008/01`). The learner can keep progress on the
  device and decide later.
- The form is one narrow column, around 300px at 1x. Name is marked "(optional)". Password has
  an inline reveal eye. "FORGOT" sits inside the password field (`049/02`).
- The submitting state replaces the button label with three dots in place (`008/07`). Nothing
  moves.
- Inline error is specific and attached: red border, red dot, "Password too short" directly
  under the field, button still enabled so the user can retry (`009/08`).
- Wrong-provider recovery names the cause and promotes the fix: "Looks like your account was
  created with Google!" with a single "CONTINUE WITH GOOGLE" (`049/04`).
- Sign-up method screen gives three equal options with brand marks and no hierarchy games
  (`009/04`).

**What MySenpai should take.**
- Device-first, account-later. A voice tutor on a shared device should work before sign-in.
- In-place submitting state and specific inline errors.
- Provider recovery copy.
- One narrow form column, one primary.

**What not to copy.**
- Blue as the account action color while learning is green. MySenpai should have one action
  color (gold) and one destructive/recording color (vermilion), with no third.
- Terms and privacy text at roughly 9px. It is present but unreadable; that is not consent.

---

## 6. Learn path, menus, and sections — `web/010`, `web/011`, `web/014`

**Sequence.** Path (`010/01`) → mid-unit (`010/02`) → end-of-unit (`010/03`) → course dropdown
(`011/05`) → overflow menu (`011/06`) → section list (`014/02`) → completed section (`014/03`).

**What works.**
- One header bar states position and next action: small "SECTION 1, UNIT 1" above "Find your way
  at the airport", with Guidebook as the only secondary button (`010/01`). The bar color changes
  between units, but the structure does not.
- Node grammar is learnable without a legend: star = lesson, dumbbell = practice, book = story,
  chest = reward, trophy = unit test, check = done, grey = locked. Nodes are roughly 72px with
  generous spacing; the path snakes but never overlaps.
- The active node gets a 3D "START" tab above it (`010/01`). A tab is a stronger cue than a ring
  because it points at the node.
- Tapping a node opens an anchored tooltip with the session name, "Lesson 1 of 5", and one CTA
  "START +10 XP" (`016/02`). It is a pre-flight card, not a modal.
- The section list is an accordion (`014/02`): Section 1 collapsed to a "COMPLETED" row with a
  REVIEW button; Section 2 expanded with a pale blue panel, "3/12" progress, a title, one
  Continue; Section 3 collapsed with "10 UNITS" and "JUMP TO SECTION 3". Completed content keeps
  an action instead of disappearing.
- The overflow menu is anchored to its rail item, not centered (`011/06`): four rows, no icons,
  no descriptions.

**What MySenpai should take.**
- Unit header plus one secondary (Guidebook). This is exactly the shape for "Chapter 2,
  Verse 4" plus "Text".
- The node state grammar, one meaning per state, no legend.
- The anchored pre-flight card for starting a session.
- Accordion sections with review preserved on completed.
- The anchored overflow menu.

**What not to copy.**
- Three navigation columns at once. Left rail with eight destinations, a right rail of promos,
  and the path in the middle all compete for the same attention. MySenpai should have one
  column and one back.
- A permanent upsell rail on the learning surface. The right rail is Super, leaderboards,
  hearts, quests, and streak, in that order, on every screen.
- `010/03` shows a padlock over "Section 3" with a "JUMP HERE?" button directly below it. The
  lock and the CTA contradict each other; **unclear** whether the lock belongs to the card or to
  the button.

---

## 7. Guidebook — `web/012-guidebook`, `web/013-guidebook-and-sections`

**Sequence.** Path with Guidebook → "Unit 1 Guidebook" key phrases (`012/02`) → grammar detail
(`012/03`).

**What works.**
- Header is a plain noun and a purpose: "Unit 1 Guidebook" / "Explore grammar tips and key
  phrases for this unit". A character sits to the left, but the content starts immediately.
- Key phrase rows are one line each: speaker icon, target text, translation underneath. The
  speaker is part of the row, not a separate mode.
- Grammar lives in pale blue panels with a small "TIP" label, a bold heading ("Expressing
  location with ~에 있다"), a short explanation, and a two-column table for word-level
  distinctions (`012/03`). The table is the right size for the content.
- The left rail and right rail persist, so the guidebook is a sibling of the path, not a
  takeover.

**What MySenpai should take.**
- The phrase row as the atom: audio, target, meaning, in that order.
- Tip panels for "why", tables for "which word".
- Guidebook as a sibling surface reachable from the chapter header.

**What not to copy.**
- Persisting both rails on a reading surface. The text column is a reasonable width, about 600px
  at 1x, but the promo rail sits at the same height as the grammar, so reading and selling share
  one scan line.
- Sentence-level translation under every phrase at small size; the target text must dominate.

---

## 8. Starting a lesson, exercise shell, reporting — `web/015`, `web/020`

**Sequence.** Path → picture multiple choice (`015/02`) → selected (`015/03`) → correct banner
(`015/04`) → report menu (`015/05`) → report reason selected (`015/06`) → meaning choice
(`015/07`) → five-in-a-row toast (`015/09`). Flow `020` is the same shell with a correction
(`020/04`).

**What works.**
- The shell is fixed for the whole session: X, help, progress, hearts across the top; Skip and
  Check across the bottom; exercise in the middle. The learner only ever relearns content, never
  chrome.
- Selection is reversible before Check. Check is disabled until something is selected.
- Options carry small keyboard badges (1, 2, 3), so the same screen works by pointer or keyboard
  (`015/07`).
- Report is a first-class action reachable from the result banner, and it opens a specific
  taxonomy rather than a free-text box: "The audio does not sound correct.", "The audio is
  missing.", "My answer should not be accepted.", "An image does not look quite right.", "One or
  more of the options is a duplicate.", "The Korean sentence is unnatural or has an error.",
  "An image is missing." (`015/05`). Submit is disabled until a reason is chosen; after
  selection it becomes a blue primary (`015/06`).
- The five-in-a-row reward is a mascot peeking over the bottom edge with a one-line bubble and
  Continue (`015/09`). It interrupts for about two seconds and does not take the screen.
- "HARD EXERCISE" is a red pill with an alert icon above the prompt, and the progress bar turns
  orange for that exercise (`016/07`). The difficulty is announced, not hidden.

**What MySenpai should take.**
- The fixed shell. For voice, the same shell with three states in the middle: reading, listening,
  grading.
- Reversible selection plus explicit commit.
- The peeking micro-toast for streaks of clean lines. It is the right size for encouragement in
  a session.
- A report taxonomy, shortened. Seven reasons is too many; four is enough: "It cut me off",
  "It heard the wrong word", "The prompt audio is wrong", "The expected answer is wrong".

**What not to copy.**
- Hearts in the same corner as progress. Two resources in one glance line, one of which is a
  failure currency.
- A seven-row radio list at roughly 13px inside a modal that covers the very exercise being
  reported (`015/05`). The scrim hides the context; MySenpai should keep the line visible.
- Skipping as a permanent, equally weighted option on every exercise. It is fine as an escape,
  but at the same visual weight as Check it reads as an alternative path through the lesson.

---

## 9. Completing a lesson, review, and finishing — `web/016`, `web/018`, `web/019`

**Sequence.** Lesson complete (`016/11`) → streak challenge (`016/12`) → league update
(`016/17`) → Super interstitial (`016/18`) → path (`016/19`). Another capture: chat exercise
(`019/01-02`) → review transition (`019/03`) → completion (`019/04`) → streak (`019/05`) →
Super (`019/06`).

**What works.**
- Completion is two stat chips and two actions. Chips have a tinted header strip with the label
  ("TOTAL XP", "ACCURACY") and the value below (14, 89%). Review Lesson is a ghost button at the
  bottom left; Continue is green at the bottom right. No paragraph, no explanation (`016/11`).
- The review transition is a single-purpose interstitial: mascot peeking, "Let's review the
  exercise you missed!", Continue (`019/03`). It sets the expectation for the next screen in one
  line.
- "Complete the chat" turns a dialogue into the exercise: one speaker has a bubble with audio
  and text, the other is an empty outline bubble, and the two candidate replies are chat-shaped
  rows (`019/01`). This is the closest thing in the library to a call-and-response drill.
- The completion stat chips are the only place where two numbers are shown side by side without
  a chart. That is the right amount of data for a session end.

**What MySenpai should take.**
- The two-number summary, recast as lines clean and lines to revisit.
- Review before continue. The secondary action is placed first on the left, which makes the
  loop "fix one thing, then move on".
- The chat-shaped dialogue drill. A recitation tutor can use the same shape: tutor line, your
  turn, two candidate replies, one audio replay.
- The single-purpose review interstitial.

**What not to copy.**
- XP. It has no meaning outside the game economy.
- The stack of screens after the exercises: completion, streak challenge, league update, Super,
  then the path. Three of those are interruptions the learner did not ask for, and each has its
  own primary.
- Gold heading text on white ("Lesson Complete!", `016/11`) is low contrast. The brand does it
  deliberately; MySenpai's gold is darker (`--lamp-gold-deep`) for text and should stay that
  way.

---

## 10. "Completing a quiz" — `web/017-completing-a-quiz`

**Sequence.** Twenty-five screens that replay the placement intro (`017/01-03`), a loading
screen (`017/04`), placement exercises (`017/05-14`), the completion and score stack
(`017/15-23`), the section recommendation (`017/24`), and account creation (`017/25`). It is a
composite capture of other flows, not a distinct quiz.

**What is uniquely useful.**
- The loading screen: mascot dancing, "LOADING" in small gold caps, and the mission statement in
  grey underneath (`017/04`). It gives the wait a reason.
- Matching pairs resolving one at a time with a check per pair (`017/13`).
- The owl flying over the path node as the transition back to the map (`017/16`). A world
  transition instead of a spinner.

**What MySenpai should take.** Loading with a reason ("Preparing your next line"), progressive
resolution for multi-part answers, and a transition that returns the learner to their place in
the text rather than a generic spinner.

**What not to copy.** Treating this folder as a template. It duplicates four other flows and
inherits their problems.

---

## 11. Letters — `web/021`, `web/022`, `web/023`

**Sequence.** "Let's learn Hangul!" (`021/01`) → grouped letter grids → sound multiple choice
(`021/03-05`) → trace (`021/06-08`) → build a syllable (`021/09-11`) → chart with mastered
cells (`021/17`) → practice hub (`023/03`).

**What works.**
- The reference chart is also the progress view. Learned letters are tinted gold on the same
  grid used to browse (`021/17`). There is no separate progress page.
- Trace gives a numbered start dot and a direction arrow on a faint guide, then replaces the
  guide with solid ink on success (`021/06`, `021/08`). The feedback row on a trace offers only
  REPORT, not "too easy", because difficulty does not apply.
- The alphabet page groups by linguistic category (Vowels, Double Vowels, Plain Consonants) with
  a one-line explanation under each heading, not by lesson order.
- The practice hub groups review by object: Mistakes, Words, Stories, each a row with an object
  illustration and a one-line promise (`023/03`).

**What MySenpai should take.**
- Chart-as-progress for script or alphabet work. If MySenpai teaches Devanagari or Telugu, this
  is the right model: browse and mastery on the same surface.
- Stroke order guidance for writing practice.
- Review grouped by object: lines, words, chapters.

**What not to copy.**
- 3D clay object icons. Marigold & Ink has no 3D and no clay.
- Gating review behind "UNLOCK" (`023/03`). Review should never be locked.

---

## 12. Legendary challenge — `web/024`, `web/025`, `web/026`

**Sequence.** Node tooltip with two CTAs, Practice +40 XP and Legendary +40 XP (`024/02`) →
black intro with a gold trophy (`024/03`) → gem paywall (`024/04`) → lesson start with the
trophy character (`024/05`) → exercise (`024/06-07`) → completion (`025/09`) → medal screen
(`025/12`, `026/05`).

**What works.**
- The mode is announced before it starts: extra-hard, one attempt, what it pays. The black
  screen with one gold object and the line "Prove you're a legend" is unambiguous (`024/03`).
- The pre-flight card on the path gives the choice between practicing the unit and taking the
  challenge, with the same reward for both (`024/02`). Practice is not devalued.
- The progress bar carries checkpoint medallions at fixed intervals (`024/05`), so a hard
  session has visible stages rather than one long fill.
- Completion grants a mode-specific medal screen with one heading and one supporting sentence:
  "You earned Legendary on this level!" (`025/12`). One ceremony, one object.

**What MySenpai should take.**
- A distinct challenge mode with a pre-flight card: what it is, how long, what it asks.
- Staged progress for longer recitations.
- One ceremony after a hard pass, not a stack.

**What not to copy.**
- Gold-on-black as a whole mode palette. In Marigold & Ink gold is the action and the flame, not a
  surface; a black screen would break the paper world.
- Gems to attempt a challenge, and "MAYBE LATER" as the only exit wording.
- "Legendary" as a rank. MySenpai's equivalent is "recited without a prompt", which is a fact,
  not a title.

---

## 13. Streak — `web/007`, `web/016`, `web/027`, `web/028`

**Sequence.** One-day streak (`007/05`) → goal picker (`007/06-07`) → streak dialog
(`028/03-04`) → lost streak (`027/02`) → recovery progress (`027/03`) → earned back (`027/04`)
→ quests update (`027/05`).

**What works.**
- One number, one object, one week row. The flame is large, the number is larger, and the seven
  dots answer "did I practise this week" without reading (`007/05`).
- The streak dialog uses a month calendar with practised days filled amber (`028/03`). The month
  is the unit; there is no heatmap and no year grid.
- The goal ladder is a single horizontal rail with milestones at 7, 14, 30, 50 and the next one
  marked (`016/14`). The same rail appears when choosing a new goal (`016/15`).
- The goal picker rows put a plain label or reward on the right ("Good", "Great", "Incredible",
  "Unstoppable" in `007/06`; "Earn 35 gems" in `016/15`) and never explain the psychology.

**What MySenpai should take.**
- Flame plus count plus week row, in that order. The flame is the object; the number is the fact.
- Month calendar for history.
- The milestone rail for a 7/14/30/50-day recitation commitment, without the gem rewards.
- The goal picker as four rows, one line each.

**What not to copy.**
- Loss framing. "You lost your 4 day streak! Earn it back with a special challenge"
  (`027/02`) and "But your streak will reset if you don't practice tomorrow. Watch out!"
  (`007/05`) are threats. A daily recitation habit is fragile enough without them.
- "RESET TO 0 DAYS" as a button. Erasing history is not a neutral choice.
- Streak Freeze, Streak Society, friend streaks, and the orange full-bleed "welcome to the
  club" screen (`016/13`).
- A missed day should not zero the flame. Show an unlit flame and the true count of days practised.

---

## 14. Hearts and Shop — `web/029`, `web/030`

**Sequence.** Path → Shop with a Super banner, Hearts, Power-Ups (`029/01`) → non-subscriber
variant with a family-plan banner (`029/02`) → subscriber variant (`030/03`).

**What works.**
- Row anatomy is identical across every item: a 48px icon, a title, a one-line description, and
  a right-aligned action. Scanning is vertical and fast.
- Disabled states are words, not just grey: "FULL" when hearts are full, "EQUIPPED" for an
  equipped power-up, "2/2 EQUIPPED" as a quantity (`029/02`, `030/02`).
- "Refill Hearts / Get full hearts so you can worry less about making mistakes in a lesson"
  states the benefit in the learner's terms, not the mechanic's.

**What MySenpai should take.**
- The item row anatomy for any settings-like list.
- Word-based disabled states. "Full" and "Equipped" are better than a greyed button with no
  explanation.

**What not to copy.**
- Hearts as a failure currency: the learner loses the ability to practise by making mistakes.
- Refills, free trials, streak freeze, family plans, and the gradient Super banner at the top of
  the shop (`029/01`). None of this belongs in a recitation device.

---

## 15. Quests — `web/031`

**Sequence.** Path → Quests (`031/02`) → monthly challenge modal (`031/03`) → monthly challenge
page (`031/04`).

**What works.**
- One daily card with a chest at the end of the progress bar, not a grid of tasks (`031/02`).
- A real empty state: "More quests unlock soon" as a muted row with a lock (`031/02`).
- The refresh time is visible ("17 HOURS"), so the reset is not a surprise.
- The monthly card states the rule and the count: "Complete 15 quests", "3/15", "15 DAYS"
  (`031/04`).

**What MySenpai should take.**
- One daily goal card. Not three.
- A real empty state with a reason.
- A visible reset time, phrased as a time of day, not a countdown pressure.

**What not to copy.**
- Monthly badges, purple challenge modals, and "START A LESSON" as an upsell CTA inside a quest
  card.

---

## 16. Practice test — `web/032`

**Sequence.** Practice page (`032/01`) → intro modal (`032/02`) → section intro (`032/03`) →
timed question (`032/04`) → section intro (`032/05`) → fill in the blank (`032/06-07`) →
section intro (`032/08`) → listening question (`032/09-10`) → complete (`032/11`).

**What works.**
- The whole product switches to a quieter shell: a white card on light grey, no mascots, no XP,
  blue as the only accent. Timer top-left, close top-right, one action bottom-right
  (`032/04`). The change of shell is the signal that this is an assessment, not a lesson.
- The section intro states the contract before it starts: "NUMBER OF QUESTIONS 15 to 18" and
  "TIME PER QUESTION 0:05", plus a segmented progress strip with the current segment
  highlighted (`032/03`).
- The listening question is one large speaker button, "REPLAYS LEFT: 2" as a visible resource,
  and a response box. Nothing else (`032/09`).
- Completion is one line and one button: "Practice complete! Keep it up!" with DONE (`032/11`).
  No score, no confetti. Quiet closure.

**What MySenpai should take.**
- The assessment shell for recitation checks: fewer controls, one timer, one action.
- The pre-section contract. Before a six-line recitation, state how many lines and how much
  time.
- Replays as a visible, countable resource. For voice this is the analogue of "hear it again".
- Quiet completion for practice that is not a milestone.

**What not to copy.**
- The brand-within-a-brand. MySenpai does not need a second product shell; it needs a quieter
  version of its own.
- The 45-minute estimate and the institutional framing.

---

## 17. Dark mode and settings — `web/038`-`web/041`

**Sequence.** Preferences light (`040/01`) → same page dark (`040/02`) → dark path (`040/03`) →
dark lesson (`040/04`) → dark leaderboard (`040/05`) → dark profile (`040/06`). Settings index
and subpages in `038`, `039`.

**What works.**
- Dark mode keeps the layout and the accent roles. Green is still learning, gold is still
  streak, blue is still account. Only surfaces change (`040/03`).
- Settings are grouped by task, not by feature: "Lesson experience" (Sound effects, Animations,
  Motivational messages, Listening exercises) then "Appearance" (Dark mode) then the current
  language (Show pronunciation) (`038/02`). The four experience toggles are exactly the comfort
  controls a voice product needs.
- Dark mode is a select with "SYSTEM DEFAULT", not a binary switch (`038/02`). Three states are
  handled by a control that expects three states.
- The settings index is a right-hand card of plain text rows plus "LOG OUT" at the bottom, and
  it persists while the subpage changes (`040/01`).

**What MySenpai should take.**
- Task-grouped settings, with the comfort toggles first: Spoken prompts, Chimes, Motion,
  Motivational lines, Listening exercises.
- System-default appearance as a three-state control.
- Persisted settings index on desktop, a plain list on mobile.
- Night mode as dimmed paper, not black-blue. Keep the ink warm.

**What not to copy.**
- A near-black blue surface that reads as a different product (`040/03`).
- Toggle-only rows for choices that have three states.

---

## 18. Profile, avatars, achievements — `web/033`-`web/037`

**Sequence.** Profile with no avatar (`033/02`) → create-avatar prompt (`033/03`) → builder
(`035/02-06`) → profile filled (`033/04`) → achievements list (`034/03`).

**What works.**
- The empty avatar is a dashed outline with a plus inside it (`033/02`). The affordance needs no
  label.
- Stats are a 2x2 grid of tiles, each with a small icon, a number, and a label: streak, total
  XP, league with rank badge, top-3 finishes (`033/04`).
- Achievements are rows: a colored rounded-square tile, a title, a one-line rule, a progress
  bar, and "1/3" on the right (`034/03`). The countable rule is always visible.
- The avatar builder is preview-left, category-tabs-plus-swatches-right, with DONE disabled
  until a change (`035/02`). One screen, no wizard.

**What MySenpai should take.**
- The dashed empty avatar.
- Stats as small tiles, four at most.
- Achievements as rows with a visible rule and count, renamed to practice facts ("Chapters
  finished", "Lines without a prompt").
- A single-screen avatar picker if avatars are needed at all.

**What not to copy.**
- Cover photos, follower counts, friend activity, LinkedIn export, and the social right rail.
- Colored gradient achievement tiles; Marigold & Ink uses flat tokens.

---

## 19. Leaderboards — `web/054`

**What works.**
- The locked state shows the ladder as ghost rows: grey circles and bars where people will be,
  a heading, an explanation ("Complete 6 more lessons to start competing"), and one CTA
  (`054/02`). The structure is shown before it is earned.
- The live list states the rule in words: "Top 15 advance to the next league", "3 days"
  (`054/03`). The user's row is the only green row.
- A side card explains the mechanic with a mascot and three sentences.

**What MySenpai should take.** The ghost-structure locked state and the rule-in-words pattern
for any feature that unlocks after practice.

**What not to copy.** Leagues, XP ranking, weekly resets, status picker, and the competitive
frame. A recitation device should not rank learners against strangers.

---

## 20. Login — `web/049`

**What works.** One narrow column, three social providers plus email, a single blue primary,
"FORGOT" inside the password field, and an X to leave (`049/02`). Wrong-provider recovery is
the best screen in the flow (`049/04`).

**What not to copy.** The provider stack as the first thing a learner sees. MySenpai's login
should be one method plus one alternative, not four.

---

## 21. Monetisation — `web/068`, `web/069`, `web/024-04`, `web/030`

**Sequence.** Path → comparison page (`068/02`) → trial reminder (`068/03`) → plan choice
(`068/05`) → checkout (`068/06-07`) → welcome (`068/08`) → tooltip (`068/09`).

**Patterns worth noting, not copying.**
- The comparison page is a full-bleed navy sky with a floating island, a two-column FREE/SUPER
  table, and the claim "You're 4.3x more likely to finish the Korean course!" (`068/02`). The
  table is legible; the claim is not defensible.
- The trial reminder is the one honest piece: "When should we remind you before your trial
  ends?" with 2 days / 3 days and the note "Easy to cancel, no penalties or fees" (`068/03`).
- The post-purchase tooltip pinned to the avatar ("Manage your Super features here") dims the
  path and points at one thing (`068/09`). As a pattern for announcing a new capability, it
  works; as an upsell, it is noise.
- "MAYBE LATER" and "NO THANKS" are styled as quiet ghosts under a large colored primary. The
  exit is deliberately low-contrast.

**What MySenpai should take.** Only the reminder-choice pattern, if a paid plan ever exists.
Nothing else. No countdowns, no "more likely" claims, no full-bleed pressure screens.

---

## Cross-cutting

### Layout grid
- Desktop is three columns: a left rail around 16% of the width, a narrow center column around
  26-30%, and a right rail around 26%. Gutters are generous; the center is deliberately narrow.
- The lesson surface drops both rails and centers a single column around 640px at 1x.
- Cards use 12-16px radii, buttons 8-12px, primary CTAs full pill. Padding is 16px in cards and
  24px at page edges.
- The whole product reads as a phone layout widened, not a desktop layout invented: the path,
  the bottom action bar, and the card sizes all keep mobile proportions.

### Typography
- One rounded geometric sans, heavy weights. Headings around 32px, exercise prompt around 24px,
  body 17px, micro labels 12px uppercase with about 0.8px tracking. Buttons 15px bold uppercase.
- Hierarchy is size and weight only. No italics, no serif, no second family.
- At the 480px capture (1:3) anything under 14px is illegible. Do not judge microcopy from these
  files.

### Color roles
- Green: learning actions, correct answers, progress.
- Blue: account and system actions, links, Guidebook, the assessment product.
- Gold and amber: streak, XP, rewards, completion headings, Legendary mode.
- Red: hearts, errors, incorrect answers.
- Purple: Super, challenges, quests.
- Five hues, each with a job. MySenpai has paper, ink, jade, gold, and vermilion. Do not import
  the fifth; most of these flows use two or three at once and the result is legible but loud.

### Illustration and icon rules
- Two illustration classes: flat character scenes with no outline and no shadow, and 3D clay
  objects (chests, trophies, flags, gems). They never mix inside one element.
- One hero illustration per screen, centered, roughly 140-220px at 1x.
- UI icons are monochrome glyphs at 20-24px. State is carried by the glyph (lock, check, star,
  speaker), not by color alone.
- No emoji anywhere. Flags are the only "image as label" and are always paired with text.

### Motion cues implied by the frames
- Progress fill between screens; card selection; feedback band sliding up from the bottom;
  mascot swapping in place; confetti specks on completion; the owl flying into the path node;
  chest opening; medal drop; trace stroke solidifying.
- Durations look short, around 150-250ms, and none block input except completion ceremonies.
- Motion explains a state change rather than decorating idle screens. Every animated moment in
  the library corresponds to a state transition.

### State coverage
Observed: loading (page dots, button dots, skeleton rows), empty (quests, avatar, locked
ladder), error (field, auth provider, wrong answer), success (banner, completion, medal),
disabled (Continue, Check, Submit, FULL, EQUIPPED), selected (pale fill plus border), partial
(matching pairs, checkpoints), locked (section, leaderboard).

Missing from the library: network failure, offline, microphone permission, long-audio failure,
cancellation, and resume-after-interruption. MySenpai has to design these from scratch.

### Copy rules
- The question is the only heading. No helper paragraph above it.
- Buttons are verbs, one to three words, uppercase: GET STARTED, CHECK, SKIP, CONTINUE, REPORT,
  EARN BACK STREAK.
- Reactions are one word plus one clause: "Nice job!", "Excellent!", "Another correct
  solution:".
- Consequences are stated plainly when they matter: "Skipping a day resets your streak."
- Numbers are exact and small: 3/12, +40 XP, 350 gems, 17 HOURS.
- Encouragement is frequent but short, and never explains the pedagogy.
- Weaknesses: unverifiable percentages, loss framing, and "Watch out!".

### Accessibility observations
- Targets are generous: path nodes around 72px, answer rows around 56px, footer buttons around
  44-50px.
- Correct and incorrect always combine icon, text, and color. A learner who cannot see green
  still gets a check and a sentence.
- Keyboard number badges on answers imply keyboard support; no focus ring is visible in any
  capture, which is a gap in the evidence, not proof it is absent.
- Disabled controls rely on low-contrast grey (Continue, Check). Acceptable for a disabled
  control, but the state is easy to miss.
- Gold text on white ("Lesson Complete!" in `016/11`) is low contrast. So is 12px grey meta text
  ("TOO EASY", "REPORT").
- Settings exposes Animations, Sound effects, Motivational messages, and Listening exercises
  (`040/01`). This is the strongest accessibility precedent in the library and should be copied
  in spirit.
- Icon-only buttons (X, help, speaker, close) have no visible labels; the DOM is not in the
  capture, so screen-reader naming cannot be verified.

### Unclear at 480px (do not over-interpret)
- `016/11` and `019/04`: the second stat chip reads like "COMMITTED" but the manifest calls it
  an accuracy score. Treat it as accuracy; the label is not legible.
- `007/03` and `007/04`: the score scale endpoints and what the bar measures are not legible.
- `001/11`: "That's 15 words in your first week!" does not match the selected 5 min/day. Either
  the copy or the selected row is stale.
- `016/12` and `028/03`: which days are practised versus frozen is not distinguishable at this
  size.
- `014/02`: section subtitles are present but below legibility.
- `013/03`: the grammar table rows are below legibility.
- Any 12px uppercase label, and any progress numerator inside a quest bar, is approximate at
  best.
- `010/03`: the padlock and the "JUMP HERE?" button contradict each other; the intended state is
  unclear.

### What the library does not contain
No voice input, no listening state, no speaking feedback, no interruption handling, no
microphone permission, no partial-credit grading, and no "we heard nothing" state. Those are
the exact places where MySenpai cannot copy Duolingo, and where its own design work starts.
