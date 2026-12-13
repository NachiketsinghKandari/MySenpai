# Google Read Along — competitor record

Status: research record, 13 Dec 2026. Reference only; no Read Along asset or copy is used in
MySenpai. Companion doc: `docs/design/research/google-classroom.md`.

Sources: a signed-in walkthrough of <https://readalong.google.com/> in Brave (India, English-only
profile), the Read Along Help Centre (`support.google.com/readalong` and its 14 child articles),
Workspace Updates release notes, the Play listing (`com.google.android.apps.seekh`), and the web
build bundle (`seekh-web-release_20261206_0636_RC00`).

## Evidence key

- **[seen]** — observed on the live site in this session.
- **[help]** — stated in Google's help centre or release notes, with the article cited.
- **[bundle]** — read out of the shipped web build, not documented by Google.
- **[inferred]** — my reading of the design; not a Google statement. Do not put on a slide.

---

## 1. The job it does

The child reads a printed story aloud. Diya, a girl-avatar reading buddy, listens, colours words as
they are read, reads any word the child taps, and gives stars. The text stays on screen the whole
time.

The contract is **"say these printed words."** Everything is measured against text the child can
see. That is decoding and fluency, not recall.

## 2. Live walkthrough (what the site actually does)

**[seen]** Web requires a Google account; the library is server-backed, so no signed-out use.

**[seen]** Library: a hero card ("My Best Friend", Level 2), a "For you" row, `Library` / `Prizes`
tabs, a star counter in the header, hamburger menu with *Language settings, Send feedback, Partner
codes, Privacy, Delete my app usage history, Terms, About*.

**[seen]** Language dialog offers **eleven** choices, ten of them paired with English:
`हिंदी + English`, `ગુજરાતી + English`, `বাংলা + English`, `اردو + English`, `తెలుగు + English`,
`मराठी + English`, `தமிழ் + English`, `English only`, `Español + English`, `Português + English`,
`العربية + English`. The pairing is the model: a story exists in the Indian language *and* English,
not a chapter in one language with code-mixed answers.

**[seen]** Book title page: cover, `Leveled read`, `Level 2`, author, illustrator, **publisher**
(Pratham Books), "More info".

**[seen]** Reading spread: one short sentence per spread ("When I am happy, so is she."), set at
roughly 100–130 px, text on one side, illustration on the other, progress bar across the top,
previous/next arrows, and a single round mic button bottom centre. Diya sits bottom-right as the
"Reading assistant".

**[seen]** Tap a word → a card enlarges that word in place and the mic silences. Tapping the
assistant makes Diya read the page while the current word highlights blue, word by word.

**[seen]** Settings inside a book: `Volume`, `Captions` (a real toggle), `Send feedback`,
`Block this story`.

**[seen]** The mic reported **"Mic disabled"** on first entry and only became available after the
page was interacted with. Whatever the cause (permission prompt, Brave shield, or the app's own
gating), the first-run path has a step we do not have.

**[seen]** No teacher surface anywhere in the consumer web app. Progress is stars and prizes.

**[help]** Grading is per word — read *correctly independently*, *with assistance*, *incorrectly*,
*skipped* — plus words-per-minute at the end of a book (`/readalong/answer/14174515`). Classroom
adds accuracy %, top-10 struggled words, and comprehension MCQs attached to a title.

**[help]** Content: publisher books (StoryWeaver/Pratham, Katha, Room to Read, Book Dash, Kutuki,
Chhota Bheem) plus **Heggerty** decodables and **ReadWorks** non-fiction in Classroom;
"1,000+ stories" was the 2024 press figure, "800+" the Classroom library. **No CBSE/NCERT or
state-board textbook library exists** — curriculum fit is achieved by a teacher pasting her own
text, capped at **1,000 characters, no images** (Classroom help `/edu/classroom/answer/16126893`).

**[help]** Classroom: real roster, assign to a subset, due dates, reading mode (listen / read
aloud / silent), per-student accuracy, WPM, comprehension, class distribution, five-book trend.
Longitudinal charts and BigQuery export need Education Plus or the Teaching & Learning add-on.
Free for all Workspace for Education editions since 25 Jun 2026.

**[bundle]** The 2026 web build drives Diya with `gemini-2.5-flash-native-audio-latest` and ships
system prompts for word-tap explanation and a two-step hint ladder; speech recognition runs in the
browser (wasm), with on-device streaming ASR config in the bundle.

**[help]** Platforms: Android (`com.google.android.apps.seekh`, 10M+ installs, updated 10 Dec 2026)
and web. **No Google iOS app**; Safari ≥15.6 only. Android works fully offline; web and Classroom
assignments do not. Consumer app: free, no ads, no in-app purchases.

---

## 3. Where it overlaps, and where it does not

| Capability | Read Along | MySenpai |
|---|---|---|
| Child speaks aloud | Printed story, text on screen | The chapter's answer, **book shut** |
| Feedback unit | Per word (correct / assisted / incorrect / skipped) | Per authored key point (correct / near / wrong / missing / assisted) |
| Comprehension | Drag-and-drop MCQ inside the book, first attempt counted | Open spoken answer, negation traps, accepted paraphrases, `implies` graph |
| Content authority | Publisher library, or ≤1,000 characters pasted, no images | Photos/PDF of the child's own chapter → questions, model answers, traps |
| Teacher evidence | Accuracy %, WPM, top-10 words, class distribution (Classroom only) | Which idea was missed, attempts, hints, transcript |
| Languages | 11, each paired with English; no code-mixed mode | en / hi / hinglish / mr; Hinglish code-mix STT |
| Buyer | School with a Workspace for Education domain | Tuition teacher with a batch of 7, a phone, and WhatsApp |
| Offline | Android yes | No (server tutor, cloud STT) |
| Price | Free | ₹149 teacher plan modelled, not billed |
| Child-facing reward | Stars, badges, prizes | Coverage and a streak flame; XP/streaks banned by D10/D16 |

**The one-sentence difference:** it checks whether the child can *say the printed sentence*; we
check whether the child can *say the idea with the book closed*.

## 4. Honest strengths (do not argue with these on stage)

1. **Content volume and quality** — a thousand graded books versus one seeded chapter.
2. **A solved problem shape** — comparing speech to displayed text is constrained; grading
   spontaneous answers against an authored key is not.
3. **Evidence at scale** — 10M+ installs, an India pilot across 3,500 students, on-device ASR.
   We have no child-speech evaluation set.
4. **Polish and reach** — free, offline on Android, updated this week, Gemini-native voice.
5. **Privacy line we cannot say** — "voice processed only on the device, never sent to Google,
   never stored".
6. **Classroom** — roster, assignment, gradebook, dashboards, all free as of June 2026.

## 5. Where the moat has already been breached

Google's own release notes:

| Date | Shipped |
|---|---|
| Jun 2024 | Read Along **in Classroom**: roster, per-student accuracy/WPM/comprehension |
| Apr 2025 | Teacher **uploads her own content** (15 languages, 1,000 chars) |
| Sep 2025 | **Gemini generates the story** in the assignment flow |
| Jun 2026 | **Free** for every Workspace for Education edition |

So "Google only does reading practice" and "Google gives teachers no evidence" are both false
today. The realistic next step is one Gemini call that auto-generates comprehension questions — and
possibly a key-point checklist — from the pasted text. That is a quarter's work, not a research
programme, and it would put a per-point artefact in a teacher's hands for free.

What has *not* moved in two years of releases: unconstrained oral recall, negation handling,
accepted paraphrases, misconception detection, hint accounting, Hinglish code-mixing.

## 6. What we would have to integrate to match it

Assessed against the codebase (see `docs/architecture.md` for the seams).

| # | Capability | Today | Verdict |
|---|---|---|---|
| 1 | Child-speech word timings | Transcript-driven only (`readback.ts`) | Build the **timings**, not the animation — they feed #4 |
| 2 | Tap a word → hear it | Endpoint and byte-slicing exist (`/api/voice/word`), no UI caller | **Build** — cheapest visible parity |
| 3 | Per-word mispronunciation | Missing; needs forced alignment or phoneme scoring | Skip — "mispronounced" is a grade, against D13 |
| 4 | Fluency metrics (WCPM, hesitations, repeats) | Missing | **Build** — the only item that produces teacher evidence |
| 5 | Adjustable pace / read-with-me | Pace is in the cache key | Skip — linear TTS cost, fights the echo guards |
| 6 | Offline | Deliberate non-goal (`architecture.md`) | Skip — breaks socket, VAD, grading, key custody |
| 7 | Child profiles without email | Email required | Skip for the demo; a real auth migration |
| 8 | Child rewards | Coverage + flame; XP/streak banned | Skip — register-bound |
| 9 | Comprehension bridge after read-back | Read-back never lands a point | **Build** — re-ask with the model answer withdrawn |
| 10 | Per-word audio licensing | Byte slices of our own synthesis | Gate, not a sprint |

Rationale: differentiating on decoding scores means competing with something Google gives away
free, on-device, offline. Every parity item must name the teacher-report line it produces.

## 7. Jury lines

**Safe:**
1. "Read Along is very good at the decoding half — per-word help, accuracy and words per minute,
   free and offline on Android. We don't compete with that."
2. "The half it doesn't do is the half we're built for: book shut, the child producing the
   chapter's ideas, and the teacher getting the missing idea by name, not a score."

**Unsafe (falsifiable today):**
- "It can't understand Indian accents." Its India pilot and 3,500-student study say otherwise.
- "It gives teachers no evidence." Classroom has had per-student metrics since June 2024.
- "It can't use your own chapter." It can, since April 2025 (1,000 characters, 15 languages).
- "It doesn't do comprehension." It does, as in-book MCQs.
- "It's a paid add-on." Free for all Education editions since June 2026.

## 8. Deck corrections this implies

- `pitch-crisp.html:186` — "None of them tracks a chapter's ideas or gives the teacher evidence" is
  half-false. Keep only: *none grades a chapter's ideas from unaided speech.*
- `pitch-crisp.html:425` — the Google risk row reads speculative. Name the three shipped dates and
  restate as "already partly realised; watch the generated-question step".
- Do not add Read Along-style karaoke or stars to the recitation screen. The child-facing surface
  is a quiet reader by design; the differentiator is the report, not the animation.
