from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..settings import get_settings
from ..dependencies import CurrentUser, DbSession
from ..database_models import User
from ..rate_limit import check_rate_limit, client_key, rate_limit
from ..api_schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserOut,
)
from ..api_serializers import user_out
from ..auth_security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

MIN_PASSWORD_LENGTH = 8
_register_limit = rate_limit("register", get_settings().register_rate_limit)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    db: DbSession,
    _: None = Depends(_register_limit),
) -> TokenResponse:
    email = payload.email.lower().strip()
    name = payload.name.strip()
    if not name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter your name.",
        )
    if len(payload.password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Use at least {MIN_PASSWORD_LENGTH} characters for the password.",
        )
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That email is already in use.",
        )

    user = User(
        name=name,
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        avatar_tone="amber" if payload.role == "teacher" else "teal",
        class_level=(payload.class_level or "").strip() or None,
        primary_language=payload.primary_language,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # The unique index is the real arbiter; two requests can race past the
        # check above.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That email is already in use.",
        ) from None
    db.refresh(user)

    token, expires_in = create_access_token(user.id, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=user_out(db, user),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: DbSession) -> TokenResponse:
    email = payload.email.lower().strip()
    check_rate_limit(
        "login",
        f"{email}:{client_key(request)}",
        get_settings().login_rate_limit,
    )
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="That email and password do not match.",
        )
    token, expires_in = create_access_token(user.id, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=user_out(db, user),
    )


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser, db: DbSession) -> UserOut:
    return user_out(db, user)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UpdateProfileRequest,
    user: CurrentUser,
    db: DbSession,
) -> UserOut:
    """Change the content track without changing the chapter language."""
    user.primary_language = payload.primary_language
    db.commit()
    db.refresh(user)
    return user_out(db, user)
