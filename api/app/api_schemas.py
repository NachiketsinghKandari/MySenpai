from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.tutor.language.preference import PRIMARY_LANGUAGES

# One source for the app-language codes: the preference module owns the tuple.
PrimaryLanguage = Literal[*PRIMARY_LANGUAGES]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class RegisterRequest(BaseModel):
    """Open signup for both roles.

    A teacher account sees nothing until a student joins one of her classes, so
    the role choice is not a privilege boundary by itself. Password length is
    checked in the route to return a sentence, not a Pydantic field error.
    """

    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    role: Literal["student", "teacher"] = "student"
    class_level: str | None = Field(default=None, max_length=30)
    primary_language: PrimaryLanguage | None = None


class UpdateProfileRequest(BaseModel):
    primary_language: PrimaryLanguage


class UserOut(ORMModel):
    id: str
    name: str
    email: str
    role: str
    avatar_tone: str
    class_level: str | None = None
    primary_language: str | None = None
    streak_weeks: int
    this_week_days: int
    xp: int


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class ClassroomOut(ORMModel):
    id: str
    name: str
    class_level: str
    subject: str
    join_code: str
    teacher_id: str


class MyClassOut(BaseModel):
    id: str
    name: str
    class_level: str
    subject: str
    teacher_name: str


class JoinClassRequest(BaseModel):
    code: str | None = Field(default=None, max_length=40)
    token: str | None = Field(default=None, max_length=128)


class ClassroomJoined(BaseModel):
    classroom: MyClassOut
    already_member: bool = False


class CreateClassRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    class_level: str = Field(default="Class 7", max_length=30)
    subject: str = Field(min_length=2, max_length=80)


class TeacherClassCreated(BaseModel):
    classroom: ClassroomOut
    invite_path: str
    invite_expires_at: datetime | None = None


class JoinCodeOut(BaseModel):
    join_code: str


class InviteOut(BaseModel):
    join_code: str
    invite_path: str | None = None
    invite_expires_at: datetime | None = None


class CreateInviteRequest(BaseModel):
    expires_in_days: int | None = Field(default=None, ge=1, le=365)


class AddStudentRequest(BaseModel):
    email: EmailStr


class AddedStudentOut(BaseModel):
    student_id: str
    name: str
    email: str


class RemovedStudentOut(BaseModel):
    removed: str


class CreateAssignmentRequest(BaseModel):
    chapter_id: str = Field(min_length=1, max_length=64)
    title: str | None = Field(default=None, max_length=180)
    instructions: str = Field(default="", max_length=2000)
    due_at: datetime | None = None


class UpdateAssignmentRequest(BaseModel):
    active: bool | None = None
    due_at: datetime | None = None
    title: str | None = Field(default=None, max_length=180)
    instructions: str | None = Field(default=None, max_length=2000)


class SubjectOut(ORMModel):
    id: str
    name: str
    code: str
    class_level: str
    is_language: bool
    configurable: bool


class ComparisonSideOut(BaseModel):
    label: str = ""
    points: list[str] = Field(default_factory=list, max_length=8)


class ComparisonOut(BaseModel):
    left: ComparisonSideOut
    right: ComparisonSideOut


class GlossaryPairOut(BaseModel):
    """One word-meaning pair from a gloss box or vocabulary list."""

    word: str
    meaning: str


class RecitationUnitOut(BaseModel):
    """One recitable stanza or paragraph of textbook text."""

    label: str
    lines: list[str] = Field(default_factory=list)


class PageSegregationOut(BaseModel):
    """How one uploaded page was classified during segregation."""

    page_index: int
    kind: str = "unknown"  # textbook | notes | stray
    suggested_discard: bool = False
    chapter_key: str = "chapter-1"


class ChapterGroupOut(BaseModel):
    """Pages grouped by lesson when one dump spans several chapters."""

    key: str
    page_indexes: list[int] = Field(default_factory=list)
    is_primary: bool = False


class ExtractedQuestionOut(BaseModel):
    """One question exactly as the model copied it from the material.

    A blank question means the answer was printed without one; the teacher must
    write it before importing. `needs_review` marks wording that could not be
    found verbatim in the transcript.
    """

    question: str = ""
    answer: str
    key_points: list[str] = Field(default_factory=list, max_length=8)
    required_words: list[str] = Field(default_factory=list, max_length=15)
    source_question: str = ""
    source_answer: str = ""
    needs_review: bool = False
    comparison: ComparisonOut | None = None
    kind: str = "recall"  # recall | compare | cloze | transform | recite
    accepts: list[str] = Field(default_factory=list)
    source_key_points: list[str] = Field(default_factory=list)
    source_required_words: list[str] = Field(default_factory=list)
    page_index: int = 0


class QuestionOut(ORMModel):
    id: str
    number: int
    kind: str
    prompt: str
    prompt_hi: str | None = None
    prompt_hinglish: str | None = None
    prompt_mr: str | None = None
    follow_up: str | None = None
    # Provenance, filled by session-context serializers (a review question
    # comes from another chapter); titles stay null outside a session.
    chapter_id: str | None = None
    chapter_title: str | None = None
    subject_id: str | None = None
    subject_name: str | None = None


class StudyQuestionOut(BaseModel):
    """The reading view. Answers are exposed here on purpose, and only here."""

    id: str
    number: int
    prompt: str
    prompt_hi: str | None = None
    prompt_hinglish: str | None = None
    prompt_mr: str | None = None
    answer: str
    points: list[str]


class ChapterSummary(ORMModel):
    id: str
    title: str
    summary: str
    language: str = "en"
    emoji: str
    class_level: str
    subject_id: str
    ncert_ref: str | None = None
    question_count: int = 0
    # Null on library chapters; the upload picker offers only teacher-owned
    # chapters as submission targets (someone must be able to review them).
    teacher_id: str | None = None


class AssignmentOut(ORMModel):
    id: str
    classroom_id: str
    chapter_id: str
    title: str
    instructions: str
    active: bool
    due_at: datetime | None = None


class ChapterDetail(BaseModel):
    chapter: ChapterSummary
    subject: SubjectOut
    questions: list[QuestionOut]
    assignment: AssignmentOut | None = None


class ChapterStudy(BaseModel):
    chapter: ChapterSummary
    subject: SubjectOut
    questions: list[StudyQuestionOut]
    assignment: AssignmentOut | None = None


class ProgressChunk(BaseModel):
    label: str
    text: str
    state: str


class ProgressOut(BaseModel):
    question_id: str
    stage: str
    attempts: int
    landed: list[str]
    missing: list[str]
    chunks: list[ProgressChunk] = Field(default_factory=list)
    complete: bool
    # Spaced-review schedule for this question, when a state row exists.
    review_last_practised_at: datetime | None = None
    review_repetitions: int | None = None


class SessionCreateRequest(BaseModel):
    """Chapter session by default; a review session snapshots due questions.

    ``chapter_id`` is required exactly for chapter sessions. A review
    session instead picks a scope (mix everything, one subject, or one
    chapter) and a length; it has no chapter and no assignment.
    """

    kind: Literal["chapter", "review"] = "chapter"
    chapter_id: str | None = Field(default=None, max_length=64)
    language: str = "en"
    assignment_id: str | None = None
    scope: Literal["mix", "subject", "chapter"] = "mix"
    scope_id: str | None = Field(default=None, max_length=64)
    minutes: Literal[5, 10] = 5

    @model_validator(mode="after")
    def _check_kind_fields(self) -> SessionCreateRequest:
        if self.kind == "chapter":
            if not (self.chapter_id or "").strip():
                raise ValueError("chapter_id is required for a chapter session.")
            if self.scope_id is not None:
                raise ValueError("scope_id is only for review sessions.")
            if self.scope != "mix":
                raise ValueError("scope is only for review sessions.")
            return self
        if (self.chapter_id or "").strip():
            raise ValueError("chapter_id is only for chapter sessions.")
        if self.assignment_id is not None:
            raise ValueError("assignment_id is not allowed for review sessions.")
        if self.scope == "mix":
            if self.scope_id is not None:
                raise ValueError("scope_id is not allowed for a mix review.")
        elif not (self.scope_id or "").strip():
            raise ValueError("scope_id is required unless scope is mix.")
        return self

    @field_validator("language")
    @classmethod
    def _known_language(cls, value: str) -> str:
        from .settings import VOICE_LANGUAGES

        code = (value or "").strip().lower()
        if code not in VOICE_LANGUAGES:
            raise ValueError("Choose English, Hindi, Hinglish, or Marathi.")
        return code


class SessionCreated(BaseModel):
    session_id: str
    # Null on a multi-chapter review set; `chapters` always lists the
    # distinct snapshot chapters in first-appearance order.
    chapter: ChapterSummary | None
    chapters: list[ChapterSummary] = Field(default_factory=list)
    kind: str = "chapter"
    review_scope: str | None = None
    review_scope_id: str | None = None
    minutes: int | None = None
    total_questions: int = 0
    question: QuestionOut
    progress: ProgressOut
    language: str
    voice_provider: str
    stt_provider: str


class AudioOut(BaseModel):
    id: str | None = None
    status: str
    duration_ms: int | None = None
    byte_size: int | None = None
    content_type: str = "audio/wav"
    track: str = "mic"
    question_id: str | None = None
    question_number: int | None = None
    label: str | None = None
    url: str | None = None


class SessionState(BaseModel):
    session_id: str
    status: str
    # Null on a multi-chapter review set; `chapters` lists the distinct
    # snapshot chapters in first-appearance order.
    chapter: ChapterSummary | None
    chapters: list[ChapterSummary] = Field(default_factory=list)
    kind: str = "chapter"
    review_scope: str | None = None
    review_scope_id: str | None = None
    minutes: int | None = None
    total_questions: int = 0
    language: str
    current_question_index: int
    progress: list[ProgressOut]
    summary: dict[str, Any] | None = None
    xp_earned: int
    audio: AudioOut | None = None
    audio_segments: list[AudioOut] = []
    started_at: datetime
    completed_at: datetime | None = None
    # What the lesson cost, written when the voice socket closes. None means
    # the session was typed or has not been priced yet.
    cost: dict[str, Any] | None = None


class HomeChapter(BaseModel):
    chapter: ChapterSummary
    subject: SubjectOut
    assignment: AssignmentOut | None = None
    active_session_id: str | None = None
    active_question_index: int | None = None


class HomeClassroom(BaseModel):
    id: str
    name: str
    class_level: str
    subject: str
    teacher_id: str
    teacher_name: str


class HomeRecentSession(BaseModel):
    """The slice of a finished session the home card actually renders.

    Home is the cold-start screen. Returning the full ``SessionState`` here
    made it read progress, audio segments and a per-session question count for
    every recent session, which is 7 extra HTTP round trips to Turso per row.
    The report page still owns the full shape.
    """

    session_id: str
    status: str
    # Null for a review session: the card renders from `summary` instead
    # (stored subject_names, no per-row queries on this cold-start screen).
    chapter: ChapterSummary | None
    kind: str = "chapter"
    subject_names: list[str] = Field(default_factory=list)
    # Exact resume position (0-based) so Home can label "Continue: Question N"
    # without deriving it from the completed count. Already stored on the
    # session row; this is one int, no extra query.
    current_question_index: int = 0
    summary: dict[str, Any] | None = None
    xp_earned: int
    started_at: datetime
    completed_at: datetime | None = None


class HomeOut(BaseModel):
    user: UserOut
    classroom: ClassroomOut | None = None
    # A student can be in several teachers' classes. `classroom` stays the
    # first one for older clients; `classrooms` is the whole set.
    classrooms: list[HomeClassroom] = Field(default_factory=list)
    subjects: list[SubjectOut]
    focus: HomeChapter | None = None
    # Every published chapter, including ones the student uploaded, so the
    # normal subject list is the single place to find a chapter.
    chapters: list[HomeChapter] = Field(default_factory=list)
    recent_sessions: list[HomeRecentSession] = Field(default_factory=list)


# -- Teacher studio -------------------------------------------------------
# A teacher reads the same session a child finished: the recording, the
# transcript, and which points landed. These shapes keep that view to one
# request per screen instead of making the browser join the database.


class TeacherSessionSummary(BaseModel):
    session_id: str
    student_id: str
    student_name: str
    student_avatar_tone: str
    classroom_id: str | None = None
    classroom_name: str | None = None
    # Null on review sessions, which span chapters; `subject_names` (from
    # the teacher's filtered questions) names them instead.
    chapter_id: str | None = None
    chapter_title: str | None = None
    kind: str = "chapter"
    review_scope: str | None = None
    subject_names: list[str] = Field(default_factory=list)
    status: str
    started_at: datetime
    completed_at: datetime | None = None
    completed_questions: int = 0
    total_questions: int = 0
    headline: str | None = None
    xp_earned: int = 0
    turn_count: int = 0
    audio_segments: int = 0
    has_audio: bool = False
    duration_ms: int = 0


class TeacherChapterOption(BaseModel):
    id: str
    title: str
    subject_id: str
    question_count: int = 0
    owned: bool = False
    assignment_count: int = 0
    recital_count: int = 0


class TeacherChapterQuestion(BaseModel):
    """One question as the teacher reads or edits it, with its full answer."""

    id: str
    number: int
    kind: str = "recall"
    prompt: str
    answer: str
    key_points: list[str] = Field(default_factory=list)
    comparison: ComparisonOut | None = None


class TeacherChapterDetail(BaseModel):
    id: str
    title: str
    summary: str = ""
    class_level: str
    language: str = "en"
    subject_id: str
    subject_name: str
    question_count: int = 0
    can_edit: bool = False
    questions: list[TeacherChapterQuestion] = Field(default_factory=list)
    textbook_text: str = ""
    content_kind: str = ""
    glossary: list[GlossaryPairOut] = Field(default_factory=list)


class TeacherChapterUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    summary: str | None = Field(default=None, max_length=400)
    language: str | None = Field(default=None, max_length=20)
    textbook_text: str | None = Field(default=None, max_length=180000)
    content_kind: str | None = Field(default=None, max_length=20)
    glossary: list[GlossaryPairOut] | None = Field(default=None, max_length=600)


class TeacherQuestionUpdate(BaseModel):
    prompt: str = Field(min_length=3, max_length=1500)
    answer: str = Field(min_length=1, max_length=24000)
    key_points: list[str] = Field(default_factory=list, max_length=8)
    comparison: ComparisonOut | None = None


class TeacherQuestionCreate(BaseModel):
    prompt: str = Field(min_length=3, max_length=1500)
    answer: str = Field(min_length=1, max_length=24000)
    key_points: list[str] = Field(default_factory=list, max_length=8)
    comparison: ComparisonOut | None = None
    kind: str = Field(default="recall", max_length=20)
    accepts: list[str] = Field(default_factory=list, max_length=8)


class EditByInstructionRequest(BaseModel):
    instruction: str = Field(min_length=1, max_length=1000)


class EditByInstructionProposalOut(BaseModel):
    proposal: TeacherQuestionUpdate
    override_required: bool
    unsupported_sentences: list[str] = Field(default_factory=list)
    base_fingerprint: str
    would_clear_traps: bool


class ApplyEditByInstructionRequest(BaseModel):
    proposal: TeacherQuestionUpdate
    instruction: str = Field(min_length=1, max_length=1000)
    input_kind: Literal["text", "dictated"]
    answer_override: bool = False
    base_fingerprint: str = Field(min_length=64, max_length=64)


class TeacherClassCard(BaseModel):
    id: str
    name: str
    class_level: str
    subject: str
    join_code: str
    invite_path: str | None = None
    invite_expires_at: datetime | None = None
    student_count: int = 0
    active_assignments: int = 0
    sessions_total: int = 0
    last_activity: datetime | None = None
    latest_session_id: str | None = None


class TeacherStudentCard(BaseModel):
    id: str
    name: str
    avatar_tone: str
    class_id: str
    class_name: str
    class_level: str
    streak_weeks: int = 0
    xp: int = 0
    sessions_total: int = 0
    last_session_at: datetime | None = None
    last_session_id: str | None = None
    last_session_status: str | None = None
    completed_questions: int = 0
    total_questions: int = 0
    has_audio: bool = False


class TeacherRosterStudent(BaseModel):
    id: str
    name: str
    email: str
    avatar_tone: str
    class_level: str | None = None
    streak_weeks: int = 0
    xp: int = 0
    sessions_total: int = 0
    last_session_at: datetime | None = None
    last_session_id: str | None = None
    last_session_status: str | None = None
    completed_questions: int = 0
    total_questions: int = 0
    headline: str | None = None
    has_audio: bool = False


class TeacherAssignmentSummary(BaseModel):
    id: str
    title: str
    chapter_id: str
    chapter_title: str
    active: bool
    due_at: datetime | None = None
    submitted_students: int = 0
    student_count: int = 0


class TeacherClassDetail(BaseModel):
    classroom: TeacherClassCard
    students: list[TeacherRosterStudent] = Field(default_factory=list)
    assignments: list[TeacherAssignmentSummary] = Field(default_factory=list)
    recent_sessions: list[TeacherSessionSummary] = Field(default_factory=list)


class TeacherStudentChapter(BaseModel):
    chapter_id: str
    chapter_title: str
    session_id: str
    question_count: int = 0
    completed_questions: int = 0
    started_at: datetime
    completed_at: datetime | None = None
    headline: str | None = None
    landed: list[str] = Field(default_factory=list)
    grow: list[str] = Field(default_factory=list)


class TeacherStudentDetail(BaseModel):
    student: UserOut
    classroom: ClassroomOut | None = None
    sessions_total: int = 0
    sessions_completed: int = 0
    last_active: datetime | None = None
    latest_session_id: str | None = None
    chapters: list[TeacherStudentChapter] = Field(default_factory=list)
    sessions: list[TeacherSessionSummary] = Field(default_factory=list)


class TeacherTurnOut(BaseModel):
    id: str
    speaker: str
    kind: str
    text: str
    question_id: str | None = None
    question: str | None = None
    at: datetime | None = None
    elapsed_s: int | None = None
    pause_before_ms: int | None = None


class TeacherQuestionState(BaseModel):
    question_id: str
    number: int
    prompt: str
    complete: bool = False
    attempts: int = 0
    landed: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)


class TeacherAudioOut(BaseModel):
    id: str
    duration_ms: int = 0
    byte_size: int = 0
    content_type: str = "audio/wav"
    track: str = "mic"
    question_number: int | None = None
    label: str | None = None
    created_at: datetime | None = None
    url: str


class TeacherSessionDetail(BaseModel):
    session: TeacherSessionSummary
    summary: dict[str, Any] | None = None
    progress: list[TeacherQuestionState] = Field(default_factory=list)
    turns: list[TeacherTurnOut] = Field(default_factory=list)
    audio: list[TeacherAudioOut] = Field(default_factory=list)
    transcript_available: bool = False


class TeacherOverview(BaseModel):
    teacher: UserOut
    classes: list[TeacherClassCard] = Field(default_factory=list)
    students: list[TeacherStudentCard] = Field(default_factory=list)
    student_count: int = 0
    sessions_this_week: int = 0
    recent_sessions: list[TeacherSessionSummary] = Field(default_factory=list)


class ReviewDueSubject(BaseModel):
    subject_id: str
    name: str
    due_count: int
    # Due in the language a session for this scope would actually select
    # (the scope's most-overdue candidate's language); the picker promises
    # session sizes from this, never from the all-language due_count.
    selectable_count: int = 0


class ReviewDueChapter(BaseModel):
    chapter_id: str
    title: str
    subject_id: str
    subject_name: str
    language: str
    due_count: int


class ReviewDueOut(BaseModel):
    """SR1 picker data: every due question counted once, by subject/chapter.

    `question_caps` mirrors REVIEW_MINUTE_CAPS (5 minutes -> 5 questions).
    `mix_subject_names` names the subjects in the default 5-minute mix set
    (single language, most overdue first), in selection order.
    """

    total_due: int
    # Mix-scope selectable count: due in the language of the single most
    # overdue candidate (what select_due_questions would put in a session).
    selectable_count: int = 0
    question_caps: dict[str, int]
    mix_subject_names: list[str] = Field(default_factory=list)
    subjects: list[ReviewDueSubject] = Field(default_factory=list)
    chapters: list[ReviewDueChapter] = Field(default_factory=list)


class VoiceConfig(BaseModel):
    # Legacy fields, now resolved rather than raw environment values.
    voice_provider: str
    stt_provider: str
    sarvam_ready: bool
    sarvam_stt_ready: bool
    deepgram_ready: bool
    # Explicit view of what each language will actually use.
    tts_provider: str
    stt_by_language: dict[str, str]
    routing: dict[str, Any]
    errors: list[str] = Field(default_factory=list)

