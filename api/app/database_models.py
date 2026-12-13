from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def new_id(prefix: str = "") -> str:
    value = uuid4().hex
    return f"{prefix}-{value}" if prefix else value


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("usr"))
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="student")  # student | teacher
    avatar_tone: Mapped[str] = mapped_column(String(20), default="teal")
    class_level: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # The student's content track: en, hinglish, hi or mr. Null means the
    # account predates the preference and still sees every visible chapter.
    primary_language: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Legacy/unused: kept mapped because the DB column is NOT NULL without a
    # server default (dropping the mapping would break inserts). The real
    # streak is computed from activity_days (tutor/pedagogy/streak.py).
    streak: Mapped[int] = mapped_column(Integer, default=0)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ActivityDay(Base):
    """One row per user per local day with a completed lesson.

    ``local_date`` is the completion moment (stored UTC) rendered in the
    app timezone. The composite PK is the dedupe: same-day repeats insert
    OR IGNORE against it.
    """

    __tablename__ = "activity_days"

    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id"), primary_key=True
    )
    local_date: Mapped[date] = mapped_column(Date, primary_key=True)


class Classroom(Base):
    __tablename__ = "classrooms"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("cls"))
    name: Mapped[str] = mapped_column(String(120))
    class_level: Mapped[str] = mapped_column(String(30))
    subject: Mapped[str] = mapped_column(String(80))
    join_code: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    # The link token is a long-lived, unguessable alternative to the spoken
    # join code. It is stored in the clear for the same reason join_code is:
    # the teacher must be able to copy the link again from the class page.
    invite_token: Mapped[str | None] = mapped_column(
        String(64), unique=True, nullable=True, index=True
    )
    invite_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("classroom_id", "student_id", name="uq_enrollment"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("enr"))
    classroom_id: Mapped[str] = mapped_column(ForeignKey("classrooms.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | removed
    source: Mapped[str] = mapped_column(String(20), default="join_code")  # join_code | link | seed
    removed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("sub"))
    name: Mapped[str] = mapped_column(String(80))
    code: Mapped[str] = mapped_column(String(20), unique=True)
    class_level: Mapped[str] = mapped_column(String(30))
    is_language: Mapped[bool] = mapped_column(Boolean, default=False)
    configurable: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Chapter(Base):
    __tablename__ = "chapters"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("chp"))
    subject_id: Mapped[str] = mapped_column(ForeignKey("subjects.id"), index=True)
    class_level: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(160))
    summary: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str] = mapped_column(String(20), default="en")
    ncert_ref: Mapped[str | None] = mapped_column(String(160), nullable=True)
    emoji: Mapped[str] = mapped_column(String(16), default="")
    published: Mapped[bool] = mapped_column(Boolean, default=True)
    # Content is scoped by its owner. `visibility` decides who may read it:
    # library = everyone, class = the owner teacher's students, personal = the
    # student who uploaded it. A library chapter has no teacher_id.
    teacher_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    created_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    visibility: Mapped[str] = mapped_column(String(20), default="library")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # The textbook pages of an upload, assembled in reading order. This is the
    # source of truth that handwritten notes are corrected against; None for
    # chapters seeded without textbook pages.
    textbook_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # prose | poem for uploaded chapters; drives recitation unit splitting.
    content_kind: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Word-meaning pairs (shabdarth / gloss boxes) as {"word", "meaning"} dicts.
    glossary: Mapped[list | None] = mapped_column(JSON, nullable=True, default=list)

    subject: Mapped[Subject] = relationship()
    questions: Mapped[list[Question]] = relationship(
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="Question.number",
    )


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("q"))
    chapter_id: Mapped[str] = mapped_column(ForeignKey("chapters.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(30), default="recall")
    # Which chapter section owns the row (questions | units | curveball |
    # speech). Sections share kind values (curveball and recitation are both
    # kind=recite), so section replace must key off this, not kind. Empty on
    # legacy/seed rows: derive from kind+prompt (see import_apply).
    section: Mapped[str] = mapped_column(String(20), default="")
    prompt: Mapped[str] = mapped_column(Text)
    # The English original, kept when the canonical prompt is recanonicalized
    # to another chapter language; English has no variant field of its own.
    prompt_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_hi: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_hinglish: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_mr: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_answer: Mapped[str] = mapped_column(Text)
    recall_chunks: Mapped[list] = mapped_column(JSON, default=list)
    key_points: Mapped[list] = mapped_column(JSON, default=list)
    # Required-word bag for slot correction; None means derive from the answer
    # and key_points at runtime. Recall questions only (comparisons stay None).
    required_words: Mapped[list | None] = mapped_column(JSON, nullable=True, default=None)
    traps: Mapped[list] = mapped_column(JSON, default=list)
    follow_up: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Who owns this row, and which authored revision it holds. The content sync
    # may update a seed row; a teacher edit or an uploaded chapter is never
    # overwritten by it. Default 0 means "unknown/legacy" and is eligible for
    # the first sync.
    origin: Mapped[str] = mapped_column(String(20), default="seed")
    content_version: Mapped[int] = mapped_column(Integer, default=0)

    chapter: Mapped[Chapter] = relationship(back_populates="questions")
    edits: Mapped[list[QuestionEdit]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )


class TTSAsset(Base):
    """One pre-synthesized line of tutor speech.

    The row is content-addressed: the cache key hashes the exact text plus the
    voice, model and pace, so the same line is stored once no matter how many
    chapters or sessions say it. `words` holds the canonical v2 envelope
    (``schema/unit/epoch/end/duration_ms/text_sha256/token_count/words``),
    which is what lets the app replay a single word from the stored clip
    instead of synthesizing it again.
    """

    __tablename__ = "tts_assets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("tts"))
    cache_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    text: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(20), index=True)
    voice: Mapped[str] = mapped_column(String(80))
    model: Mapped[str] = mapped_column(String(60))
    pace: Mapped[float] = mapped_column(Float, default=1.0)
    object_key: Mapped[str] = mapped_column(String(255))
    storage_backend: Mapped[str] = mapped_column(String(20), default="local")
    media_type: Mapped[str] = mapped_column(String(40), default="audio/wav")
    sample_rate: Mapped[int] = mapped_column(Integer, default=24000)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    byte_size: Mapped[int] = mapped_column(Integer, default=0)
    words: Mapped[dict] = mapped_column(JSON, default=dict)
    # "stt-nova3-v1" when the marks came from recognizing the clip, or
    # "envelope-v1" when they came from the local PCM estimate. The backfill
    # uses this to skip rows it has already aligned. It is the only provider
    # label in the storage shape.
    marks_source: Mapped[str] = mapped_column(String(32), default="envelope-v1")
    # 1 = legacy ``[{i,w,s,e}]`` list, 2 = the canonical envelope. The read
    # path upgrades lazily; the CLI rewrites legacy rows in place.
    marks_schema: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="ready")  # ready | failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("asg"))
    classroom_id: Mapped[str] = mapped_column(ForeignKey("classrooms.id"), index=True)
    chapter_id: Mapped[str] = mapped_column(ForeignKey("chapters.id"), index=True)
    title: Mapped[str] = mapped_column(String(180))
    instructions: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LearningSession(Base):
    __tablename__ = "learning_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("ses"))
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    # NULL on review sessions (kind="review", migration 0010): a review set
    # snapshots questions across chapters, so no single chapter owns it.
    chapter_id: Mapped[str | None] = mapped_column(
        ForeignKey("chapters.id"), nullable=True, index=True
    )
    classroom_id: Mapped[str | None] = mapped_column(ForeignKey("classrooms.id"), nullable=True)
    assignment_id: Mapped[str | None] = mapped_column(ForeignKey("assignments.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | completed
    language: Mapped[str] = mapped_column(String(20), default="en")
    current_question_index: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    xp_earned: Mapped[int] = mapped_column(Integer, default=0)
    # What the session actually cost, in rupees, with the per-minute rate. It
    # is written once when the socket closes so the price of a lesson is a
    # measured number rather than an estimate from a pricing page.
    cost: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # chapter | review. Review rows carry scope/minutes (migration 0009)
    # and a NULL chapter_id (migration 0010); chapter rows read `chapter`.
    kind: Mapped[str] = mapped_column(
        String(20), default="chapter", server_default="chapter"
    )
    review_scope: Mapped[str | None] = mapped_column(String(20), nullable=True)  # mix|subject|chapter
    review_scope_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    review_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)


class QuestionProgress(Base):
    __tablename__ = "question_progress"
    __table_args__ = (UniqueConstraint("session_id", "question_id", name="uq_session_question"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("prg"))
    session_id: Mapped[str] = mapped_column(ForeignKey("learning_sessions.id"), index=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), index=True)
    stage: Mapped[str] = mapped_column(String(20), default="ask")  # ask | collect | complete
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    landed_labels: Mapped[list] = mapped_column(JSON, default=list)
    missing_labels: Mapped[list] = mapped_column(JSON, default=list)
    # Per-point state for the live rail and the report: correct | near | wrong
    # | missing. `landed_labels` stays the authoritative list of green points.
    chunk_states: Mapped[dict] = mapped_column(JSON, default=dict)
    # How many times the tutor has asked for one point's exact words.
    correction_tries: Mapped[dict] = mapped_column(JSON, default=dict)
    complete: Mapped[bool] = mapped_column(Boolean, default=False)
    # 0-based order of this question inside its session. NULL on rows created
    # before session creation started stamping it; readers fall back to
    # Question.number (see app/session_questions.py).
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class QuestionReviewState(Base):
    """Spaced-review schedule for one (student, question) pair.

    Written once per finalized session that practised the question, by the
    ladder in ``tutor/pedagogy/review_state.py``. There is no state row for a
    question the student has never practised, so absence means "not due".
    """

    __tablename__ = "question_review_states"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "question_id", name="uq_review_state_student_question"
        ),
        Index(
            "ix_question_review_states_student_next_due",
            "student_id",
            "next_due_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("rev"))
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), index=True)
    next_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    interval_days: Mapped[int] = mapped_column(Integer, default=1)
    repetitions: Mapped[int] = mapped_column(Integer, default=0)
    lapses: Mapped[int] = mapped_column(Integer, default=0)
    last_practised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_clean_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_outcome: Mapped[str] = mapped_column(String(20), default="practice")  # clean|partial|practice
    last_session_id: Mapped[str] = mapped_column(ForeignKey("learning_sessions.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class SessionAudio(Base):
    """One recorded segment of a student's microphone audio.

    A session can reconnect, so each WebSocket run produces its own segment
    instead of overwriting a single object.
    """

    __tablename__ = "session_audio"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("aud"))
    session_id: Mapped[str] = mapped_column(ForeignKey("learning_sessions.id"), index=True)
    object_key: Mapped[str] = mapped_column(String(512), unique=True)
    storage_backend: Mapped[str] = mapped_column(String(20), default="r2")  # r2 | local
    content_type: Mapped[str] = mapped_column(String(80), default="audio/wav")
    byte_size: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    sample_rate: Mapped[int] = mapped_column(Integer, default=16000)
    channels: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="uploading")  # uploading | stored | pending | failed | deleted
    track: Mapped[str] = mapped_column(String(20), default="mic", server_default="mic")  # mic | assistant | mix
    question_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    question_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Turn(Base):
    __tablename__ = "turns"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("trn"))
    session_id: Mapped[str] = mapped_column(ForeignKey("learning_sessions.id"), index=True)
    question_id: Mapped[str | None] = mapped_column(ForeignKey("questions.id"), nullable=True)
    speaker: Mapped[str] = mapped_column(String(20))  # student | assistant | system
    kind: Mapped[str] = mapped_column(String(20), default="final")
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SessionArtifact(Base):
    """A labelled file produced by a session: transcript, mixed audio, export.

    The object key is date-partitioned and carries class/student labels, so a
    bucket listing is readable without joining the database. The label is the
    human string used in reports ("Class 7 · Aryan · 30 Nov 2026 · Nutrition in
    Plants").
    """

    __tablename__ = "session_artifacts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("art"))
    session_id: Mapped[str] = mapped_column(ForeignKey("learning_sessions.id"), index=True)
    kind: Mapped[str] = mapped_column(String(30), default="transcript")  # transcript | mixed_audio | export
    label: Mapped[str] = mapped_column(String(255), default="")
    object_key: Mapped[str] = mapped_column(String(512), unique=True)
    content_type: Mapped[str] = mapped_column(String(80), default="application/json")
    storage_backend: Mapped[str] = mapped_column(String(20), default="r2")
    byte_size: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="stored")  # stored | pending | failed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MaterialImage(Base):
    """One photographed page uploaded for question extraction.

    The original is kept under its own R2 prefix even before a chapter exists,
    so a failed extraction can be retried without asking the child to find the
    notebook again.
    """

    __tablename__ = "material_images"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("img"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    chapter_id: Mapped[str | None] = mapped_column(
        ForeignKey("chapters.id"), nullable=True, index=True
    )
    upload_id: Mapped[str] = mapped_column(String(64), index=True)
    object_key: Mapped[str] = mapped_column(String(512), unique=True)
    content_type: Mapped[str] = mapped_column(String(80), default="image/jpeg")
    storage_backend: Mapped[str] = mapped_column(String(20), default="r2")
    byte_size: Mapped[int] = mapped_column(Integer, default=0)
    original_name: Mapped[str] = mapped_column(String(255), default="")
    # Position within one upload (1-based, matching the stored page order),
    # the verbatim vision transcript, and the segregation verdict:
    # textbook | notes | stray | unknown. `discarded` pages are kept for audit
    # but excluded from the chapter the teacher publishes.
    page_index: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    page_kind: Mapped[str | None] = mapped_column(String(20), nullable=True, default="unknown")
    discarded: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=False)
    # Lesson slug assigned during segregation when one dump spans chapters.
    chapter_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UploadJob(Base):
    """One background textbook/notes extraction, polled by the upload UI.

    The synchronous extract endpoint stays for small uploads; large mixed
    dumps (textbook + notes, dozens of pages) run here so the teacher is not
    staring at a spinner for minutes. `result` holds the ExtractOut payload
    once the job finishes.
    """

    __tablename__ = "upload_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("job"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    upload_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|running|done|failed
    stage: Mapped[str] = mapped_column(String(40), default="")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class ChapterSubmission(Base):
    """A student's upload aimed at a published chapter, awaiting review.

    The payload is the full import request the student built in review;
    nothing goes live until the chapter's teacher approves it (applying it
    through the same import path, append by default per section).
    """

    __tablename__ = "chapter_submissions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("subm"))
    chapter_id: Mapped[str] = mapped_column(ForeignKey("chapters.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("obs"))
    session_id: Mapped[str] = mapped_column(ForeignKey("learning_sessions.id"), index=True)
    question_id: Mapped[str | None] = mapped_column(ForeignKey("questions.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))  # landed | missing | misconception
    label: Mapped[str] = mapped_column(String(180))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class QuestionEdit(Base):
    """One applied edit-by-instruction on a question.

    The audit row keeps the teacher's instruction, whether it was dictated,
    and the full before/after content snapshots, so a suggestion that added
    new wording (``override``) can be told apart from one the teacher only
    claimed needed it (``override_claimed``).
    """

    __tablename__ = "question_edits"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("qed"))
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), index=True)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    instruction: Mapped[str] = mapped_column(Text)
    input_kind: Mapped[str] = mapped_column(String(20))  # text | dictated
    override: Mapped[bool] = mapped_column(Boolean, default=False)
    override_claimed: Mapped[bool] = mapped_column(Boolean, default=False)
    before: Mapped[dict] = mapped_column(JSON)
    after: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    question: Mapped[Question] = relationship(back_populates="edits")
