# Screen map

Every journey stage, its screen ID, where it lives in the Stitch project, and
what it must prove. **95 canvas frames**: 47 mobile and 48 desktop, with one
design-system card. The journey map below is the 38-frame planning set; the canvas is the
built set.

Project: `https://stitch.google.com/projects/7293747258423088128`
Design system: `MySenpai — Marigold & Ink`

Status: **Generated** = frame exists in the project. All 38 are generated.

## Student

| Journey | Screen | ID | Frame name in Stitch | Status | Proves |
|---|---|---|---|---|---|
| S1 Arrive | Sign in | A1 / X-01 | Student Sign In | Generated | One action; no demo account |
| S1 Arrive | Join a class | A2 / X-03 | Join Your Class | Generated | Code field never disappears |
| S1 Arrive | Join, expired code | X-04 | Join Your Class — Expired Invite | Generated | Recovery without a dead end |
| S6 Home | Home, assigned chapter | H1 | Student Home | Generated | One chapter, one gold, week strip |
| S6 Home | Home, no assignment | H2 | Student Home — No Assignment | Generated | Upload is the one action |
| S5 Upload | Upload question answers | U1 | Upload Question Answers | Generated | Photo first, review second |
| S5 Upload | Reading the page (state) | U2 | Upload Question Answers — Reading the Page | Generated | Steps + skeletons; no spinner, no gold |
| S5 Upload | Check your answers | U3 | Upload Question Answers — Check Your Answers | Generated | Mic per question; say it or type it |
| S2 Read and recite | Read the answers | R1 | The Answers — Nutrition in Plants | Generated | Six cards, start once |
| S2 Read and recite | First-run primer | L1 | First-Run Mic Primer | Generated | Rules before the first mic |
| S2 Read and recite | Question and listening | L2 | Question 3 of 6 — Listening | Generated | Mic is the only control |
| S2 Read and recite | Partial feedback | L3 | Question 3 of 6 — Partial Feedback | Generated | Word strip + coverage, no ideas |
| S2 Read and recite | Model and read-back | L4 | Question 3 of 6 — Model Answer | Generated | Model then read-back, no score |
| S2 Read and recite | Typing fallback | L5 | Question 3 of 6 — Type Instead | Generated | Send is quiet until one sentence |
| S2 Read and recite | Microphone denied | L6 | Question 3 of 6 — Mic Blocked | Generated | Type is the path, retry is quiet |
| S3 Completion | Held completion card | L7 | Chapter Complete | Generated | Holds; four jade, two mustard |
| S4 Report | Session report | E1 | Your Recitation — Session Report | Generated | Words + key points, two blocks |
| SR Spaced review | Spaced review picker | SR1 | Spaced review — Due for review | Generated | Mix, subject, or chapter scope; one gold start |
| SR Spaced review | Spaced review session | SR2 | Spaced review — Question 2 of 5 | Generated | L2 shell with review labels; no gold |
| SR Spaced review | Spaced review complete | SR3 | Spaced review — Complete | Generated | Holds; counts like any session |
| Doubts | Ask in context | D1 | Ask Senpai — Bottom Sheet | Generated | Senpai answers from the chapter |
| Doubts | Doubts list | D2 | My Doubts | Generated | Private, grouped, no compose |
| Doubts | Doubt detail | D3 | Doubt Detail — Answered by Senpai | Generated | Who answered; delete is brick |
| Progress | My progress | P1 | My Progress | Generated | Streak, words, milestone, records |
| Progress | Class leaderboard | P2 | Class Board | Generated | Top three + participation, no bottom |

## Teacher

| Journey | Screen | ID | Frame name in Stitch | Status | Proves |
|---|---|---|---|---|---|
| T1 Arrive | Studio, no classes | S1 | Teacher Studio — Zero Classes | Generated | Create the first class only |
| T1 / T2 | Studio, working | S2 | Teacher Studio | Generated | Follow-up queue first |
| T3 Create | Create class | S3 | Create Class — New Class | Generated | Name, grade, medium, board only |
| T2 Class | Class detail | S4 | Class Detail — Class 7B | Generated | Needs a look before roster |
| T4 Upload | Upload a chapter | S5 | Add a Chapter — Upload PDF | Generated | Photos, PDF, paste |
| T4 Review | Review extraction | S6 | Review Extraction — Check What We Read | Generated | Check against the page; mic per question |
| T4 Review | Reading the pages (state) | S6 | Review Extraction — Reading the Pages | Generated | Thumbnail strip + skeletons; nothing saved yet |
| T4 Edit | Chapter editor | S7 | Chapter Editor — Nutrition in Plants | Generated | Not assigned gate |
| T4 Edit | Edit by instruction | S7 state | Edit by Instruction | Generated (13 Dec 2026) | Dictate or type; proposal diff; audited apply |
| T4 Assign | Assign to class | S8 | Assign to Class — Publish Gate | Generated | Assignment is the publish gate |
| T5 Student | Student detail | S9 | Student Detail — Meera | Generated | Coverage rail, doubts, sessions |
| T6 Session | Session detail | S10 | Session Detail — Nutrition in Plants | Generated | Transcript and words/key points |
| Doubts | Doubts board | S11 | Doubts Board — Class 7B | Generated | Answer and pin, names off the board |
| Later | Admin shared content | S12 | Admin — Shared Content (Later) | Generated | Read-only in the pilot |

## Cross-surface

| Screen | ID | Frame name in Stitch | Status | Proves |
|---|---|---|---|---|
| Sign in | X-01 | Student Sign In (same as A1) | Generated | Reuse, not a duplicate |
| Create account | X-02 | Create Account | Generated | Role is one segmented control |
| Join a class | X-03 | Join Your Class (same as A2) | Generated | Reuse, not a duplicate |
| Join, expired code | X-04 | Join Your Class — Expired Invite | Generated | Field stays, one retry |
| Account and settings | X-05 | Your Account — Settings | Generated | No primary marigold |
| Page not found | X-06 | Page Not Found | Generated | One way home |
| Offline | X-07 | Offline — Last Chapter Readable | Generated | Cached chapter stays readable |
| Loading | X-08 | Student Home — Loading | Generated | Skeleton in the real layout |
| Generic error | X-09 | Generic Error | Generated | Nothing lost, one retry |
| Install app | X-10 | — (state inside A1/X-05) | Spec only (13 Dec 2026) | Asked for, never nagged |
| Text-only session | X-11 | — (state of L2/L5) | Spec only (13 Dec 2026) | Same session, text transport |

## Journey coverage

| Journey | Stages | Screens | Complete |
|---|---|---|---|
| Student S1 Arrive | 3 | A1, A2, X-04 | Yes |
| Student S6 Home | 2 | H1, H2 | Yes |
| Student S5 Upload | 1 | U1, U2, U3 | Yes |
| Student S2 Read and recite | 6 | R1, L1, L2, L3, L4, L5, L6 | Yes |
| Student S3 Completion | 1 | L7 | Yes |
| Student S4 Report | 1 | E1 | Yes |
| Doubts | 3 | D1, D2, D3 | Yes |
| Teacher T1 Arrive | 2 | S1, S2 | Yes |
| Teacher T2 Class | 1 | S4 | Yes |
| Teacher T3 Create | 1 | S3 | Yes |
| Teacher T4 Content | 4 | S5, S6, S6 reading, S7, S8 | Yes |
| Teacher T5 Student | 1 | S9 | Yes |
| Teacher T6 Session | 1 | S10 | Yes |
| Teacher Doubts | 1 | S11 | Yes |
| Admin, later | 1 | S12 | Yes |
| Progress | 2 | P1, P2 | Yes |
| Spaced review | 3 | SR1, SR2, SR3 | Yes |
| Cross-surface | 9 | X-01 to X-09 (X-01/X-03 reuse A1/A2) | Yes |

## Desktop

Desktop is a second frame for every screen, not a new page: same content, one
640px column (student) or a rail plus column (teacher), paper filling the frame.

| Set | Count | Status |
|---|---|---|
| Mobile | 47 | Generated |
| Desktop | 48 | Generated; includes Admin, which has no mobile frame |
| Screens total | 95 | 47 mobile + 48 desktop |
| Canvas items | 96 | 95 screens + the design system card |

Mobile is 47, not 48: the 48 unique screens include the Admin surface, which is
desktop-first. Every other screen has both frames (94) plus Admin's one (95).

No stale duplicates were found: the old L3, old R1, and old Class Board were
replaced in place. The three "Tara" frame names were renamed to Senpai on
10 Dec 2026 (Ask Senpai — Bottom Sheet, Doubt Detail — Answered by Senpai,
and the desktop Doubt Detail). No frame title contains "Tara" now. The only
remaining name asymmetry is intentional: mobile "Ask Senpai — Bottom Sheet"
opens as "Ask Senpai — Dialog (Desktop)" on a wide screen.

## Cross-screen invariants

These are checked on every frame, not once per group:

1. **Alignment.** 20px page gutter; card padding 20px; every heading, label,
   field and button in a card shares one left edge; card buttons are the full
   inner width; circles are optically centred; status and chevrons sit on a fixed
   right column; 8px spacing steps.
2. **One action.** One marigold fill per screen. The mic is never marigold. The
   week strip is jade, never marigold.
3. **Coverage.** The numbered rail is the only progress object. Jade 100%,
   mustard 50–99%, brick 0–49%, paper with a hairline when unasked, 2px jade ring
   on the current question. The percentage sits beside the rail.
4. **Word sequence.** The child sees spoken words in jade, remaining words muted
   and dashed, the next words underlined, and one line with the next words. No
   idea chips, no score, no "two of three".
5. **Mic.** One 88px (72px desktop dock) rounded-square mic toggles listening
   on and off. Listening is brick with a stop square inside the same control.
   No second stop control, no pulse, no orb.
6. **States.** Each screen has loading, empty, error, disabled, focus, 320px,
   reduced motion, and 200% text defined in its spec.

## Gaps that are deliberate

- Admin console, chat, payments, parent dashboard, leaderboard, XP, avatars.
- Desktop frames: only the admin screen is desktop-first. Every other desktop
  view is the same content in a 640px column, generated as a second pass.
- Poem stanzas: the read-back spec exists, but no poem frame is generated yet.
