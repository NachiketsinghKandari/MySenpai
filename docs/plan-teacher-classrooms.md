# Plan: real student/teacher accounts, classrooms, and teacher-scoped recitals

Status: all four phases built. Phase 0 `d0a6cc5`, Phase 1 `10bb19b`, Phase 2 `659ef91`, Phase 3 `15e7b91`; Phase 4 commit follows.
Date: 2 Dec 2026. Paths updated for the December package split; decisions unchanged.

## 0. Progress

| Phase | State |
|---|---|
| 0 — schema, chapter ownership, teacher recital scope | **done** (`d0a6cc5`) |
| 1 — accounts and open signup | **done** (`10bb19b`) |
| 2 — classrooms, invite links, roster, assignments | **done** (`659ef91`) |
| 3 — scoped views, teacher authoring, multi-class | **done** |
| 4 — hardening, rate limiting, docs | **done** |

Multi-class is explicit: `enrollments` has always been many-to-many, but the
home payload used to expose only the first class. Phase 3 adds
`HomeOut.classrooms`, picks the focus from the newest assignment across all
classes, and gives every chapter its own assignment. A student can join any
number of teachers' classes, and recitals stay with the chapter's owner.

The Phase 1 build changed one decision: teacher signup is **open**, not
invite-only. There is no `TEACHER_SIGNUP_CODE`. The code in this plan is the
**classroom code a teacher hands to a student**, never a teacher gate. Phase 1
does not ask for a code at signup; joining happens in Phase 2.

## 1. Why this is smaller than it sounds

The backend already has most of the shape:

| Piece | State today |
|---|---|
| `users.role` (`student` \| `teacher`) | exists, seeded only |
| `classrooms` with `teacher_id`, unique `join_code` | exists, seeded only |
| `enrollments` (unique student per class) | exists, seeded only |
| `assignments` (class → chapter) | exists, seeded only |
| `/api/teacher/*` reads | exists, scoped by class roster |
| JWT auth (`/login`, `/me`) | exists |
| Signup / account creation | **missing** |
| Teacher creates a class | **missing** (no POST) |
| Join a class by code or link | **missing** (`join_code` is displayed, never redeemed) |
| Chapter ownership / teacher tag | **missing** (chapters are global) |
| Teacher can see only her chapters' recitals | **missing** (sees all chapters of her students) |
| Teacher authoring path | **missing** (student uploads publish globally) |

So this is an **extension of the existing model**, not a new multi-tenant system.

## 2. Decisions (confirmed)

1. **Enrollment:** a classroom invite link **and** a short join code. No email provider in the stack, so links are copy/paste, not emailed. The teacher hands these to students; they are never a teacher-signup gate.
2. **Chapter ownership:** a chapter belongs to **one teacher** (`chapters.teacher_id`).
3. **Signup:** open for students **and** teachers. A new teacher account sees nothing until a student joins one of her classes, so the role choice is not a privilege boundary. (Superseded the earlier "invite-only" decision on 2 Dec 2026.)

## 3. The authorization rule (the heart of the feature)

Define one rule and use it everywhere. Two scopes compose:

**Content visibility** — who can *see and open* a chapter:

- `library` (seed content, `teacher_id IS NULL`): every signed-in user.
- `class` (teacher-authored): students enrolled in a class taught by `chapters.teacher_id`, plus that teacher.
- `personal` (student upload): only `created_by`.

**Teacher read scope** — which recitals a teacher may read:

> A teacher may read a session **iff** `session.chapter.teacher_id == teacher.id`
> **and** `session.student_id` is enrolled in one of that teacher's classes.

Consequences, stated plainly:

- The Hindi teacher sees Hindi recitals and nothing else, even when the same student recites Science in another class.
- A teacher cannot see a student who is not in one of her classes, even if that student recited her chapter.
- A student may belong to several teachers' classes. Each recital is attributed to the class that set the work (assignment first, then the chapter owner's class), and each teacher's view is filtered by chapter ownership.
- Library chapters (owner `NULL`) produce **no** teacher-visible recital. That is intentional: a teacher sees work she set. See §10 for the alternative.

The scope is resolved through `Chapter.teacher_id` + `Enrollment`, never through `session.classroom_id`. `session.classroom_id` is unreliable today because `serializers.current_classroom()` returns the student's *first* enrollment.

## 4. Data model changes

All additive. Schema changes go through Alembic (`api/alembic.ini`, `api/migrations/`); startup upgrades to head in `api/app/database.py:95-98` (`command.upgrade(_alembic_config(), "head")`). New tables are added as migrations rather than riding `Base.metadata.create_all`; new columns use the existing idempotent `PRAGMA table_info` + `ALTER TABLE` helper pattern in `api/app/database.py:107-125`, which now runs only once to adopt a pre-Alembic database.

### 4.1 `chapters` — ownership and visibility

```python
# api/app/database_models.py
teacher_id: Mapped[str | None] = mapped_column(
    ForeignKey("users.id"), nullable=True, index=True
)  # owner; NULL = library content
created_by: Mapped[str | None] = mapped_column(
    ForeignKey("users.id"), nullable=True, index=True
)  # uploader, for personal chapters
visibility: Mapped[str] = mapped_column(
    String(20), default="library"
)  # library | class | personal
```

New helper `_ensure_chapter_ownership_columns()` in `db.py`, called from `init_db()`:

```python
additions = {
    "teacher_id": "VARCHAR(64)",
    "created_by": "VARCHAR(64)",
    "visibility": "VARCHAR(20) DEFAULT 'library'",
}
```

Backfill: every existing row gets `visibility='library'`. The seed then sets ownership explicitly (see §4.5).

Why three columns rather than one `owner_id`: `teacher_id` is the scoping key and must be indexable and role-explicit; `created_by` keeps a student's personal upload private without pretending the student is a teacher; `visibility` is what the catalog query reads.

### 4.2 `classrooms` — invite link

Keep `join_code` (short, spoken, rotatable). Add one long link token per class:

```python
invite_token: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
invite_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
```

Stored plaintext on purpose: the teacher must be able to re-copy the link from the class page at any time. It is the same trust level as `join_code`, which is already stored plaintext and displayed. The token is 32 random bytes (`secrets.token_urlsafe(32)`), so it is not guessable; the code stays short but gets rate-limited (§6.5).

`invite_token` is `unique`, so `NULL` multiples are fine on SQLite.

### 4.3 `enrollments` — removal without losing history

```python
status: Mapped[str] = mapped_column(String(20), default="active")  # active | removed
source: Mapped[str] = mapped_column(String(20), default="join_code")  # join_code | link | seed
removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
```

Removing a student sets `status='removed'` and stamps `removed_at`; rows and sessions are kept for audit. Every roster query gains `Enrollment.status == "active"`. Re-joining flips the existing row back to `active` rather than inserting a duplicate (the `uq_enrollment` constraint stays).

### 4.4 `learning_sessions` — honest class attribution

No new column strictly required, but fix creation:

- `POST /api/sessions` accepts optional `classroom_id`; validate the student is actively enrolled.
- If absent, resolve with `classroom_for_chapter(db, user, chapter_id)`: the student's active class that has an active assignment for this chapter, else the earliest active enrollment.
- Validate `assignment_id` belongs to that classroom and is active (today it is trusted blindly, `sessions.py:131`).

This makes `session.classroom_id` trustworthy for display, without using it for authorization.

### 4.5 Seed changes

- Assign `chp-nutrition` to `usr-meera`, `visibility='class'`.
- Set the other demo chapters' owner per the demo decision in §10.
- Give `cls-7b` a deterministic `invite_token` (or generate and log it) so the demo link works.
- Keep `join_code="SUN-7B-24"` so the README and smoke test stay valid.
- Idempotent, like the rest of `seed.py`.

## 5. API surface

### 5.1 Auth — `api/app/routers/auth.py`

| Method | Path | Behaviour |
|---|---|---|
| `POST` | `/api/auth/register` | `{name, email, password, role, class_level?}` → `TokenResponse`, auto signed in. 201 on success, 409 on duplicate email, 400 on weak password or blank name. **No teacher code and no join code**; open to both roles. |
| `POST` | `/api/auth/login` | unchanged |
| `GET` | `/api/auth/me` | unchanged |

Password: minimum 8 characters, checked in the route so the error is a sentence
(`api/app/routers/auth.py`), using the existing Argon2 helper.

The teacher gate is deliberately removed. The mitigation is structural: a
teacher can read nothing until a student joins her class, and a student only
joins with a code she was given. Add signup rate limiting in Phase 4.

### 5.2 Classrooms — new `api/app/routers/classrooms.py`

Student-facing:

| Method | Path | Behaviour |
|---|---|---|
| `POST` | `/api/classes/join` | `{code}`, `{token}`, or `{classroom_id}`. 404 unknown/expired/revoked. Rejoining is idempotent: 200 with `already_member=True`, one enrollment row. Returns classroom summary. |
| `GET` | `/api/classes/mine` | classes the caller is actively enrolled in |

Teacher-facing (all require `role == teacher` and ownership):

| Method | Path | Behaviour |
|---|---|---|
| `POST` | `/api/teacher/classes` | create class; server generates unique `join_code`; returns class + invite link |
| `POST` | `/api/teacher/classes/{id}/rotate-code` | new `join_code` |
| `POST` | `/api/teacher/classes/{id}/invite` | generate/rotate `invite_token`, optional `expires_in_days` |
| `DELETE` | `/api/teacher/classes/{id}/invite` | revoke (null the token) |
| `POST` | `/api/teacher/classes/{id}/students` | `{email}`: add an existing student by email (fallback when a link is impractical). 404 if no such student, 409 if already enrolled. |
| `DELETE` | `/api/teacher/classes/{id}/students/{student_id}` | `status='removed'` |
| `POST` | `/api/teacher/classes/{id}/assignments` | `{chapter_id, title?, due_at?}`; chapter must be owned or library |
| `PATCH` | `/api/teacher/assignments/{id}` | toggle `active`, change `due_at` |

### 5.3 Teacher reads — tighten `api/app/routers/teacher.py`

Add one helper and use it in all five handlers:

```python
def _visible_chapter_ids(db: Session, user: User) -> list[str]:
    return list(db.scalars(select(Chapter.id).where(Chapter.teacher_id == user.id)))

def _active_student_ids(db: Session, user: User) -> list[str]:
    # Enrollment.status == "active" joined to Classroom.teacher_id == user.id
```

Every session query gains `.where(LearningSession.chapter_id.in_(visible_chapter_ids))`. `_access_session` also requires the chapter to be owned. Overview/class/student counts are computed from the filtered set.

New:

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/teacher/chapters` | the teacher's chapters with question count, assignment count, recitals count |
| `GET` | `/api/teacher/chapters/{id}/coverage` | per-question landed/missing counts across the roster (optional, Phase 3) |

`GET /api/teacher/students/{id}` stays 404 unless the student is actively enrolled in one of the caller's classes.

### 5.4 Content — `api/app/routers/chapter_catalog.py` + `materials.py`

- `home_out` chapter query becomes the visibility predicate:

```python
or_(
    Chapter.visibility == "library",
    and_(Chapter.visibility == "class",
         Chapter.teacher_id.in_(teacher_ids_for_student)),
    and_(Chapter.visibility == "personal",
         Chapter.created_by == user.id),
)
```

- `catalog._published_chapter` gains the same check, otherwise any authenticated user can open any chapter by id.
- `GET /api/subjects` hides subjects with no visible chapters.
- `materials/import`: teacher upload → `teacher_id=user.id, created_by=user.id, visibility='class'`; student upload → `teacher_id=None, created_by=user.id, visibility='personal'` (stops the current global leak at `materials.py:181`).
- Assignment chapter choice is restricted to `teacher_id == user.id OR visibility == 'library'`.

## 6. Frontend surface

Routes added to `app/src/App.tsx` (hand-rolled router; keep the same pattern):

| Path | Component | Audience |
|---|---|---|
| `/signup` | `SignupPage` | anonymous |
| `/join` | `JoinPage` (code entry) | anonymous or signed in |
| `/join/:token` | `JoinPage` (link) | anonymous or signed in |

Existing teacher routes keep their URLs. No new teacher route is required; invite and roster management live on `/teacher/classes/:id`.

### 6.1 `SignupPage` (built in Phase 1)

One viewport, one action.

- Fields: name, email, password, class level (students only).
- Role: a two-option segmented control (Student / Teacher), jade-on-paper, **not** gold.
- No invite-code field and no class-code field. Joining happens in Phase 2.
- Primary button: "Create account". Secondary text link: "I already have an account".
- Errors inline, sentence case: "That email is already in use."
- Satisfies the contract: no second action colour, no emoji, no Sparkles, 44px targets, 16px inputs, 320px width.

### 6.2 `JoinPage`

- `/join` accepts a typed code; `/join/:token` carries the long link token.
- If signed in: show the class name and one "Join this class" action.
- If signed out: show "Sign in to join" and "Create an account", keeping the token in `sessionStorage` so auth does not lose it.
- No public class preview by token: the class name is revealed only to a signed-in caller, so a leaked URL shows nothing.
- Join success → student home with the class attached; the pending token is cleared.

### 6.3 Teacher studio and class pages

- `TeacherStudioPage`: add a "Create class" action. The hero already has one primary slot; creation opens a modal, so the hero keeps a single gold button and the modal owns the confirm action.
- `TeacherClassPage`: add an "Invite" sheet with the link, the code, copy buttons, expiry, and revoke. Roster rows get "Remove".
- `TeacherStudentPage`: copy changes from "student in your class" to "student in your class" only when true; sessions list already comes pre-scoped from the API.
- `TeacherStudioPage`: add a "Your chapters" section listing owned chapters and their recital counts; this is where the Hindi teacher sees her stuff.
- Student home: when there is no classroom, show a quiet "Join a class" line; when there is one, show the class name (the data is already in `HomeOut.classroom`).
- Mount `ToastProvider` in `App.tsx` so copy-link/copy-code feedback is not silently dropped (`components/Toast.tsx` exists but is never mounted).

### 6.4 API client

Add to `app/src/lib/api.ts`: `registerRequest`, `joinClassRequest`, `myClassesRequest`, `createClassRequest`, `rotateCodeRequest`, `createInviteRequest`, `revokeInviteRequest`, `removeStudentRequest`, `createAssignmentRequest`, `teacherChaptersRequest`. Extend `ApiUser` only if the response shape changes (it should not).

`app/src/lib/auth.tsx`: add `signUp(...)`, otherwise unchanged. `signOut` stays client-side.

### 6.5 Rate limiting

No Redis, no gateway. `api/app/rate_limit.py` is a module-level sliding window:

- `register` — 30 per client IP per 10 minutes. Generous on purpose: a class may
  sign up through one school NAT.
- `join` — 10 per **account** per 10 minutes. Keying by IP would punish that same
  classroom; keying by student still stops code guessing.
- `RATE_LIMIT_WINDOW_SECONDS=600`; a limit of 0 disables the bucket.

It resets on restart and is per worker. That is honest for a single container;
a multi-replica deploy would need a shared store. Says so in the README.

## 7. Work plan

Estimates assume one developer, tests included.

### Phase 0 — schema and the scope rule (1.5 days) — **done**

1. `models.py`: `chapters.teacher_id/created_by/visibility`; `classrooms.invite_token/invite_expires_at`; `enrollments.status/source/removed_at`.
2. `db.py`: three `_ensure_*` helpers called from `init_db()`, idempotent.
3. `seed.py`: ownership, visibility, invite token, `source='seed'`.
4. `teacher.py`: chapter-ownership + active-enrollment scope applied to all five reads and `_access_session`.
5. `catalog.py` / `serializers.home_out`: visibility predicate.
6. `sessions.py`: `classroom_for_chapter`, explicit/derived `classroom_id`, validate `assignment_id`.
7. Tests: `test_teacher_scope.py`, `test_schema_migrations.py`; `test_teacher.py` updated.
8. Verified: demo teacher still sees her class; smoke 7/7.

### Phase 1 — accounts (1 day) — **done**

9. ~~`Settings.teacher_signup_code`~~ — removed by the 2 Dec decision.
10. `POST /api/auth/register`, open to both roles, password rules, 409 on duplicate.
11. `SignupPage`, `/signup` route, `signUp` in the auth context, login-page link.
12. Tests: `test_signup.py` (both roles, duplicate, short password, blank name, invalid email, re-login).

### Phase 2 — classrooms and invites (2 days) — **done**

13. `routers/classrooms.py`: join, mine, create, rotate code, invite, revoke, add/remove student, create/patch assignment.
14. Server-side code generation with a collision retry loop (`generate_join_code`).
15. `JoinPage` + `/join` and `/join/:token`; the pending token survives sign-in and sign-up in the same tab.
16. Teacher create-class modal; invite sheet; roster remove; assign form. `ToastProvider` is now mounted.
17. `GET /api/teacher/chapters` exists early because the assign form needs it.
18. Tests: `test_classrooms.py` (code join, link join, expired, revoked, double join, teacher cannot join, non-owner isolation, add by email, removal + re-join, assignment limits).

### Phase 3 — scoped views, authoring, multi-class (1.5 days) — **done**

19. `GET /api/teacher/chapters` now also reports `owned`, `assignment_count` and `recital_count`.
20. Teacher content upload reuses `materials.extract/import` with the teacher stamp; `/teacher/upload` renders the same page with teacher copy, and returns to the studio after import.
21. Studio "Your chapters" section lists owned chapters with question, assignment and recital counts, plus "Add a chapter". The class assignment picker still offers owned + library chapters.
22. Multi-class: `HomeOut.classrooms`, focus from the newest assignment across classes, per-chapter assignment, and a "Join another class" link on the student home.
23. Copy pass: "your chapters", class names and teacher names on the home.

Not built: per-question coverage aggregation (`GET /api/teacher/chapters/{id}/coverage`). It is an addition, not a prerequisite.

### Phase 4 — hardening and definition of done (1 day) — **done**

23. In-process limiter: registration 30/IP, joining 10/account, 10-minute window; `Retry-After` on 429.
24. `Referrer-Policy: no-referrer` and `X-Content-Type-Options: nosniff` on every response. Invite tokens are no longer exposed as referrers.
25. Edge states verified: expired/revoked/unknown invite, removed student and re-join, student in two classes, 320px join/signup, 200% text on signup and class page, reduced motion (no new motion), muted (no new sound).
26. Removed stale "English only" copy on the student home.
27. `pytest`, `npm run build`, `smoke.py`, and the UI audit all pass; README and `.env.example` document the limits and the referrer policy.

Login is rate-limited: `api/app/routers/auth.py:76-80` calls `check_rate_limit("login", f"{email}:{client_key(request)}", get_settings().login_rate_limit)`. A per-account failure counter would still be the next step if this leaves the demo.

Total: ~7 working days.

## 8. Files to touch

Backend:

- `api/app/database_models.py` — three models gain columns.
- `api/app/database.py` — additive ALTER helpers.
- `api/app/seed.py` — ownership, visibility, invite token.
- `api/app/routers/auth.py` — register.
- `api/app/routers/classrooms.py` — new.
- `api/app/routers/teacher.py` — scope helpers + read filtering + new reads.
- `api/app/routers/chapter_catalog.py` — visibility.
- `api/app/routers/materials.py` — ownership stamping.
- `api/app/routers/sessions.py` — class attribution + assignment validation.
- `api/app/api_serializers.py` — `home_out` predicate, `current_classroom` → active enrollments.
- `api/app/api_schemas.py` — `RegisterRequest`, classroom/invite/assignment DTOs.
- `api/app/main.py` — register the new router.
- `api/app/auth_security.py` — `generate_join_code`, `generate_invite_token`, constant-time compare.
- `api/tests/` — signup, classrooms, scope; update `test_teacher.py`.

Frontend:

- `app/src/App.tsx` — two routes, mount toast.
- `app/src/pages/SignupPage.tsx` — new.
- `app/src/pages/JoinPage.tsx` — new.
- `app/src/pages/LoginPage.tsx` — link to signup.
- `app/src/pages/TeacherStudioPage.tsx` — create class, your chapters.
- `app/src/pages/TeacherClassPage.tsx` — invite sheet, remove student, assign.
- `app/src/pages/StudentHomePage.tsx` — class line / join prompt.
- `app/src/lib/api.ts` — new requests and DTOs.
- `app/src/lib/auth.tsx` — `signUp`.
- `app/src/styles.css` — only if a new element cannot reuse `.studio-*`, `.button`, `.field`.

## 9. Tests that must exist before this is done

| Test | Asserts |
|---|---|
| student register + login | 201, token works on `/api/auth/me` |
| duplicate email | 409 |
| teacher register, no code | 201, `role='teacher'`, empty studio |
| blank name / short password | 400 with a sentence |
| create class | teacher 200, student 403 |
| join by code / link | enrollment created, appears in `/api/classes/mine` |
| join expired / revoked / unknown | 404 |
| join twice | 200 with `already_member=True`, single enrollment row |
| remove + re-join | status flips, no duplicate row |
| tenant leak: teacher B reads A's class/student/session | 404 |
| chapter scope: A's student recites B's chapter | invisible to A, visible to B |
| library chapter recital | invisible to every teacher |
| home visibility | library + own-teacher class chapters only; personal upload private |
| assignment mismatch | `POST /api/sessions` rejects another class's assignment |
| migration | `init_db()` twice on a pre-change DB adds columns once |

## 10. Decisions I need you to confirm (defaults chosen)

1. **Seed ownership / demo.** Strict chapter ownership means the demo only *shows* scoping with two teachers. Default: Meera owns `chp-nutrition`; add a second demo teacher (Hindi/Marathi) and re-own those two chapters; update the README table to three accounts. If you want to keep exactly two demo accounts, assign all three chapters to Meera and accept that scoping is only demonstrable through the API/tests.
2. **Library chapters.** Default: unowned library content produces no teacher-visible recital. Alternative: a teacher also sees recitals of library chapters she has assigned to her class. The alternative is friendlier for shared NCERT content but blurs "only my chapters".
3. **Teacher signup code — resolved.** Open signup for both roles; no code. The code is the classroom code a teacher hands to students (Phase 2).

## 11. Risks

- **Tightening teacher reads can empty the demo UI.** Mitigated by assigning seed chapters in Phase 0 and re-running the smoke test.
- **No FK enforcement on SQLite.** Orphaned enrollments are possible if a user is deleted; no delete path exists, but roster queries must join through `User` anyway.
- **`session.classroom_id` is currently the first enrollment.** Fixed at creation in Phase 0; any code still reading it for authorization is replaced by the chapter/roster join.
- **Open teacher signup is an abuse surface.** Anyone can register as a teacher, but sees no students until one joins, and joining requires a code. Mitigation: signup and join rate limiting in Phase 4.
- **Short join codes are brute-forceable.** Mitigated by the in-process rate limiter and by preferring the long link token.
- **Invite tokens in URLs leak via referrer.** Set `Referrer-Policy: no-referrer` for the app or pass the token in the fragment.
- **No email.** No verification, no password reset, no emailed invites. Password reset stays out of scope; say so in the README rather than half-building it.
- **Single-role accounts.** A teacher cannot also be a student. That is the current product model and this plan keeps it; a dual-role user would need a role table and is not worth it now.
