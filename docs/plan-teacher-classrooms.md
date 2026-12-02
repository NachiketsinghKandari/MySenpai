# Plan: real student/teacher accounts, classrooms, and teacher-scoped recitals

Status: proposed, not implemented.
Date: 2 Dec 2026.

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

1. **Enrollment:** invite link **and** join code. No email provider in the stack, so links are copy/paste, not emailed.
2. **Chapter ownership:** a chapter belongs to **one teacher** (`chapters.teacher_id`).
3. **Signup:** students self-serve; teacher signup is **invite-only**.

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
- Library chapters (owner `NULL`) produce **no** teacher-visible recital. That is intentional: a teacher sees work she set. See §10 for the alternative.

The scope is resolved through `Chapter.teacher_id` + `Enrollment`, never through `session.classroom_id`. `session.classroom_id` is unreliable today because `serializers.current_classroom()` returns the student's *first* enrollment.

## 4. Data model changes

All additive. There is no migration runner; new tables ride `Base.metadata.create_all`, new columns use the existing idempotent `PRAGMA table_info` + `ALTER TABLE` helper pattern in `api/app/db.py:67-149`.

### 4.1 `chapters` — ownership and visibility

```python
# api/app/models.py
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
| `POST` | `/api/auth/register` | `{name, email, password, role, class_level?, teacher_code?, join_code?}` → `TokenResponse`, auto signed in. 409 on duplicate email, 403 on wrong/missing teacher code, 400 on weak password. |
| `POST` | `/api/auth/login` | unchanged |
| `GET` | `/api/auth/me` | unchanged |

Teacher gate: allowed if **no teacher exists yet** (bootstrap, matters when `SEED_DEMO=false`) **or** `teacher_code` matches `Settings.teacher_signup_code` (new, default `None` = disabled). Students are always open.

Password: minimum 8 characters, matching the existing Argon2 helper in `security.py`.

### 5.2 Classrooms — new `api/app/routers/classrooms.py`

Student-facing:

| Method | Path | Behaviour |
|---|---|---|
| `POST` | `/api/classes/join` | `{code}`, `{token}`, or `{classroom_id}`. 404 unknown/expired/revoked, 409 already active. Returns classroom summary. |
| `GET` | `/api/classes/mine` | classes the caller is actively enrolled in |

Teacher-facing (all require `role == teacher` and ownership):

| Method | Path | Behaviour |
|---|---|---|
| `POST` | `/api/teacher/classes` | create class; server generates unique `join_code`; returns class + invite link |
| `POST` | `/api/teacher/classes/{id}/rotate-code` | new `join_code` |
| `POST` | `/api/teacher/classes/{id}/invite` | generate/rotate `invite_token`, optional `expires_in_days` |
| `DELETE` | `/api/teacher/classes/{id}/invite` | revoke (null the token) |
| `POST` | `/api/teacher/classes/{id}/students/{student_id}` | add an existing student by email (fallback when a link is impractical) |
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

### 5.4 Content — `api/app/routers/catalog.py` + `materials.py`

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

### 6.1 `SignupPage`

One viewport, one gold action.

- Fields: name, email, password, class level.
- Role: a two-option segmented control (Student / Teacher), jade-on-paper, **not** gold.
- Teacher adds an invite-code field; student adds an optional "Class code" field.
- Primary gold button: "Create account". Secondary text link: "I already have an account".
- Errors inline, sentence case: "That email is already in use.", "Ask your school for the teacher code."
- Satisfies the contract: no second gold element, no emoji, no Sparkles, 44px targets, 16px inputs, 320px width.

### 6.2 `JoinPage`

- `GET /join/:token`: if signed in, show the class name and one gold "Join this class". If signed out, show the class name (fetched from a public, non-sensitive preview endpoint or the code itself) with "Create an account" and "Sign in", preserving the token.
- Token is kept in component state and `sessionStorage` so a refresh does not lose it; cleared after a successful join.
- Join success → student home with the class attached.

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

No Redis, no gateway. Add a small in-process limiter for `POST /api/auth/register` and `POST /api/classes/join` (per-IP, e.g. 10 attempts / 10 minutes, a dict with timestamps). It resets on restart and is per-worker; that is honest for a single-container deploy and is enough to make 8-character codes non-brute-forceable. Note it in the README's deploy section.

## 7. Work plan

Estimates assume one developer, tests included.

### Phase 0 — schema and the scope rule (1.5 days)

1. `models.py`: `chapters.teacher_id/created_by/visibility`; `classrooms.invite_token/invite_expires_at`; `enrollments.status/source/removed_at`.
2. `db.py`: two `_ensure_*` helpers called from `init_db()`, idempotent.
3. `seed.py`: ownership, visibility, invite token, `source='seed'`.
4. `teacher.py`: `_visible_chapter_ids` + `_active_student_ids`; apply to all five reads and `_access_session`.
5. `catalog.py` / `serializers.home_out`: visibility predicate.
6. `sessions.py`: `classroom_for_chapter`, explicit/derived `classroom_id`, validate `assignment_id`.
7. Tests: `test_teacher_scope.py` (two teachers, cross-recital invisibility, library recitals invisible, removed enrollments excluded); update `test_teacher.py` for the tightened scope.
8. Verify the demo teacher still sees her class after the seed change.

### Phase 1 — accounts (1 day)

9. `Settings.teacher_signup_code` + `.env.example` docs.
10. `POST /api/auth/register` with the teacher gate and password rules.
11. `SignupPage`, `/signup` route, `signUp` in the auth context, login-page link.
12. Tests: `test_signup.py` (student, duplicate, weak password, teacher without code, teacher with code, bootstrap when no teachers exist, login after register).

### Phase 2 — classrooms and invites (2 days)

13. `routers/classrooms.py`: join, mine, create, rotate code, invite, revoke, add/remove student, create/patch assignment.
14. Server-side code generation with a collision retry loop.
15. `JoinPage` + `/join` and `/join/:token`; pending-token resume across sign-in/sign-up.
16. Teacher create-class modal; invite sheet; roster remove; assign form.
17. Mount `ToastProvider`.
18. Tests: `test_classrooms.py` (code join, link join, expired, revoked, double join, student cannot create a class, non-owner cannot read another class, assignment validation, removal + re-join).

### Phase 3 — scoped views and authoring (1.5 days)

19. `GET /api/teacher/chapters` (+ optional coverage endpoint).
20. Teacher content upload: reuse `materials.extract/import` with teacher stamping; add an "Add a chapter" entry on the studio that points at the existing upload flow in teacher mode.
21. Studio "Your chapters" section; class page assignment chapter picker limited to owned/library.
22. Copy pass: "your chapters", "students in this class", invite wording (no "classroom" as a second noun for class).

### Phase 4 — hardening and definition of done (1 day)

23. Rate limiter; `Referrer-Policy: no-referrer` on join responses or use a fragment; invite expiry copy.
24. Edge states: expired invite, removed student, student in two classes, 320px signup, 200% text, reduced motion, muted.
25. `cd api && pytest -q`; `cd app && npm run build`; `python3 scripts/smoke.py`; screenshots at 390/1440; `node .opencode/skills/interface-craft/scripts/audit-ui.mjs`.
26. README: demo accounts table, teacher signup env var, invite flow, and the changed scope rule.

Total: ~7 working days.

## 8. Files to touch

Backend:

- `api/app/models.py` — three models gain columns.
- `api/app/db.py` — additive ALTER helpers.
- `api/app/seed.py` — ownership, visibility, invite token.
- `api/app/routers/auth.py` — register.
- `api/app/routers/classrooms.py` — new.
- `api/app/routers/teacher.py` — scope helpers + read filtering + new reads.
- `api/app/routers/catalog.py` — visibility.
- `api/app/routers/materials.py` — ownership stamping.
- `api/app/routers/sessions.py` — class attribution + assignment validation.
- `api/app/serializers.py` — `home_out` predicate, `current_classroom` → active enrollments.
- `api/app/schemas.py` — `RegisterRequest`, classroom/invite/assignment DTOs.
- `api/app/config.py` — `teacher_signup_code`.
- `api/app/main.py` — register the new router.
- `api/app/security.py` — `generate_join_code`, `generate_invite_token`, constant-time compare.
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
| student register + login | 200, token works on `/api/auth/me` |
| duplicate email | 409 |
| teacher without code | 403 |
| teacher with code | 200, `role='teacher'` |
| teacher bootstrap | allowed only when zero teachers |
| create class | teacher 200, student 403 |
| join by code / link | enrollment created, appears in `/api/classes/mine` |
| join expired / revoked / unknown | 404 |
| join twice | 409, single enrollment row |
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
3. **Teacher signup code.** Default: `TEACHER_SIGNUP_CODE` is unset, so teacher signup works only for the very first teacher (bootstrap) or when an operator sets the code. The demo teacher covers the keyless path.

## 11. Risks

- **Tightening teacher reads can empty the demo UI.** Mitigated by assigning seed chapters in Phase 0 and re-running the smoke test.
- **No FK enforcement on SQLite.** Orphaned enrollments are possible if a user is deleted; no delete path exists, but roster queries must join through `User` anyway.
- **`session.classroom_id` is currently the first enrollment.** Fixed at creation in Phase 0; any code still reading it for authorization is replaced by the chapter/roster join.
- **Short join codes are brute-forceable.** Mitigated by the in-process rate limiter and by preferring the long link token.
- **Invite tokens in URLs leak via referrer.** Set `Referrer-Policy: no-referrer` for the app or pass the token in the fragment.
- **No email.** No verification, no password reset, no emailed invites. Password reset stays out of scope; say so in the README rather than half-building it.
- **Single-role accounts.** A teacher cannot also be a student. That is the current product model and this plan keeps it; a dual-role user would need a role table and is not worth it now.
