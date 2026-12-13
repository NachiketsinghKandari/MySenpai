"""One place for content and recital scope.

Two different questions live here, and mixing them up is how a teacher ends up
reading another teacher's class:

* **Content visibility** — may this user open this chapter? (``content_clause``)
* **Recital scope** — may this teacher read this session? (``teacher_can_read_session``)

A teacher's recital scope is deliberately narrow: the chapter must be hers and
the student must be actively enrolled in one of her classes. ``session.classroom_id``
is not trusted for authorization; it is display metadata, and older sessions
were stamped with the student's first enrollment.
"""

from __future__ import annotations

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from ..database_models import (
    Assignment,
    Chapter,
    Classroom,
    Enrollment,
    LearningSession,
    Question,
    User,
)


def teacher_class(db: Session, user: User, class_id: str) -> Classroom | None:
    """A class this teacher owns, or None (the caller turns it into a 404)."""
    if user.role != "teacher":
        return None
    classroom = db.get(Classroom, class_id)
    if not classroom or classroom.teacher_id != user.id:
        return None
    return classroom


def teacher_class_ids(db: Session, user: User) -> list[str]:
    if user.role != "teacher":
        return []
    return list(
        db.scalars(select(Classroom.id).where(Classroom.teacher_id == user.id)).all()
    )


def teacher_student_ids_for_classes(db: Session, class_ids: list[str]) -> list[str]:
    """Students actively enrolled in any of these classes."""
    if not class_ids:
        return []
    return list(
        db.scalars(
            select(Enrollment.student_id)
            .where(
                Enrollment.classroom_id.in_(class_ids),
                Enrollment.status == "active",
            )
            .distinct()
        ).all()
    )


def teacher_student_ids(db: Session, user: User) -> list[str]:
    """Students actively enrolled in one of this teacher's classes."""
    return teacher_student_ids_for_classes(db, teacher_class_ids(db, user))


def teacher_chapter_ids(db: Session, user: User) -> list[str]:
    """Chapters this teacher owns. The only chapters whose recitals she reads."""
    if user.role != "teacher":
        return []
    return list(
        db.scalars(select(Chapter.id).where(Chapter.teacher_id == user.id)).all()
    )


def student_teacher_ids(db: Session, user: User) -> list[str]:
    """Teachers of the classes this student is actively enrolled in."""
    return list(
        db.scalars(
            select(Classroom.teacher_id)
            .join(Enrollment, Enrollment.classroom_id == Classroom.id)
            .where(
                Enrollment.student_id == user.id,
                Enrollment.status == "active",
            )
            .distinct()
        ).all()
    )


def content_clause(db: Session, user: User):
    """SQL predicate for the chapters this user may read."""
    if user.role == "teacher":
        # A teacher reads her own chapters and the shared library, which is
        # what she can assign. She does not read another teacher's class set.
        return or_(Chapter.teacher_id == user.id, Chapter.visibility == "library")

    clauses = [Chapter.visibility == "library"]
    teacher_ids = student_teacher_ids(db, user)
    if teacher_ids:
        clauses.append(
            and_(
                Chapter.visibility == "class",
                Chapter.teacher_id.in_(teacher_ids),
            )
        )
    clauses.append(
        and_(Chapter.visibility == "personal", Chapter.created_by == user.id)
    )
    return or_(*clauses)


def visible_chapter(db: Session, user: User, chapter_id: str) -> Chapter | None:
    return db.scalar(
        select(Chapter).where(
            Chapter.id == chapter_id,
            Chapter.published.is_(True),
            content_clause(db, user),
        )
    )


def classroom_for_chapter(
    db: Session, user: User, chapter_id: str
) -> Classroom | None:
    """Pick the classroom a session belongs to.

    Prefer a class that has this chapter assigned, so a student in two classes
    is attributed to the class that actually set the work. Otherwise fall back
    to the earliest active enrollment, which is the old behaviour.
    """
    enrollments = list(
        db.scalars(
            select(Enrollment)
            .where(
                Enrollment.student_id == user.id,
                Enrollment.status == "active",
            )
            .order_by(Enrollment.created_at)
        ).all()
    )
    if not enrollments:
        return None
    class_ids = [enrollment.classroom_id for enrollment in enrollments]
    assigned = db.scalar(
        select(Assignment)
        .where(
            Assignment.classroom_id.in_(class_ids),
            Assignment.chapter_id == chapter_id,
            Assignment.active.is_(True),
        )
        .order_by(Assignment.created_at.desc())
    )
    if assigned:
        return db.get(Classroom, assigned.classroom_id)
    # No assignment: prefer a class taught by the chapter's owner, so a Hindi
    # recitation is attributed to the Hindi class rather than whichever class
    # the student joined first.
    chapter = db.get(Chapter, chapter_id)
    if chapter and chapter.teacher_id:
        owned = db.scalar(
            select(Classroom)
            .where(
                Classroom.id.in_(class_ids),
                Classroom.teacher_id == chapter.teacher_id,
            )
            .order_by(Classroom.created_at)
        )
        if owned:
            return owned
    return db.get(Classroom, enrollments[0].classroom_id)


def assignment_for_student(
    db: Session, user: User, assignment_id: str, chapter_id: str
) -> Assignment | None:
    """An assignment the student may actually start for this chapter."""
    assignment = db.get(Assignment, assignment_id)
    if not assignment or not assignment.active or assignment.chapter_id != chapter_id:
        return None
    enrolled = db.scalar(
        select(Enrollment.id).where(
            Enrollment.classroom_id == assignment.classroom_id,
            Enrollment.student_id == user.id,
            Enrollment.status == "active",
        )
    )
    return assignment if enrolled else None


def enrolled_with_teacher(db: Session, teacher_id: str, student_id: str) -> bool:
    """The student is actively enrolled in one of this teacher's classes."""
    return (
        db.scalar(
            select(Enrollment.id)
            .join(Classroom, Classroom.id == Enrollment.classroom_id)
            .where(
                Classroom.teacher_id == teacher_id,
                Enrollment.student_id == student_id,
                Enrollment.status == "active",
            )
            .limit(1)
        )
        is not None
    )


def teacher_review_questions(
    db: Session, teacher_id: str, session: LearningSession
) -> list[Question]:
    """Snapshot questions of a review session from this teacher's chapters.

    The filter is chapter ownership only (``Chapter.teacher_id``), never a
    subject: a teacher may teach several subjects, and a review set may mix
    them. Imported lazily because the snapshot helper is session plumbing.
    """
    from ..session_questions import ordered_session_questions

    own: list[Question] = []
    for question in ordered_session_questions(db, session):
        chapter = db.get(Chapter, question.chapter_id)
        if chapter is not None and chapter.teacher_id == teacher_id:
            own.append(question)
    return own


def teacher_can_read_session(
    db: Session, user: User, session: LearningSession
) -> bool:
    if user.role != "teacher":
        return False
    if (getattr(session, "kind", None) or "chapter") == "review":
        # Filtered visibility: enrolled with her AND at least one snapshot
        # question is hers. Every read of the session then filters to her
        # questions (see routers/teacher.py); other teachers' rows stay
        # invisible. No own question means no read at all (404 upstream).
        return enrolled_with_teacher(db, user.id, session.student_id) and bool(
            teacher_review_questions(db, user.id, session)
        )
    chapter = db.get(Chapter, session.chapter_id) if session.chapter_id else None
    if not chapter or chapter.teacher_id != user.id:
        return False
    return enrolled_with_teacher(db, user.id, session.student_id)
