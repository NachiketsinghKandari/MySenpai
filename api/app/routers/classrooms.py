"""Classrooms: a teacher creates one, hands out a code, students join.

The join code and the link token are two ways into the same classroom. The code
is short enough to read out; the token is long enough that a URL cannot be
guessed. Neither is a teacher-signup gate.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..settings import get_settings
from ..dependencies import CurrentUser, DbSession
from ..database_models import Assignment, Chapter, Classroom, Enrollment, User
from ..rate_limit import check_rate_limit
from ..api_schemas import (
    AddedStudentOut,
    AddStudentRequest,
    AssignmentOut,
    ClassroomJoined,
    ClassroomOut,
    CreateAssignmentRequest,
    CreateClassRequest,
    CreateInviteRequest,
    InviteOut,
    JoinClassRequest,
    JoinCodeOut,
    MyClassOut,
    RemovedStudentOut,
    TeacherClassCreated,
    UpdateAssignmentRequest,
)
from ..auth_security import generate_invite_token, generate_join_code
from ..api_serializers import assignment_out
from ..core import authorization as access

student_router = APIRouter(prefix="/api/classes", tags=["classes"])
teacher_router = APIRouter(prefix="/api/teacher", tags=["teacher"])


def _my_class(db: Session, classroom: Classroom) -> MyClassOut:
    teacher = db.get(User, classroom.teacher_id)
    return MyClassOut(
        id=classroom.id,
        name=classroom.name,
        class_level=classroom.class_level,
        subject=classroom.subject,
        teacher_name=teacher.name if teacher else "Teacher",
    )


def _invite_path(classroom: Classroom) -> str | None:
    return f"/join/{classroom.invite_token}" if classroom.invite_token else None


def _expired(when: datetime | None) -> bool:
    if not when:
        return False
    moment = when if when.tzinfo else when.replace(tzinfo=UTC)
    return moment <= datetime.now(UTC)


def _unique_join_code(db: Session) -> str:
    for _ in range(12):
        code = generate_join_code()
        if not db.scalar(select(Classroom.id).where(Classroom.join_code == code)):
            return code
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not make a class code. Try again.",
    )


def _owned_class(db: Session, user: User, class_id: str) -> Classroom:
    classroom = access.teacher_class(db, user, class_id)
    if not classroom:
        raise HTTPException(status_code=404, detail="Class not found.")
    return classroom


# --- student side ---------------------------------------------------------


@student_router.post("/join", response_model=ClassroomJoined)
def join_class(
    payload: JoinClassRequest,
    user: CurrentUser,
    db: DbSession,
) -> ClassroomJoined:
    if user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student account required.",
        )

    # Per account, not per IP: a class joins from one school network.
    check_rate_limit("join", user.id, get_settings().join_rate_limit)

    code = (payload.code or "").strip().upper()
    token = (payload.token or "").strip()
    if not code and not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a class code.",
        )

    classroom: Classroom | None = None
    if token:
        classroom = db.scalar(
            select(Classroom).where(Classroom.invite_token == token)
        )
        if classroom and _expired(classroom.invite_expires_at):
            classroom = None
    if not classroom and code:
        classroom = db.scalar(
            select(Classroom).where(func.upper(Classroom.join_code) == code)
        )
    if not classroom:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="That class code does not work.",
        )

    classroom_id = classroom.id
    source = "link" if token else "join_code"
    enrollment = db.scalar(
        select(Enrollment).where(
            Enrollment.classroom_id == classroom_id,
            Enrollment.student_id == user.id,
        )
    )
    if enrollment and enrollment.status == "active":
        return ClassroomJoined(
            classroom=_my_class(db, classroom), already_member=True
        )
    if enrollment:
        enrollment.status = "active"
        enrollment.source = source
        enrollment.removed_at = None
    else:
        db.add(
            Enrollment(
                classroom_id=classroom_id,
                student_id=user.id,
                status="active",
                source=source,
            )
        )
    try:
        db.commit()
    except IntegrityError:
        # Two joins at once: the unique pair is the real guard.
        db.rollback()
        classroom = db.get(Classroom, classroom_id)
        if not classroom:
            raise HTTPException(status_code=404, detail="That class code does not work.")
        return ClassroomJoined(
            classroom=_my_class(db, classroom), already_member=True
        )
    return ClassroomJoined(classroom=_my_class(db, classroom))


@student_router.get("/mine", response_model=list[MyClassOut])
def my_classes(user: CurrentUser, db: DbSession) -> list[MyClassOut]:
    classrooms = db.scalars(
        select(Classroom)
        .join(Enrollment, Enrollment.classroom_id == Classroom.id)
        .where(
            Enrollment.student_id == user.id,
            Enrollment.status == "active",
        )
        .order_by(Enrollment.created_at)
    ).all()
    return [_my_class(db, classroom) for classroom in classrooms]


# --- teacher side ---------------------------------------------------------


@teacher_router.post(
    "/classes",
    response_model=TeacherClassCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_class(
    payload: CreateClassRequest, user: CurrentUser, db: DbSession
) -> TeacherClassCreated:
    if user.role != "teacher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Teacher account required.",
        )
    name = payload.name.strip()
    subject = payload.subject.strip()
    if not name or not subject:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Give the class a name and a subject.",
        )
    classroom = Classroom(
        name=name,
        class_level=(payload.class_level or "").strip() or "Class 7",
        subject=subject,
        join_code=_unique_join_code(db),
        teacher_id=user.id,
        invite_token=generate_invite_token(),
    )
    db.add(classroom)
    db.commit()
    db.refresh(classroom)
    return TeacherClassCreated(
        classroom=ClassroomOut.model_validate(classroom),
        invite_path=_invite_path(classroom),
        invite_expires_at=classroom.invite_expires_at,
    )


@teacher_router.post("/classes/{class_id}/rotate-code", response_model=JoinCodeOut)
def rotate_code(
    class_id: str, user: CurrentUser, db: DbSession
) -> JoinCodeOut:
    classroom = _owned_class(db, user, class_id)
    classroom.join_code = _unique_join_code(db)
    db.commit()
    return JoinCodeOut(join_code=classroom.join_code)


@teacher_router.post("/classes/{class_id}/invite", response_model=InviteOut)
def create_invite(
    class_id: str,
    payload: CreateInviteRequest,
    user: CurrentUser,
    db: DbSession,
) -> InviteOut:
    classroom = _owned_class(db, user, class_id)
    classroom.invite_token = generate_invite_token()
    classroom.invite_expires_at = (
        datetime.now(UTC) + timedelta(days=payload.expires_in_days)
        if payload.expires_in_days
        else None
    )
    db.commit()
    return InviteOut(
        join_code=classroom.join_code,
        invite_path=_invite_path(classroom),
        invite_expires_at=classroom.invite_expires_at,
    )


@teacher_router.delete("/classes/{class_id}/invite", response_model=InviteOut)
def revoke_invite(class_id: str, user: CurrentUser, db: DbSession) -> InviteOut:
    classroom = _owned_class(db, user, class_id)
    classroom.invite_token = None
    classroom.invite_expires_at = None
    db.commit()
    return InviteOut(
        join_code=classroom.join_code,
        invite_path=None,
        invite_expires_at=None,
    )


@teacher_router.post(
    "/classes/{class_id}/students",
    response_model=AddedStudentOut,
    status_code=status.HTTP_201_CREATED,
)
def add_student(
    class_id: str,
    payload: AddStudentRequest,
    user: CurrentUser,
    db: DbSession,
) -> AddedStudentOut:
    classroom = _owned_class(db, user, class_id)
    email = payload.email.lower().strip()
    student = db.scalar(
        select(User).where(User.email == email, User.role == "student")
    )
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No student account uses that email.",
        )
    enrollment = db.scalar(
        select(Enrollment).where(
            Enrollment.classroom_id == classroom.id,
            Enrollment.student_id == student.id,
        )
    )
    if enrollment and enrollment.status == "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That student is already in this class.",
        )
    if enrollment:
        enrollment.status = "active"
        enrollment.source = "teacher"
        enrollment.removed_at = None
    else:
        db.add(
            Enrollment(
                classroom_id=classroom.id,
                student_id=student.id,
                status="active",
                source="teacher",
            )
        )
    db.commit()
    return AddedStudentOut(
        student_id=student.id, name=student.name, email=student.email
    )


@teacher_router.delete(
    "/classes/{class_id}/students/{student_id}",
    response_model=RemovedStudentOut,
)
def remove_student(
    class_id: str, student_id: str, user: CurrentUser, db: DbSession
) -> RemovedStudentOut:
    classroom = _owned_class(db, user, class_id)
    enrollment = db.scalar(
        select(Enrollment).where(
            Enrollment.classroom_id == classroom.id,
            Enrollment.student_id == student_id,
            Enrollment.status == "active",
        )
    )
    if not enrollment:
        raise HTTPException(status_code=404, detail="Student is not in this class.")
    enrollment.status = "removed"
    enrollment.removed_at = datetime.now(UTC)
    db.commit()
    return RemovedStudentOut(removed=student_id)


@teacher_router.post(
    "/classes/{class_id}/assignments",
    response_model=AssignmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_assignment(
    class_id: str,
    payload: CreateAssignmentRequest,
    user: CurrentUser,
    db: DbSession,
) -> AssignmentOut:
    classroom = _owned_class(db, user, class_id)
    chapter = db.get(Chapter, payload.chapter_id)
    if not chapter or not (
        chapter.teacher_id == user.id or chapter.visibility == "library"
    ):
        raise HTTPException(status_code=404, detail="Chapter not found.")
    assignment = Assignment(
        classroom_id=classroom.id,
        chapter_id=chapter.id,
        title=(payload.title or f"{chapter.title} · recitation").strip(),
        instructions=payload.instructions.strip(),
        active=True,
        due_at=payload.due_at,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment_out(assignment)


@teacher_router.patch("/assignments/{assignment_id}", response_model=AssignmentOut)
def update_assignment(
    assignment_id: str,
    payload: UpdateAssignmentRequest,
    user: CurrentUser,
    db: DbSession,
) -> AssignmentOut:
    assignment = db.get(Assignment, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    _owned_class(db, user, assignment.classroom_id)

    changes = payload.model_dump(exclude_unset=True)
    if "active" in changes and changes["active"] is not None:
        assignment.active = bool(changes["active"])
    if "due_at" in changes:
        assignment.due_at = changes["due_at"]
    if changes.get("title"):
        assignment.title = str(changes["title"]).strip()
    if changes.get("instructions") is not None:
        assignment.instructions = str(changes["instructions"]).strip()
    db.commit()
    db.refresh(assignment)
    return assignment_out(assignment)


__all__ = ["student_router", "teacher_router"]
