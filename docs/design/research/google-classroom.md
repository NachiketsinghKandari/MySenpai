# Google Classroom — integration feasibility

Status: research record, 13 Dec 2026. Question asked: can MySenpai connect to Google Classroom,
and should it?

Sources: `developers.google.com/workspace/classroom` (reference v1, guides: auth, manage-courses,
manage-users, grades, integration-paths, coursework-integration, add-ons, limits), OAuth
verification docs, and the repo's own auth/enrolment schema.

## Verdict

Technically yes. A teacher can sign in with Google, pick a Classroom course, and import its roster
into a MySenpai class in about three days of work. Pushing a recitation back as an assignment with
a grade is another week. The full add-on route needs paid Workspace for Education licences plus a
Marketplace review.

Strategically, for the 13 Dec finale: **do not build it, do not claim it.** The beachhead buyer is a
tuition teacher with a batch of seven, and there is no evidence she uses Classroom. If a jury asks,
the honest answer is "the API supports roster import; it's on the roadmap, not shipped."

## 1. What the API actually offers

| Resource | Methods | Scope |
|---|---|---|
| `courses` | create, get, list, patch, update, delete | `classroom.courses[.readonly]` |
| `courses.students` | create, delete, get, list | `classroom.rosters[.readonly]` |
| `courses.teachers` | create, delete, get, list | `classroom.rosters` |
| `courses.courseWork` | create, get, list, patch, delete | `classroom.coursework.students` |
| `courses.courseWork.studentSubmissions` | get, list, patch, return, turnIn | `classroom.coursework.students` |
| `invitations` | create, accept, delete, get, list | `classroom.rosters` |
| `registrations` | create, delete (push notifications) | `classroom.push-notifications` |

Grades are writable through `StudentSubmission.assignedGrade` / `draftGrade`. Two limits matter:

- **Ownership.** We can only grade coursework our own OAuth project created. Assignments a teacher
  posts by hand are invisible to us.
- **Domain.** Cross-domain students must *accept an invitation*; direct add only works inside one
  Workspace domain. Standard Gmail accounts can use Classroom, so a tuition teacher is not locked
  out — but her students would each have to accept.

Quotas: 4,000,000 queries/day, 3,000/min, 1,200/min per user. No domain-wide listing without
admin delegation.

## 2. Auth and verification reality

| Path | Scopes | Verification |
|---|---|---|
| Read roster only | `classroom.courses.readonly`, `classroom.rosters.readonly` | OAuth app verification (sensitive) |
| Roster + coursework + grades | adds `classroom.coursework.students` | same, plus possible CASA if Google classifies a scope restricted |
| Classroom add-on | iframes, SSO, `addOnAttachments` | Marketplace listing + review; **requires Teaching & Learning or Plus licences** |

- Classroom scopes do not appear in Google's restricted-scope enforcement list, and the Classroom
  docs never mention CASA — but Google publishes no definitive table. Confirm in the Cloud Console
  before launch. [unverified]
- For a hackathon demo, an OAuth app in **Testing** status needs no verification; only allow-listed
  test users can sign in.
- CASA quotes, where it applies, run roughly $500–$4,500/year and 2–3 weeks. [vendor-sourced,
  unverified]

## 3. Four integration shapes

| Shape | Effort | What it buys | What it costs |
|---|---|---|---|
| **(iv) CSV / paste roster** | XS | 80% of the demo value | Nothing; feels unglamorous |
| **(i) Continue with Google + roster import** | S (~3 days) | "My class is already in Classroom" | OAuth app, token storage, a second identity |
| **(ii) Push recitation as assignment + return grade** | M (~1 week) | Gradebook story | Ownership caveat; storing minors' emails |
| **(iii) Full Classroom add-on** | L (weeks) | Native panel inside Classroom | Licence gating — unreachable for tuition teachers |

Shape (i) in this codebase:

- `api/app/routers/auth.py` is email/password only (`OAuth2PasswordBearer`); `User` has no external
  id, so add `oauth_accounts(user_id, google_sub, refresh_token_enc)`.
- Classroom already keys on a join code and `Enrollment` has `unique(classroom_id, student_id)`, so
  add `classroom_links(classroom_id, google_course_id, google_course_name)`.
- New endpoints: `GET /api/integrations/google/start|callback`,
  `POST /api/teacher/classes/{id}/import-roster`.
- Match students by email; unmatched names fall back to the existing invite link.

Shape (ii) reuses `Assignment` with an added `google_course_work_id`, creates coursework with a
link material, then patches `draftGrade`/`assignedGrade` after the session settles.

## 4. Does the buyer use it?

Evidence found is schools, not tuition: a Kendriya Vidyalaya Sangathan case study, and Google India
posts about Meet/Classroom during COVID. No data on solo tuition teachers; vendor blogs asserting
coaching-centre adoption are marketing. Treat as **unvalidated** — ten teacher calls beat any desk
research here.

There is also a product mismatch: Classroom's unit is a course and an assignment; ours is a class
of seven, a chapter photo, and a per-idea report the teacher forwards on WhatsApp.

## 5. Recommendation

- **Today:** nothing. Demo Classroom *only* if the demo already needs a roster import, and label it
  "preview".
- **Next 90 days:** ship shape (i) only if at least two paying teachers ask for it; then shape (ii)
  for the gradebook story. Never shape (iii) before an Education-domain customer exists.
- **Jury line:** *"Google Classroom is on our roadmap: the API supports roster import and grade
  passback; today you join with a code, which works without a school domain."*
- **May not claim:** live Classroom sync, grade passback, a "Works with Classroom" badge, or a
  Marketplace listing.
