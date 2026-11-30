from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class UserOut(ORMModel):
    id: str
    name: str
    email: str
    role: str
    avatar_tone: str
    class_level: str | None = None
    streak: int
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


class SubjectOut(ORMModel):
    id: str
    name: str
    code: str
    class_level: str
    is_language: bool
    configurable: bool


class QuestionOut(ORMModel):
    id: str
    number: int
    kind: str
    prompt: str
    prompt_hi: str | None = None
    prompt_hinglish: str | None = None
    hint: str
    hint_hi: str | None = None
    hint_hinglish: str | None = None
    follow_up: str | None = None


class ChapterSummary(ORMModel):
    id: str
    title: str
    summary: str
    emoji: str
    class_level: str
    subject_id: str
    ncert_ref: str | None = None
    question_count: int = 0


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


class ProgressOut(BaseModel):
    question_id: str
    stage: str
    attempts: int
    landed: list[str]
    missing: list[str]
    complete: bool


class SessionCreateRequest(BaseModel):
    chapter_id: str
    language: str = "en"
    assignment_id: str | None = None


class SessionCreated(BaseModel):
    session_id: str
    chapter: ChapterSummary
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
    chapter: ChapterSummary
    language: str
    current_question_index: int
    progress: list[ProgressOut]
    summary: dict[str, Any] | None = None
    xp_earned: int
    audio: AudioOut | None = None
    audio_segments: list[AudioOut] = []
    started_at: datetime
    completed_at: datetime | None = None


class HomeChapter(BaseModel):
    chapter: ChapterSummary
    subject: SubjectOut
    assignment: AssignmentOut | None = None
    active_session_id: str | None = None


class HomeOut(BaseModel):
    user: UserOut
    classroom: ClassroomOut | None = None
    subjects: list[SubjectOut]
    focus: HomeChapter | None = None
    # Every published chapter, including ones the student uploaded, so the
    # normal subject list is the single place to find a chapter.
    chapters: list[HomeChapter] = Field(default_factory=list)
    recent_sessions: list[SessionState] = Field(default_factory=list)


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

