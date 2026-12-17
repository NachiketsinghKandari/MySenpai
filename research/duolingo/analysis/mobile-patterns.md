# Duolingo mobile library — design observations

> Flow references below point at the full Duolingo library on `research/duolingo-asset`.
> This branch carries only the required subset; see `../REQUIRED.md` for the mobile-to-desktop map.

Companion to `duolingo-patterns.md`. That document covers the web captures and the cross-cutting
system; this one covers only what the phone captures add or change. Assumes the web document's
layout, type, and color findings unless stated otherwise.

Source: `research/duolingo/mobile/`, 109 flows, 657 placements, 480x1034 WebP captures. The
captures include the real status bar and home indicator, so safe-area behavior is visible. Type
sizes are described relatively, not in points. Anything unreadable is marked **unclear**.

No flow in this library shows a system dark mode. Every dark surface is mode-specific: the Max
roleplay (black/cyan), Legendary (black/gold), video call (purple), widgets. The web flow `040`
remains the only evidence for a general dark theme.

---

## 1. What the phone changes

- Navigation moves to a six-icon bottom tab bar. The bar is icon-only, the active tab gets a pale
  pill behind it, and one slot changes between shop and video across captures.
- Primary actions are fixed to the bottom of the screen, inside the safe area, full width with
  16px side margins. Content scrolls behind them and must be padded so the last row is reachable.
- Mid-screen content is sparse. Question screens put the prompt in the top third and leave the
  middle empty, because the answer controls and the commit button are both in the bottom half.
- The back arrow and the X mean different things and are used consistently: back = one step back
  inside a flow, X = abandon the flow or the lesson.
- Feedback became a bottom sheet on mobile, not a band. It covers roughly the lower third (correct)
  to lower half (incorrect with explanation), and the exercise above stays partly visible.

---

## 2. Onboarding — `mobile/001-onboarding` (20 screens)

**Sequence.** Splash (`01`) → welcome (`02`) → hello (`03`) → "Just 7 quick questions" (`04`) →
language list (`05-06`) → course building (`07`) → proficiency (`08`) → reasons multi-select
(`09-10`) → routine beat (`11`) → daily goal (`12`) → words estimate (`13`) → notification ask
(`14`) → widget ask (`15`) → 3-month benefits (`16`) → plan choice (`17-18`) → start choice (`19`)
→ score recommendation (`20`).

**What the phone adds.**
- Three conversational beats with no input at all: "Hi there! I'm Duo!" (`03`), "Just 7 quick
  questions before we start your first lesson!" (`04`), "Let's set up a learning routine!" (`11`).
  Each is a mascot, a bubble, and CONTINUE. The web flow compressed these; the phone uses them as
  pacing. `04` sets the length expectation before the first question, which the web never does.
- The splash (`01`) is pure brand: owl face on green, wordmark at the bottom. No spinner, no
  progress, and no header below the status bar.
- The progress bar shares the top row with the back arrow: back at the left edge, then a thin
  rounded track that fills toward the right edge. No percentage, no step count. The bar advances in
  visible steps, and it is the only orientation cue.
- The language picker is a single vertical list grouped under a collapsible "For English speakers"
  header (`05`). Rows are 84px cards with a flag and a name; selection turns the label blue and the
  border blue (`06`). Continue is a fixed footer with a hairline above it, disabled until a
  selection.
- The reasons screen is multi-select, with a square checkbox at the right of each row (`09`). The
  mascot's bubble reacts after selection ("Let's prepare you for conversations!", `10`) while the
  chosen rows stay visible. CTA label changes with the question: "I'M COMMITTED" on the goal
  screen (`12`).
- The notification ask uses a mocked OS dialog rendered in-page: greyed, non-interactive, with the
  real "Allow" highlighted in blue and an upward arrow under it (`14`). The real button is
  "REMIND ME TO PRACTICE". The contacts ask in `003/11` uses the identical treatment.
- The widget ask shows a schematic phone with the actual widget (`15`), then "ADD WIDGET" /
  "NOT NOW". This surface does not exist on web.
- Plan choice is embedded in onboarding as two stacked cards, with a blue "RECOMMENDED" badge on
  Super Duolingo and "Learn for free / Core learning features, with ads" as the alternative
  (`17`). Continue stays disabled until one is chosen; choosing free produces "Awesome! You can
  upgrade anytime." (`18`).
- The start choice puts a "RECOMMENDED" badge on "Find my level" (`19`), and the result is phrased
  as a score: "Since you know a few words, let's start at Score 10!" (`20`).

**What MySenpai should take.**
- The length promise: "Seven quick questions" before the first lesson. A voice onboarding should
  say how many answers it needs, then keep the promise.
- The no-input beat screen. One sentence from the tutor, one commit, no other content. It is the
  cheapest way to make a voice device feel paced rather than form-like.
- The permission mock. Show the OS dialog shape with the correct button highlighted, then ask with
  a plain-language primary. For the mic: "I'll listen while you recite. Allow microphone" with a
  Type alternative.
- The fixed footer with a hairline. It gives a stable thumb target while the list scrolls under it.
- The CTA that changes with the commitment ("I'M COMMITTED" rather than CONTINUE).

**What not to copy.**
- The recommended badge on the paid plan. It turns a neutral question into a nudge, and the free
  plan is deliberately styled as the lesser choice.
- The "7 million people" social proof on the course-building screen (`07`). It is filler at the
  exact moment the learner is waiting.
- "Learn for free. Forever." (`02`) is a promise the monetisation flows contradict.
- The 20-screen length. MySenpai's onboarding should be shorter than the web version, not longer.

---

## 3. Choosing a learning goal — `mobile/002-choosing-a-learning-goal` (9 screens)

**Sequence.** Lesson summary (`01`) → habit beat (`02`) → streak illustration (`03`) → week row
(`04`) → streak goal list (`05-06`) → widget ask (`07`) → promo (`08`) → profile ask (`09`).

The name is misleading: this flow starts after the first lesson and is the habit-setting funnel,
not a goal picker.

**What the phone adds.**
- The first completion is three chips, not two: TOTAL XP 23, GREAT 93%, SPEEDY 2:49 (`01`). The
  third chip is time, and the verdict is an adjective ("Learning legend!"). The CTA is "CLAIM XP"
  in blue, a separate tap from completion.
- The streak introduction is split into two beats: question + illustration (`03`), then the same
  screen with the week row and "I'M COMMITTED" (`04`). The week starts on Monday and the first day
  is already checked.
- Goal options are 3 / 5 / 7 days with "Earn 30 / 500 / 700 gems" on the right (`05`). Selecting
  one changes the bubble to "You'll be 5x more likely to complete the course!" (`06`). The web
  version says 2x; another flow says 4.3x. The number is not stable.
- The widget ask returns with a different frame: "Add the widget to unlock new Duos each day this
  week!" and a widget whose illustration changes daily (`07`). The reward is gated on installing
  the widget.
- The profile ask shifts from neutral to fear: "Don't lose your progress! Let's create a profile."
  (`09`), against the web's "Time to create a profile!".

**What MySenpai should take.**
- The two-beat streak introduction. Show the object first, then the week, then ask for commitment.
- The commitment button label. "I'M COMMITTED" is stronger than "Continue" for a daily practice
  promise.
- The three-chip completion shape, cut to two for MySenpai (lines clean, lines to revisit).

**What not to copy.**
- The unstable multiplier. Any "Nx more likely" claim is unverifiable and changes between screens.
- Gating widget content on installation, and the fear-based profile prompt.
- CLAIM XP as a second confirmation after a lesson the learner already finished.

---

## 4. Profile creation — `mobile/003-creating-a-profile`, `004-completing-a-profile`

**Sequence.** Profile prompt (`003/01`) → age (`02-03`) → name (`04-05`) → email (`06-08`) →
password (`09-10`) → contacts (`11-13`) → contacts loading (`14`) → success (`15`) → path (`16`).
Completing a profile: incomplete banner (`004/01`) → username (`02`) → taken error (`03`) → valid
(`04`) → success (`05`).

**What the phone adds.**
- The first step uses X, later steps use a back arrow; either sits beside the progress bar, and the
  bar carries no title. The screen title is the question: "How old are you?", "What is your name?",
  "Create a password". Later questions use the name just entered: "What is your email address, Max
  Smyth?" (`003/06`).
- The primary button is not always pinned. On the name screen NEXT sits directly under the fields
  because three social sign-in buttons occupy the bottom (`003/04`). On age, email, and password,
  NEXT is pinned to the bottom, above the terms line where one is present. The rule is: the primary
  is adjacent to the fields unless a persistent alternative block owns the footer.
- The invalid email state is the best inline validation in either library: red ring icon inside the
  field at the right edge, "Invalid email address" under the field, then a "Suggested email" label
  and a tappable corrected address (`003/07`). The learner can fix it with one tap.
- The username error is a floating red toast anchored over the field ("Username already taken",
  `004/03`), plus a red field and a list of three "SUGGESTED USERNAMES" rows. CONTINUE stays
  disabled; SKIP is a quiet text button below.
- Contact sync uses the same mocked-OS priming as notifications, then a selection list with square
  checkboxes and a footer that counts: "ADD 2 FRIENDS" (`003/13`).
- Success is a full screen with the mascot and a personalized line: "Welcome, Max Smyth! Your
  profile has been successfully created." (`003/15`).

**What MySenpai should take.**
- Questions as titles, and the name used once in a later question. It makes a form feel like an
  interview.
- The email suggestion pattern. For voice, the analogue is a corrected transcript the learner can
  accept with one tap before it is graded.
- Bottom CTA adjacent to fields when there is no competing block. It shortens thumb travel.
- The counted CTA ("ADD 2 FRIENDS").

**What not to copy.**
- Contact upload during onboarding. It is the highest-trust ask at the lowest-trust moment.
- The username toast overlapping the explanatory paragraph. It covers the text explaining what a
  username is. Use an inline message under the field instead.
- The social sign-in stack before the learner has seen the product.

---

## 5. Home — `mobile/005-home` (9 screens)

**Sequence.** Path (`01`) → streak-freeze sheet (`02`) → friend-advance sheet (`03`) → mid-path
(`04`) → unit variant (`05`) → green node set (`06`) → locked path with shortcut (`07`) → section
end banner (`08`) → next-section panel (`09`).

**What the phone adds.**
- A four-item stat strip at the very top, no labels: course flag + score, flame + streak, gem +
  balance, lightning + energy. Each is a 24px icon with a number. The energy detail appears as a
  panel expanded in place under the header, with a bar and "∞" (`029/03`), rather than as a modal.
- The unit header is a rounded card inset from the screen edges, not a full-width bar. It carries
  "SECTION 2, UNIT 1", the unit title on two lines, and a guidebook icon button at the right.
  Header color changes per unit (blue, magenta, red, green, purple).
- The path now carries activity types, not just lessons: star (lesson), microphone (speaking),
  video camera (video call), headphones (listening), open book (story), game controller (game),
  chat bubbles (roleplay), chest, and a numbered checkpoint badge. This is the biggest content
  difference from web: audio and speaking practice are visible on the path, not buried in a
  practice hub.
- The current node has segmented arcs around it (`005/04`, `013/13`), not the web's "START" tab.
  Completed nodes show 1-3 small stars underneath (for example 2 of 3 after a video call,
  `017/13`).
- A floating circular "jump to current" button sits at the bottom right when the path is scrolled
  (`005/05`, `018/19`). In `017/13` and `018/19` the tab bar is absent while the button remains; in
  `005/05` both are visible, so hide-on-scroll is **unclear**.
- Bottom sheets: rounded top corners, a centered grabber, scrim over the path, 55-75% height, one
  big illustration, a headline with an inline colored keyword, one primary, one ghost, and a
  currency chip at the top right (`005/02`, `005/03`).
- A seasonal sticker ("2025" owl) is pinned over the path at the bottom left (`005/04`). In
  `005/09` it overlaps the CONTINUE button, which is either a capture state or a real collision.

**What MySenpai should take.**
- The four-stat strip, reduced. For MySenpai: flame/streak, lines today, chapter, and one more. No
  labels at the top, but each must be labeled on first tap.
- The inset unit header card with one secondary icon. It is calmer than a full-bleed bar and leaves
  room for the status bar.
- Node types for session kinds. A recitation path can show listen, recite, recall, and review as
  different discs, so the learner knows what kind of work is next before tapping.
- Stars under a completed node as a compact quality summary. MySenpai's equivalent is 1-3 marks
  for clean lines; keep it factual, not a rating of the learner.
- The floating return-to-current button. On a long chapter list it is the only navigation aid
  needed.

**What not to copy.**
- The streak-freeze sheet ("You protected your 5 day streak with a Streak Freeze!" with REFILL 425
  and NO THANKS, `005/02`). It monetises a near-miss.
- The friend-advance sheet on home (`005/03`). Home should not be interrupted by someone else's
  league result.
- Six icon-only tabs. Three is the maximum for a calm product; the shop and social tabs do not
  belong.

---

## 6. Sections, section detail, guidebook, skipping — `006`-`010`

**Sequence.** Section list (`006/02-03`) → section detail (`008/02`) → CEFR accordion (`008/03`) →
grammar accordion (`008/04`) → guidebook hero (`009/02`) → guidebook scrolled (`009/03`) → tip
(`009/04`) → skip test intro (`010/02`).

**What the phone adds.**
- Sections are cards, not rows. Each card has a header row ("Section 1" + flag/level chip
  "5 to 9"), a progress bar, and a speech bubble with a sample sentence at that level ("Je
  commence en français."), plus an owl cropped by the card edge (`006/02`). Section 3 adds an
  inline "JUMP HERE" link instead of a button.
- Section detail opens with a full-bleed blue hero: back arrow inside the hero, "Section 1", "5 to
  9 • CEFR A1", and the owl cropped at the right edge (`008/02`). The body below is white and
  scrolls: explanation, a sample sentence with audio and dotted underlines, then accordions.
- Grammar is an accordion inside the page, not a separate screen. Expanding "Gender" reveals prose,
  a two-column masculine/feminine table with blue target words, and example sentences with inline
  audio and underlined inflections (`008/04`).
- The guidebook is a full-screen sheet with an X, not a page. When the hero scrolls away, a white
  bar with X and "SECTION 2, UNIT 1" remains at the top (`009/03`).
- Key phrases are speech bubbles with a tail on the left, an audio button, the target with dotted
  underlines under each word, and the translation in grey (`009/03`).
- The TIP block is a full-bleed pale blue band, with the taught word highlighted in blue inside the
  prose and an illustration card at the end (`009/04`).
- Skipping a unit is a full-screen decision: "Pass this test to jump ahead to Unit 2!" with a
  checkpoint disc and mascot, LET'S GO / NOT NOW (`010/02`).

**What MySenpai should take.**
- Section cards with a sample line at that level. A quote is a better level description than a
  label.
- The collapsing guidebook header. It gives the content the full screen while keeping the exit and
  context one glance away.
- Bubble-shaped phrase rows with word-level underlines. The tail makes it read as speech, which is
  right for a recitation text.
- Full-bleed tip bands instead of bordered cards. It separates "reference" from "teaching" without
  adding another container.
- The skip test as a full-screen decision with one primary and one quiet exit.

**What not to copy.**
- The CEFR level chip and flag badge assume a standardized curriculum; a chapter/verse label is
  enough for MySenpai.
- The "JUMP HERE" link on a locked section (`006/02`, `010/01`). A lock and a jump action on the
  same card are contradictory. The phone repeats the web's ambiguity.

---

## 7. Starting a lesson — `mobile/011-starting-a-lesson` (33 screens)

This is the most important flow in the library for MySenpai: it contains the exercise shell, the
feedback sheets, the listening exercise, the speaking exercise, the word-tooltip, and the
flashcard-with-mic.

**Sequence.** Path popover (`02`) → image multiple choice (`03-05`) → fill in the blank (`06-09`)
→ listening with phoneme tiles (`10-12`) → translation with word tooltip (`13-16`) → speaking
"Respond to Lily" (`17-20`) → matching pairs (`21-24`) → flashcard with mic (`25-29`) → word
summary (`30`) → hard mode (`31`) → perfect overlay (`33`).

**What the phone adds.**
- The lesson header is X, the progress bar, and the energy pill. There is no help icon and no
  lesson counter. The X is large, the progress bar starts right of it, and the stat pill is at the
  far right. The combo label ("COMBO x2", "3 IN A ROW") floats in gold above the bar and adds a
  second progress-like signal (`011/08`, `011/12`).
- The pre-flight popover is anchored to the active node: title, "Lesson 4 of 6", and one CTA
  "START +25 XP" (`011/02`). Same pattern as web, but the popover is a large card that covers the
  path.
- Question layout: prompt ~22-24px bold in the top third, the exercise in the middle, and a
  full-width CHECK pinned at the bottom. CHECK is grey until an answer exists, green after.
- Image options are a 2x2 grid of tall cards with the illustration on top and the English label
  below. Selected = pale blue fill, blue border, blue label (`011/04`). The cards are large enough
  that only four fit, which is a good constraint.
- The feedback sheet is compact and verdict-first: check circle + "Amazing!" + share/report icons;
  optional "Meaning:" + translation; an outlined "EXPLAIN MY ANSWER" button with an iridescent
  border; then CONTINUE (`011/08`). It covers the lower third and the selected answer stays visible
  above.
- Incorrect feedback uses the same sheet in red with "Correct Answer:", the full corrected
  sentence with the changed word underlined, "Meaning:", "EXPLAIN MY MISTAKE", and a red "GOT IT"
  (`011/09`). Note the verdict-specific CTA label.
- Fill in the blank: the sentence has dotted underlines under every word; the blank is a plain
  underline; the word bank is a row of chips. Selecting a chip moves the word into the blank and
  leaves an empty grey placeholder in the bank (`011/07`), so the layout never reflows.
- Tapping an underlined word opens a small popover anchored under the word with 2-3 definitions,
  separated by hairlines (`011/14`). It is an inline dictionary, not a hint.
- Listening: a huge blue speaker tile (~155px square), four phoneme tiles, and "CAN'T LISTEN NOW"
  as a text button above CHECK (`011/10`). There is no replay counter visible.
- Speaking "Respond to Lily": the first state has no answer controls at all, only the character, her
  bubble, and "CAN'T SPEAK NOW" (`011/17`). The next state shows two candidate replies with small
  mic icons (`011/18`). Selecting one auto-highlights it and the other dims (`011/19`); no CHECK
  button appears in this exercise. The progress bar turns orange for speaking.
- Matching: 5x2 tiles, ~88px tall. A matched pair becomes a blank disabled tile (`011/23`), losing
  the words. A mismatch turns both wrong tiles pale red with red text and opens "Oops, that's not
  correct / Give it another try." with a red CONTINUE (`011/24`).
- Flashcards: "Translate the words", a stacked card with the English word, a square blue mic
  button, and "CAN'T SPEAK NOW" (`011/25`). Tapping the mic turns the button into an animated
  waveform (`011/26`). Success turns the card green with the target word (`011/27`); failure turns
  it pink/red (`011/29`). The mic area becomes a grey pill with dots while it advances. No text says
  what was heard or why it failed.
- After the flashcards, a green list of the four words and "You got 4 correct!" (`011/30`) — a
  batch result rather than four separate feedback sheets.
- "PERFECT" is a full-screen sticker overlay with rays and confetti (`011/33`); "You're ready for
  hard mode! Let's goooo!" is a one-line interstitial with a character (`011/31`).

**What MySenpai should take.**
- The shell proportions: prompt top, work middle, commit bottom. The eye only moves vertically.
- The fill-in-the-blank layout stability: a selected chip is replaced in place, never reflowed.
- The inline dictionary popover. For a recitation app, tapping a word should give meaning and
  audio in place, not navigate away.
- The feedback sheet order: verdict, expected answer, meaning, explain, continue. This is the
  clearest correction anatomy in either library.
- The batch result for a set of words/flashcards. It is a quiet summary between the exercise and
  the lesson summary.
- The "CAN'T LISTEN NOW" / "CAN'T SPEAK NOW" escapes. They are more honest than hiding the
  fallback in settings.

**What not to copy.**
- The combo counter above the progress bar. It competes with progress and turns a lesson into a
  streak game.
- "GOT IT" vs "CONTINUE" vs red CONTINUE for different wrong-answer types. The label changes with
  no rule the learner can see.
- Matched tiles becoming blank. The learner loses the pair mapping; keep the words visible with a
  check.
- The speaking exercise with no visible mic and no commit step (`011/17-19`). It is unusable for a
  voice-first product; the learner cannot tell whether the app is listening, what it heard, or when
  it will grade.
- The flashcard's color-only result (`011/27-29`). A red card with the target word and no
  explanation is not feedback.
- "PERFECT" overlay and confetti. The session is the ceremony; one stamp is enough.

---

## 8. First lesson completion and the speaking loop — `mobile/012` (28 screens)

**Sequence.** Score announcement (`01`) → "Repeat after Falstaff" (`02-04`) → typed translation
(`05-07`) → speaking again (`08`) → skip-speaking sheet (`09`) → fill in the blank (`10-12`) →
sentence completion (`13-15`) → translation (`16-18`) → "Way to go!" beat (`19`) → listening
(`20-22`) → fill in the blank (`23-24`) → listening (`25-26`) → "Lesson complete!" (`27`) →
summary (`28`).

**What the phone adds.**
- "Repeat after Falstaff" is a clean repeat-after-me loop: the character, a speech bubble with the
  target and audio, a square mic button, and "CAN'T SPEAK NOW" (`012/02`).
- The recording state is understated: the mic button becomes a waveform and the target sentence
  turns from dark grey to blue (`012/03`). There is no timer, no level meter, no cancel, and no
  label saying "Listening". Those two cues are the entire state.
- Success: the character's expression changes to smiling, the feedback sheet says "Amazing!" and
  gives "Meaning:" plus the translation (`012/04`). It does not show what was recognized or score
  the pronunciation. For repeat-after, it simply accepts and moves on.
- The accent correction is the most useful screen in the flow: a typed "le the" is accepted (green
  answer box) but the sheet says "Pay attention to the accents" and shows "le thé" with the accent
  marked (`012/07`). This is a pass-with-correction state, green rather than red.
- "CAN'T SPEAK NOW" opens an amber sheet: "We'll skip speaking for 15 minutes." with a gold
  CONTINUE (`012/09`). It is a timed quiet mode, not a permanent disable, and it uses warning
  color rather than error color.
- Listening uses the large speaker plus a smaller turtle "slow" button (`012/20`). "CAN'T LISTEN
  NOW" sits above CHECK. The learner assembles the heard sentence from chips.
- A mid-lesson "Way to go!" full-screen beat with the owl and square confetti (`012/19`). There is
  no CTA visible, so it reads as a timed beat rather than a decision.
- Completion: a full-bleed illustration with speed lines and "Lesson complete!" in gold, no CTA
  (`012/27`), then the summary with three chips and CLAIM XP (`012/28`).

**What MySenpai should take.**
- The repeat-after loop as the core recitation unit: model line, one mic, one verdict, next.
- The pass-with-correction state. "Close, one sound to fix" should be green or gold, never red.
  This is exactly the partial-credit state MySenpai needs for recitation.
- The timed quiet mode. "We'll skip speaking for 15 minutes" is a better fallback than a permanent
  toggle, as long as the copy is neutral and the timer is visible.
- The slow-play control. A recitation tutor needs "slower" as a first-class audio button.
- The mid-session beat. One sentence of encouragement every few lines, no decision required.

**What not to copy.**
- The invisible listening state. If the only cue is a waveform and a text-color shift, a learner
  who looks away misses it. MySenpai needs an explicit listening label, a level or pulse, and a
  stop control.
- Accepting a repeat with no comparison. If the learner says the wrong sentence and the app smiles,
  trust breaks. At minimum, show what was heard.
- The 15-minute skip is global, not per exercise; the sheet does not say what happens to the
  current speaking item. Clarify in MySenpai.
- CLAIM XP after completion. The reward should not require a second tap.

---

## 9. Video call lesson — `mobile/017` (13 screens)

**Sequence.** Path (`01-02`) → outgoing call (`03`) → in-call (`04`) → recording/send (`05`) →
goal reached (`06`) → "How was the call?" (`07-08`) → summary (`09`) → review (`10-12`) → path
(`13`).

**What the phone adds.**
- The outgoing call is a full-bleed purple gradient with the character's avatar in a ring of
  pulsing arcs, "Calling Lily...", and one red hang-up circle at the bottom (`03`). It is a phone
  call metaphor, not a lesson.
- In-call is a scene, not a form: full-bleed illustrated background, the character large and
  centered, a dark circular X at the top left, a black goal pill "0/20" at the top right, a
  subtitle bubble under the character's chin, and a dark bottom panel (`04`).
- Push-to-talk is explicit: "TAP TO SPEAK" with a mic glyph; while recording it becomes "TAP TO
  SEND" with a waveform glyph (`05`). The learner controls the start and end of the turn. While
  the character speaks, the button is greyed and reads "TAP TO SPEAK" again (`06`). Turn-taking is
  enforced by disabling, not by copy.
- "CC" is a small toggle at the right of the talk button (`04`). Captions can be turned off.
- "GOAL REACHED!" is a gold sticker over the scene, and the counter goes past its target (25/20,
  `06`). The call continues after the goal.
- The exit interview is three rows: "Too easy", "Just right", "Too hard", with CONTINUE disabled
  until one is chosen (`07-08`). It applies the placement-calibration idea to a free conversation.
- Review is a dark chat transcript: "KEY TAKEAWAY" with an icon, then tutor bubbles with audio,
  learner bubbles, and an inline "Great ✓" strip inside the learner's bubble that expands to one
  sentence ("You used déteste correctly to express dislike.") (`11`).
- Summary is three chips: TOTAL XP 25, TIME 0:59, WORDS USED 19 (`09`). "Words used" is a volume
  metric, not accuracy.
- The path tooltip for the call is "Video Call: Lily" with a MAX badge and "REVIEW +20 XP"; the
  completed node shows two of three stars (`13`).

**What MySenpai should take.**
- The call metaphor for a live tutoring session: connecting screen, then a full-screen presence,
  then a review. It maps directly to a voice tutor that is "present" rather than a page.
- Push-to-talk with two states and a disabled state while the tutor speaks. This is the single best
  turn-taking pattern in the library.
- The captions toggle. A recitation device in a noisy room needs captions and a way to turn them
  off.
- The post-call calibration rows. "Too easy / Just right / Too hard" is the right question after a
  session, not a rating of the app.
- The transcript with per-turn verdict strips and one-line explanations. It is the best session
  report model in either library.
- The review title "Review your conversation" and the key takeaway at the top.

**What not to copy.**
- "WORDS USED" as a success metric. More words is not better recitation.
- The goal counter that rewards going past the target (25/20). The session should end when the
  material is done.
- The purple/black theme as a mode. MySenpai can dim the paper for a call, but the brand should
  stay paper.
- The MAX badge and the paid framing around the call.

---

## 10. Roleplay — `mobile/018` (19 screens)

**Sequence.** Path (`01-02`) → dark loading (`03`) → instruction (`04`) → context card (`05`) →
conversation (`06`) → recording (`07`) → transcribed reply (`08`) → dialogue (`09-11`) → keyboard
with suggestions (`12-13`) → sent reply (`14`) → completion (`15`) → review (`16-17`) → results
(`18`) → path (`19`).

**What the phone adds.**
- This is a Max-branded mode: black/cyan loading ("Synthesizing data. Yum!"), a black instruction
  screen with the duolingo MAX wordmark, and "Use more words to earn up to 40 XP and 3 stars!"
  (`04`).
- The context card is a bottom card over the scene: "Dine at a restaurant / You are dining at a
  restaurant in Nice, France. Lily approaches your table to share the special of the day." with
  CONTINUE (`05`). The scenario is explained once, in plain language.
- The conversation is a light scene with the character centered, the tutor's line in a bubble at
  the top with audio and a "TRANSLATE" link, and a chat composer at the bottom: "Respond in
  French..." with a blue mic button inside the field (`06`).
- Tapping the mic turns the field into a live waveform; the button becomes a stop square (`07`).
  When speech ends, the transcript appears in the field ("Oui s'il vous plaît") with a blue send
  arrow (`08`). The learner can edit before sending. This is the transcribe-then-commit pattern.
- Tapping "TRANSLATE" expands the tutor bubble inline with "Translation: Would you like something
  to drink?" and pushes the content down (`12`). The character dims behind the composer when the
  keyboard opens.
- With the keyboard up, a horizontally scrolling strip of suggested chunks sits between the field
  and the keyboard: "I want / Je veux", "a glass / un verre", "a sandwich / un sandwich" (`12`).
  Each chip gives the English gloss above the target. This is the best production scaffold in the
  library.
- The completion card is contextual: "Well done ordering in French! You've made a great choice with
  the coq au vin and pain au chocolat." (`15`). It references what the learner actually said.
- Review: "Review your Roleplay feedback" with a KEY TAKEAWAY card, a grammar rule, and a syntax
  strip ("de l' + [uncountable noun] / de l'eau"), then the transcript. Each learner turn has a
  verdict strip ("Great ✓" green, "Revision ✓" teal), the corrected sentence, a one-line
  explanation with the fixed token bolded, and thumbs up/down (`16-17`).
- Results are stars (2 of 3 filled), "NEW RECORD", "WORDS USED 13", "XP EARNED 30" (`18`). Stars
  are earned by using more words, not by accuracy.

**What MySenpai should take.**
- The composer with an embedded mic and a review-before-send step. For free-response recitation,
  this avoids grading an ASR error the learner never intended.
- The inline translation toggle. It is a comprehension fallback that does not leave the scene.
- The suggested-chunk strip above the keyboard. For recitation, the analogue is a strip of the
  next words or the verse's key phrases, available while composing.
- The contextual completion line. "You recited the first two lines without a prompt" is a better
  close than a generic "Well done".
- The per-turn verdict strip and one-line explanation in the transcript. This is the report format
  to copy.
- The scenario context card. A recitation session should state what it is and why in one card.

**What not to copy.**
- Stars for word volume. It rewards talking more, not reciting better.
- The black/cyan Max theme and the paid gate. The explanation and the conversation feedback should
  never be premium.
- The "synthesizing data" loading joke. It is charming once; a voice device should say what it is
  preparing.
- The character dimming behind the keyboard is fine; the tutor bubble being pushed off-screen is
  not. Keep the prompt visible when composing.

---

## 11. Explain my answer and feedback — `mobile/024`, `mobile/025`

**Sequence.** Correct sheet with "EXPLAIN MY ANSWER" (`024/01`) → Max paywall (`024/02`) →
explanation card (`024/03`). Feedback: explanation card (`025/01`) → "Share feedback" sheet
(`025/02`) → selected row (`025/03`) → back to explanation (`025/04`).

**What the phone adds.**
- "Explain my answer" is a Max feature. Tapping it opens a full-screen paywall first: black,
  purple glow, "Unlock deeper learning with Explain My Answer", UPGRADE TO MAX / NO THANKS
  (`024/02`). The explanation exists, but the learner has to pay to see why they were wrong.
- The explanation card itself is strong: a black header with the sentence and the corrected word in
  a teal outlined chip, a "Replaced" row ("son → petit") with the old word struck through, a
  two-sentence reason ("The sentence compares sizes, so petit (small) fits here. Son means his/her,
  which doesn't describe size."), then two examples with the target bolded (`024/03`). CTA
  "CONTINUE LESSON".
- The feedback sheet is a near-full-height bottom sheet with seven rows: "My answer is correct",
  "My mistake was not explained", "The explanation is wrong", "The explanation is not helpful",
  "The explanation is contradictory", "The examples are wrong", "Other issue" (`025/02`). Submit is
  disabled until a row is chosen; the chosen row turns pale blue with blue text (`025/03`); NO
  THANKS is a text button below.

**What MySenpai should take.**
- The explanation anatomy: replaced token, one reason, two examples. Always available, never
  paywalled.
- The "Replaced" row. For recitation, "you said X / expected Y" is the same shape.
- The feedback sheet structure: specific reasons, one selection, submit disabled until chosen, a
  quiet exit.

**What not to copy.**
- The paywall between an error and its explanation. This is the single worst pattern in the
  library for a tutor.
- Seven reasons. Four is enough: "It misheard me", "The correction is wrong", "The explanation is
  unclear", "Something else".
- The sheet covering the explanation it is asking about. Keep the explanation visible above the
  sheet.

---

## 12. Completion stacks and rapid review — `mobile/013`, `mobile/014`

**Sequence (013).** Perfect overlay (`01`) → summary (`02`) → score unlock (`03`) → +50 gems chest
(`04`) → streak (`05`) → milestone (`06`) → 7-day goal (`07`) → widget unlock (`08`) → friend
streak (`09`) → friends quest (`10`) → daily quests (`11`) → league (`12`) → path (`13`).

**What the phone adds.**
- The post-lesson run is longer than web: 11 screens after the summary, each with one CTA. Score
  unlock, gem chest, streak, milestone, motivation, widget, friend streak, quests, league. The
  learner makes 11 commits to get back to the path.
- The summary itself is now three chips plus CLAIM XP (`013/02`), with a verdict adjective and a
  comparison ("Flawless / 0 mistakes. You're like a pristine, freshwater pearl.").
- Rapid review (`014`) uses a different header: X, a milestone track with 5 / 10 / 20 labels and a
  purple position dot, and a purple clock chip counting down ("1:45") (`014/03`). The intro states
  the time in a bubble: "You have 1 min 45 sec. Ready, set, go!" (`014/03`).
- Rapid review completion is stars, not accuracy: "You earned 20 XP and another star! Can you keep
  going for the next one?" (`014/06`).

**What MySenpai should take.**
- The milestone track with labeled stops. It is better than an unlabeled bar for a fixed-length
  recitation: show 1 / 6, 3 / 6, 6 / 6.
- The stated time before a timed challenge. One sentence, one number.
- The stars-under-a-node summary at the end, if a compact quality mark is needed.

**What not to copy.**
- The 11-screen reward carousel. This is the clearest mobile anti-pattern in the library. One
  completion screen, one primary, one optional review.
- The random similes ("pristine, freshwater pearl"). They add nothing and age badly.
- Stars for timed completion in a recitation context. Speed is not the goal; clarity is.
- "CLAIM XP" as a gate between the lesson and the summary.

---

## 13. Legendary — `mobile/020`

**Sequence.** Path (`01`) → node card with REVIEW and LEGENDARY (`02`) → black intro (`03`) →
lesson intro (`04`) → exercise (`05-06`) → checkpoint (`07`) → summary (`08`) → gold completion
(`09`) → path (`10`).

**What the phone adds.**
- The node card is a large green panel anchored to the path, with the unit title, "Prove your
  proficiency with Legendary", a white "REVIEW +5 XP" and a gold "LEGENDARY +40 XP" (`02`). Two
  primaries, with the challenge visually dominant.
- The intro is full-screen black with a gold trophy, "Review this level by completing a Legendary
  challenge!", a full-width gold "START +40 XP", and "MAYBE LATER" (`03`). The phone makes the gold
  fill almost the entire width.
- The completion is a black screen with a gold medal above the owl and "Congrats! You earned
  Legendary on this level", with a gold "GOT IT!" (`09`). No stats, no path preview.
- Mid-lesson checkpoint (`07`) is an XP reward with the mascot holding a trophy, continuing the
  same gold language.

**What MySenpai should take.**
- The challenge card with two clear paths: review the material or attempt the hard pass.
- The one-object ceremony. A single mark, one sentence, one button. It is the right amount for a
  hard recitation pass.

**What not to copy.**
- Gold-on-black as a whole mode. In Marigold & Ink, gold is the action and the flame, not a surface.
- "GOT IT!" as the only response to an achievement. It is flat.
- Two primaries on the node card. MySenpai should have one primary (attempt) and one text link
  (review).

---

## 14. Streak — `mobile/026`, `mobile/027`

**Sequence.** Streak header and calendar (`027/01`) → stats (`03`) → calendar with run pills
(`04`) → tooltip (`05`) → goal and society (`06`) → rewards (`07`). Friend streaks: empty
(`026/03`) → list (`026/05`).

**What the phone adds.**
- A full-bleed orange header takes the top third: X, "Streak", share icon, PERSONAL/FRIENDS tabs
  with an underline, a very large "1" and "day streak!", and a white-outlined flame glyph (`027/01`).
  It is a full-screen modal, not a bottom sheet.
- Below the header, the content is white: "December 2025" with chevrons, two stat pills ("1 Day
  practiced" with a GOOD badge, "0 Freezes used"), then a month calendar (`027/01`).
- Consecutive days are drawn as one continuous orange pill across the calendar cells, with a small
  flame mark at the end of each run; a lone day is an orange circle (`027/04`). The runs are legible
  at a glance, unlike individual dots.
- The streak goal is a progress bar with calendar-page ends: "825" on the left, "850" on the right,
  filled orange (`027/04`). The next milestone screen uses 1 / 3 / 5 pages (`027/06`).
- The locked Streak Society card is a lock icon plus "Reach a 7 day streak to join the Streak
  Society and earn exclusive rewards." (`027/06`). One rule, one reward, no button.
- Friend streaks are a separate tab: full-orange header, illustration, and a list of friends with
  flame counts (green when active, grey when not), plus an "Invite a friend" dashed row (`026/05`).

**What MySenpai should take.**
- The run-pill calendar. It shows continuity, not just attendance, and it is the right shape for a
  daily recitation habit.
- The big object + count + week row, with the calendar below. The order is: today's state, this
  week, this month.
- The two stat pills (practised / missed). MySenpai's second pill should be "missed" or "rest
  days", not "freezes used".
- The locked reward with a concrete rule.

**What not to copy.**
- The full-bleed orange and the flame. MySenpai uses the flame on paper; the header can be paper
  with a large flame and count.
- Friend streaks and their counts. A recitation habit is private.
- "Last chance" language anywhere near the calendar. The calendar should state facts.
- Freezes as a tracked resource. It monetises absence.

---

## 15. Shop, energy, quests, leaderboard — `028`-`032`

**What the phone adds.**
- Shop is a full-screen modal with "Shop" and a gem balance in the header (`028/02`). A Max banner
  sits on top, then "My Items" as a horizontal carousel of item cards (icon, name, status such as
  "10M LEFT" or "x2"), then Subscriptions rows. The carousel is a mobile-only adaptation of web's
  rows.
- Energy is its own screen: a pink bar "25 / 25" with a lightning cap, then a stacked list: Super
  Unlimited (gradient border, FREE TRIAL), Recharge 25 for 500 gems, +5 energy WATCH AD, +2 energy
  FREE (`029/02`). The energy detail also appears as a panel expanded in place under the home
  header (`029/03`).
- Quests use a full-bleed magenta header for the month, with a white card overlapping the header
  ("Challenge completed! 15/15"), then FRIENDS QUEST, then DAILY QUESTS (`031/03`). The overlap is
  the main layout idea.
- Daily quest rows are title + progress bar with the count inside + a chest at the right (`031/06`).
  The reset time ("5H") is at the section header. Completed rows are full and quiet.
- The leaderboard locked state is a podium card with three ghost rows and "Finish 9 lessons to
  start competing on Leaderboards!" (`032/02`). No CTA; the tab is the destination.

**What MySenpai should take.**
- The header card that overlaps a colored hero. It is a compact way to show a monthly summary
  without a separate section.
- The quest row anatomy: title, bar with count inside, one object at the end. For MySenpai: "Recite
  3 lines today" with 1/3 and a flame.
- The locked state that explains the rule and stops. No button is sometimes the right answer.
- The expanding header panel for a stat. It keeps context (the path stays visible) and avoids a
  modal.

**What not to copy.**
- The shop carousel, gem economy, energy, watch-an-ad refill, monthly badges, friends quests,
  league promotion zones.
- The magenta/crimson themed headers. MySenpai has one paper ground; monthly color themes would
  fragment it.
- The seasonal sticker overlapping a CTA (`005/09`). Decoration must never sit on an action.

---

## 16. Practice, stories, video hub — `033`-`039`

**What the phone adds.**
- Practice opens with a dark "Today's review" hero (Unit Rewind) on an otherwise white page, then
  "Conversation" rows (Video Call, Roleplay) and "Skill practice" rows (Mistakes with a red count,
  Stories with "30+") (`033/02`). Rows have large illustration tiles on the right and badges on the
  tile corner.
- Mistakes lists exercise types, not content: "Complete the sentence" three times, "What do you
  hear?" once (`034/02`). The learner cannot tell which sentences they missed.
- Words is a 264-item list with a speaker, word, translation, and an unlabeled red dot at the right
  (`035/02`). SORT is a text button in the section header.
- Stories is a featured card ("At the Airport / Review words like 'où' with Lin", REVIEW +20 XP)
  above a 2-column cover grid (`036/02`).
- The story reader is audio-first: an illustrated cover, the title in large blue text with an audio
  button, a narration line with audio, then one character bubble with audio, and CONTINUE
  (`015/03`). There is no quiz chrome on the reading screen.
- The radio lesson pairs audio waveforms with words as matching options (`016/05`) and uses a
  playback screen with the host, a bubble containing the speaker avatars, and three controls at the
  bottom: back 5 seconds, pause, forward 5 seconds (`016/07`). No scrubber, no transcript.
- The video call hub is a purple header with "LILY" and a green availability dot, a large avatar in
  a ring, "CALL LILY +25 XP", then a RECENT list with a video thumbnail and a NEW badge (`039/03`).

**What MySenpai should take.**
- The two-tone practice page: one dark hero for today's priority, then light rows for everything
  else. It gives the page a clear first action.
- The row + illustration + badge anatomy.
- The featured content card above a library grid.
- The audio-first reading screen: title, narration, one speaker bubble, replay on each, and a single
  Continue. It is the right shape for a recitation text with per-line audio.
- The transport controls: back 5, pause, forward 5. For a device used line by line, 5-second skips
  are enough; a scrubber is not.
- The availability dot and "call" CTA, if MySenpai ever connects to a human teacher.

**What not to copy.**
- Mistakes as exercise types. A review list must name the line or word.
- Unlabeled red dots. If a dot means "needs practice", say so once.
- 264 items with no grouping or search. A recitation library needs chapters, not a flat list.
- The purple call theme and XP price on a conversation.

---

## 17. Profile and settings — `052`-`061`

**What the phone adds.**
- Profile has a sticky name header with a gear, and content that scrolls under it (`052/05`).
  Sections are uppercase labels ("OVERVIEW", "FRIEND STREAKS", "MONTHLY BADGES", "ACHIEVEMENTS"),
  each with a chevron for the full list.
- Empty states are ghost shapes: dashed circles with plus for friend streaks, locked badge circles,
  grey silhouette achievements with level numbers (`052/05`, `052/07`). The collection is visible
  before it is earned.
- Settings is a full-screen modal with X and a centered "Settings" (`060/02`). Groups are uppercase
  grey labels; rows are 56px with a chevron. "Manage Subscription" has a secondary line ("Super
  Duolingo 12 months", `060/04`). RESTORE SUBSCRIPTION is a full-width outlined button inside the
  group, and SIGN OUT is an outlined button at the bottom above the legal text links.
- Profile editing puts the avatar at the top with "CHANGE AVATAR", then labeled fields stacked with
  16px gaps (`061/02`). One field shows three blue dots while loading, inside the field.
- The app icon sheet is a bottom sheet with "Select an app icon!", two icon cards with labels, and
  "RESTORE ORIGINAL ICON" (`107/02`).

**What MySenpai should take.**
- The sticky name header with one gear. Settings should be one tap from the profile, not a tab.
- The ghost collection states. Show the stamp/book shape before it is earned.
- The labeled-field stack for profile editing, and the per-field loading state.
- The optional app icon sheet, if a flame icon variant is wanted. Low priority.

**What not to copy.**
- The character badge collections and level numbers. They are a different product's reward system.
- The subscription cluster in settings. MySenpai should not sell from the settings screen.
- The blue-dot field loader. It is ambiguous; use a skeleton bar or a disabled field.

---

## 18. Widgets, Live Activities, Dynamic Island, app icon — `103`-`107`

**What the phone adds.**
- Widgets are a gallery of small and medium tiles. The base state is blue, "Ready to start
  learning?", with the owl peeking (`104/01`). Later states are driven by streak: blue "6 days /
  Get started early!" (`104/02`), purple "845 days / Please practice!" (`104/03`), and red "845
  days / Last chance!" with a sad owl and a week row (`104/04`). A widget unlocks new illustrations
  as the streak grows (`013/08`).
- The lock-screen Live Activity shows the in-progress session as a white card above the flashlight
  and camera buttons: "French", "11 exercises left!", a lightning glyph with 27, a timer glyph with
  1:27, a flame glyph with 1, and an owl (`105/01`). The urgent variant is deep red with "3",
  "1:48:13", "Last chance, Max Smyth!" and a red-eyed owl (`105/02`).
- The Dynamic Island has a compact state (owl icon + green arrow, no text, `106/01`) and an expanded
  state ("Duolingo / Resume your lesson" with a progress bar and energy pill, `106/03`). Another
  expanded state is a streak countdown "Extend your streak! / 1:47:37" with a green arrow
  (`106/04`).
- The add-widget tutorial is a schematic phone in wiggle mode with "First, press and hold on your
  home screen..." (`103/02`). It is a drawn device, not a screenshot.

**What MySenpai should take.**
- The factual Live Activity: session name, remaining lines, elapsed time, streak. This is the right
  continuation surface for a voice device: pick up where you left off, without opening the app.
- The expanded Dynamic Island with "Resume your lesson" and a progress bar. One tap back into the
  session.
- The widget as a quiet daily object: today's line or a lit flame, not a countdown.
- The schematic tutorial. If a widget matters, show the gesture on a drawn phone.

**What not to copy.**
- The guilt states: "Last chance!", the sad owl, the red-eyed owl, the countdown to midnight. They
  are the most aggressive surfaces in either library.
- Gating widget illustrations on streak length. The widget should reflect practice, not withhold
  content to drive installation.
- The red Live Activity. A lock screen is not a place for urgency.

---

## 19. Voice interaction synthesis (011, 012, 017, 018, 024)

Across the five flows, the voice patterns are:

1. **Push-to-talk** (video call): explicit start and send, disabled while the tutor speaks, a
   caption toggle. This is the most complete turn-taking model.
2. **Tap-mic repeat** (012): one button, waveform while recording, target text turns blue, no stop
   control, and no explicit commit before grading. This is the simplest recitation loop and the
   easiest to misuse.
3. **Composer with review** (018): mic inside a text field, live waveform, transcript appears,
   learner edits and sends. This is the most robust input model for free response.
4. **Auto-listen speaking choice** (011/17-19): no visible mic, two candidate replies, tap to
   choose. The learner cannot tell what is being recorded. Do not copy.
5. **Question feedback with an explanation** (024): the correction is offered at one tap, but that
   tap opens a Max paywall. Do not copy the gate. This flow has no audio cue; its relevance is the
   correction card and the gate.

What is missing everywhere: a listening label, a visible level or pulse beyond the button, a stop
or cancel during recording, a "nothing heard" state, a partial-transcript confirmation, and any
indication of what the recognizer actually heard. MySenpai has to supply all six.

---

## 20. Mobile layout system

**Safe areas.** The status bar is always visible (time left, signal/wifi/battery right). Content
starts below it; the back arrow or X sits below the status bar with a comfortable margin, not tight
against it. The home indicator is always visible at the bottom; primary buttons sit well above it,
and the tab bar sits directly above it. No control is placed in the indicator zone.

**Top bar variants.**
- Flow header: back arrow left, thin progress bar to the right edge (`001`, `003`).
- Lesson header: X left, progress bar, stat pill right (`011`, `012`).
- Modal header: X left, centered title, optional action right (share, gem balance) (`027`, `028`).
- Profile header: name left, gear right, no back (`052`).
- Hero header: back arrow inside a colored hero, title and badge below it (`008`).
- Title-only: "Settings", "Shop", "Energy" centered with X (`060`, `028`, `029`).

**Bottom bars.**
- Fixed CTA: full width, 16px side margins, ~50px tall, 12px radius, with a hairline or shadow above
  it. Content scrolls behind it; the last row is padded so it is not hidden.
- Two actions: primary full width, secondary as a text button below (`001/15`, `020/03`).
- Tab bar: six icon-only tabs, ~50px tall, active tab with a pale rounded pill, no labels. It is
  absent in two post-lesson path captures (`017/13`, `018/19`) and present in `005/05`; treat
  hide-on-scroll as unconfirmed.

**Sheets and modals.**
- Bottom sheets: grabber at the top center, rounded top corners, scrim, 55-75% height, content
  centered, one primary, one ghost, optional currency chip at top right (`005/02`, `005/03`,
  `025/02`, `107/02`).
- Feedback sheets: no grabber, no scrim, anchored to the bottom, sized to content, and they replace
  the commit button rather than covering the whole screen (`011/08`, `011/09`).
- Full-screen modals: for reference, settings, streak, and monthly quests (`009`, `027`, `031`,
  `060`). They keep a visible X and frequently a share action.
- In-place expansion: the energy panel under the top bar (`029/03`). It preserves context and is
  the least disruptive way to show a stat detail.

**Thumb reach.** Every primary action is in the bottom half. The only controls in the top bar are
back, close, and share. Destructive actions (end call, close lesson) are top-left, away from the
primary. The mic/commit controls sit in the bottom third.

**Type and spacing.** Prompt 22-24px bold in the capture, body 17px, card labels 16px, section
labels 12px uppercase with tracking. Rows are 56-84px tall; card radii 12-20px; screen side margins
16px. There is more air than web: question screens leave the middle third empty.

---

## 21. State deltas vs the web captures

- **Selected:** mobile turns the row's text blue as well as the fill and border (`001/06`). Web kept
  the label dark. The mobile version is clearer but uses color as the only cue on text-heavy rows.
- **Segmented:** the streak modal uses two equal-width labels with a moving underline on the orange
  header (`027/01`), not a pill background. Use that shape for a two-way filter; it does not scale
  to three or more.
- **Inline validation:** the email error sits inside and under the field with a suggested fix
  (`003/07`); the username error is a floating toast over the field (`004/03`). The inline form is
  the better of the two.
- **Matched:** mobile blanks the matched tiles (`011/23`); web kept the words with checkmarks. The
  mobile version loses the mapping.
- **Correct:** mobile feedback is a sheet over the exercise, not a band below it; the selected
  answer keeps a pale green fill. The verdict is an adjective, and the sheet may include a
  "Meaning" and an "Explain" action.
- **Incorrect:** mobile repeats the full correct sentence with the changed token underlined, and the
  CTA label varies ("GOT IT", "CONTINUE", red CONTINUE).
- **Partial:** mobile has a real pass-with-correction state ("Pay attention to the accents",
  `012/07`), which web only hinted at with "Another correct solution".
- **Listening:** mobile has a giant audio tile and a separate slow-play button; web had a small
  speaker icon and a hint tooltip.
- **Speaking:** mobile has a mic button or an embedded mic, a waveform recording state, and a
  "CAN'T SPEAK NOW" fallback. The web captures show no mic state or speak fallback.
- **Disabled:** mobile uses the same flat grey fill, but the label changes with the commitment
  ("I'M COMMITTED", "ADD 2 FRIENDS", "CALL LILY +25 XP").
- **Locked:** mobile uses ghost structures (podium rows, dashed circles, locked badges) more often
  than web, and sometimes no CTA at all.
- **Toast:** mobile adds an inline confirmation after a report ("Issue successfully reported!",
  `109/03`) that sits above the feedback sheet and does not block.

---

## 22. Copy deltas

- Questions are shorter and more direct: "What would you like to learn?", "How old are you?",
  "What do you hear?", "Respond to Lily".
- Commitments are named: "I'M COMMITTED", "GOT IT", "CLAIM XP", "ADD 2 FRIENDS", "CALL LILY +25
  XP". The label states what the tap does.
- Encouragement is one adjective plus one clause: "Amazing!", "Great job!", "Nicely done!",
  "Flawless", "Way to go!".
- Consequences are softened on mobile where they were blunt on web: "We'll skip speaking for 15
  minutes" instead of a disabled state; "Pass this test to jump ahead" instead of a locked row.
- The fear register is more common on mobile: "Don't lose your progress!", "Last chance!",
  "Extend your streak!", "Please practice!". This is the register to avoid.
- Numbers are visible everywhere: streak 845, gems 1035, energy 25/25, 15/15, 1:45, 264 words,
  30+. The phone is a dashboard; MySenpai should choose two numbers per screen, not six.

---

## 23. Unclear at 480px

- `011/17`: whether the first "Respond to Lily" screen is auto-listening or waiting for a tap. No
  mic, no label, no timer. Do not infer the state machine from it.
- `012/08`: "CAN'T SPEAK NOW" is blue, while the same control is grey in `012/02`. It may be a
  pressed state; the difference is not explained.
- `013/03`: the score number, the "more about score" link target, and the league context are cut or
  illegible.
- `017/09`: "WORDS USED 19" does not say whether it counts unique words or tokens.
- `018/18`: the star criteria are described as "use more words", but the exact thresholds are not
  legible.
- `005/02`: the empty shield shows "2" while the copy says the streak was protected; the number's
  meaning is unclear.
- `027/04`: a small orange flag sits on one future date in the calendar (14); whether it marks a
  goal deadline, a freeze, or a scheduled event is not legible.
- `025/01`: the header is black; whether that is a Max-only screen or a general explanation theme
  cannot be determined from the capture.
- `031/03`: the friends-quest contribution numbers are small; the totals are readable, the split is
  not.
- `104/05` (laser-eyed widget) was not analyzed in detail; it is described in the manifest but the
  image is a joke state, not a product pattern.
- Tab bar visibility on scroll: absent in `017/13` and `018/19`, present in `005/05`. Do not build a
  hide-on-scroll rule from this evidence.
- Any 12px uppercase section label and any progress count inside a quest bar is approximate.

---

## 24. Mobile anti-patterns to avoid

1. The 11-screen post-lesson reward carousel (`013`).
2. Streak widgets and Live Activities that count down to loss with a sad or red-eyed owl
   (`104/04`, `105/02`, `106/04`).
3. A paywall between a mistake and its explanation (`024/02`).
4. A "recommended" badge on the paid plan during onboarding (`001/17`).
5. Speaking exercises with no visible mic, no stop, and no transcript (`011/17-19`, `012/03`).
6. Stars that reward word volume (`018/18`), and stars used instead of a stated score (`014/06`).
7. Matched tiles blanking out (`011/23`).
8. Six icon-only tabs and a shop slot in the main navigation (`005/01`).
9. The seasonal sticker overlapping a primary button (`005/09`).
10. Contact upload, notification priming, and widget asks stacked during onboarding
    (`001/14-15`, `003/11`).
