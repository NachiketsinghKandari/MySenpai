from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
) -> User:
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in first.")
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired.")
    user = db.get(User, payload["sub"])
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account missing.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_audio_user(
    db: DbSession,
    header_token: Annotated[str | None, Depends(oauth2_scheme)] = None,
    token: Annotated[str | None, Query()] = None,
) -> User:
    """Authenticate an audio request from the header or a query token.

    An ``<audio src>`` element cannot send an Authorization header. The token
    is the same short-lived access token the app already uses for the WebSocket
    handshake; only the two audio routes accept it from the query string.
    """
    supplied = header_token or token
    if not supplied:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in first.")
    payload = decode_access_token(supplied)
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired.")
    user = db.get(User, payload["sub"])
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account missing.")
    return user


AudioUser = Annotated[User, Depends(get_audio_user)]


def require_role(*roles: str):
    def dependency(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed.")
        return user

    return dependency


def user_from_ws_token(db: Session, token: str | None) -> User | None:
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        return None
    return db.get(User, payload["sub"])


def token_from_query(token: Annotated[str | None, Query()] = None) -> str | None:
    return token
