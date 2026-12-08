from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from .settings import get_settings

password_hash = PasswordHash.recommended()
settings = get_settings()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except Exception:
        return False


def create_access_token(subject: str, role: str) -> tuple[str, int]:
    expires = timedelta(minutes=settings.jwt_expires_minutes)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "role": role,
        "iat": now,
        "exp": now + expires,
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
    return token, int(expires.total_seconds())


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


# No I/O/0/1: a child reads this out loud or copies it by hand.
_JOIN_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_join_code() -> str:
    """A short, speakable class code, e.g. ``K7M-2QX``."""
    parts = [
        "".join(secrets.choice(_JOIN_ALPHABET) for _ in range(3)) for _ in range(2)
    ]
    return "-".join(parts)


def generate_invite_token() -> str:
    """A long, unguessable token for the copyable join link."""
    return secrets.token_urlsafe(32)
