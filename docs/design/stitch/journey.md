# Journey playbook

The exact click-through order for the 95 Stitch frames (48 unique screens). Use it to review a flow
screen by screen, or to connect the frames in Stitch's prototype mode.

Project: `https://stitch.google.com/projects/7293747258423088128`

## Student: first session

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Student Sign In | `Sign in` | Student Home |
| 2 | Student Home | `Continue: Question 3 of 6` | Question 3 of 6 — Listening |
| 3 | Question 3 of 6 — Listening | tap Senpai, answer, tap again | Question 3 of 6 — Partial Feedback |
| 4 | Question 3 of 6 — Partial Feedback | `Show the words` | Question 3 of 6 — Model Answer |
| 5 | Question 3 of 6 — Model Answer | `Read it back` | Chapter Complete |
| 6 | Chapter Complete | `See my summary` | Your Recitation — Session Report |
| 7 | Your Recitation — Session Report | `Practise the two that need another pass` | Question 3 of 6 — Listening |
| 8 | Your Recitation — Session Report | `Home` | Student Home |

Branches from Listening:

- `Type instead` → Question 3 of 6 — Type Instead → `Send answer` → Partial Feedback.
- Mic blocked → Question 3 of 6 — Mic Blocked → `Type your answer` → Type Instead.
- `Ask what this means` → Ask Senpai — Bottom Sheet → `Ask Senpai` → the answer
  state; `Save this doubt` → My Doubts.
- `Close` → leave sheet → Student Home.

## Student: no assignment

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Student Home — No Assignment | `Upload your question answers` | Upload Question Answers |
| 2 | Upload Question Answers | `Take a photo` | review state |
| 3 | Upload Question Answers | `Practise these questions` | First-Run Mic Primer |
| 4 | First-Run Mic Primer | `Start: Question 1 of 6` | Question 3 of 6 — Listening |

`Join a class` → Join Your Class. A wrong code stays on Join Your Class; an
expired code goes to Join Your Class — Expired Invite → `Try this code`.

## Student: upload a chapter

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Upload Question Answers | `Take a photo` | Upload Question Answers — Reading the Page |
| 2 | Upload Question Answers — Reading the Page | (automatic) | Upload Question Answers — Check Your Answers |
| 3 | Upload Question Answers — Check Your Answers | mic or `Edit` on any card, fix the line | stays on the card |
| 4 | Upload Question Answers — Check Your Answers | `Practise these questions` | The Answers — Nutrition in Plants |

`Cancel` on Reading returns to Upload Question Answers. A photo that cannot be read returns to the
U1 error state with `Take another photo`.

## Student: read first

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Student Home | `Read the answers first` | The Answers — Nutrition in Plants |
| 2 | The Answers | `Start: Question 1 of 6` | First-Run Mic Primer |
| 3 | First-Run Mic Primer | `Read the answers first` | The Answers |
| 4 | First-Run Mic Primer | `Start: Question 1 of 6` | Question 3 of 6 — Listening |

## Student: progress and doubts

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Student Home | `My progress` | My Progress |
| 2 | My Progress | `Practise today's chapter` | Question 3 of 6 — Listening |
| 3 | Student Home | `My doubts` | My Doubts |
| 4 | My Doubts | a row | Doubt Detail — Answered by Senpai |
| 5 | Doubt Detail | `Ask another question` | Ask Senpai — Bottom Sheet |
| 6 | Class leaderboard (if enabled by the teacher) | `Back` | Student Home |

## Student: spaced review

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Student Home | `Spaced review` | Spaced review — Due for review |
| 2 | Spaced review — Due for review | `Start review: 5 questions` | Spaced review — Question 2 of 5 |
| 3 | Spaced review — Question 2 of 5 | speak through the set | Spaced review — Complete |
| 4 | Spaced review — Complete | `See my summary` | Your Recitation — Session Report |

Nothing due stays on Due for review with the nothing-due lines; the mark still goes home.

## Teacher: first run

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Teacher Studio — Zero Classes | `Create your first class` | Create Class — New Class |
| 2 | Create Class — New Class | `Create Class 7B` | Class Detail — Class 7B |
| 3 | Class Detail — Class 7B | `Review 3 pending` | Student Detail — Meera |
| 4 | Student Detail — Meera | `Open latest recitation` | Session Detail — Nutrition in Plants |
| 5 | Session Detail | `Play the recording` | transcript stays |
| 6 | Class Detail | `3 open doubts` | Doubts Board — Class 7B |
| 7 | Doubts Board | `Answer and pin` | the answer sheet |

## Teacher: add a chapter

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Class Detail — Class 7B | `Studio` | Teacher Studio |
| 2 | Teacher Studio | `Add a chapter without a class` | Add a Chapter — Upload PDF |
| 3 | Add a Chapter — Upload PDF | `Read questions` | Review Extraction — Check What We Read |
| 4 | Review Extraction | `Save and continue` | Chapter Editor — Nutrition in Plants |
| 5 | Chapter Editor | `Assign to class` | Assign to Class — Publish Gate |
| 6 | Assign to Class | `Assign to Class 7B` | Class Detail — Class 7B |

The gate is explicit: the chapter is invisible until the assign step. The
Chapter Editor shows `Not assigned. No student can see this yet.`

## Teacher: edit by instruction

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Chapter Editor — Nutrition in Plants | `Edit by instruction` | the instruction sheet over the editor |
| 2 | the sheet | dictate or type, then `Suggest a change` | Current vs Suggested proposal |
| 3 | the sheet | tick the wording checkbox if shown, then `Apply change` | Chapter Editor, change saved + audited |
| 4 | the sheet | `Discard` | Chapter Editor, unchanged |

Manual edits stay one tap away (`Edit questions`); the two paths are never stacked, and the
instruction sheet will not open over a dirty manual draft.

## Teacher: class ordering

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Class Detail — Class 7B | `Most questions` | the top three rows grow to 80px |
| 2 | Class Detail — Class 7B | `Most words` | the same rows re-order |
| 3 | Class Detail — Class 7B | `By need` | the default follow-up order |

No rank number is shown. The note `Students do not see this list.` stays on the
control row.

## Cross-surface

| Step | Frame | Tap | Goes to |
|---|---|---|---|
| 1 | Student Sign In | `New here? Create an account` | Create Account |
| 2 | Create Account | `Create account` | Student Home |
| 3 | Student Sign In | `Join a class with a code` | Join Your Class |
| 4 | Join Your Class | `Join this class` | Student Home |
| 5 | Join Your Class — Expired Invite | `Try this code` | Join Your Class |
| 6 | Student Home | account circle | Your Account — Settings |
| 7 | Your Account — Settings | `Sign out` | Student Sign In |
| 8 | Any | a broken link | Page Not Found |
| 9 | Any | no connection | Offline — Last Chapter Readable |
| 10 | Any | slow load | Student Home — Loading |
| 11 | Any | a failed load | Generic Error |

## Prototype notes

- Every primary is one marigold fill. A screen never has two gold actions.
- The mic is one control: tap the Senpai orb to start, tap again to stop. There
  is no separate stop button.
- Coverage is the numbered rail: jade 100, mustard 50–99, brick 0–49.
- The class board is off by default; the teacher turns it on.
- Reduced motion keeps every screen usable: no shimmer sweep, no breathing,
  no pencil motion, no voice-ring pulse.

If Stitch's Play button is not exposed in this project, use the tables above to
review the same order in the editor. The final clickable build should follow
these paths, not a different order invented in code.
