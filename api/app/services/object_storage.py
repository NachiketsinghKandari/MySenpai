"""Object storage for MySenpai.

R2 is the system of record for every uploaded or generated artifact:
session audio, student notes, teacher exports, and future attachments. The
storage layer is generic; callers choose a key prefix:

    audio/sessions/2026/11/ses-.../aud-....wav
    notes/usr-.../note-....md
    exports/classrooms/cls-.../2026-11.pdf

Session recordings are spooled to local disk while they are being written,
then uploaded with boto3's streaming/multipart uploader. Nothing is buffered in
memory. Local disk is the development adapter when R2 credentials are absent.

R2 setup:
    OBJECT_STORAGE=auto            # auto | r2 | local | off
    R2_ACCOUNT_ID / R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY / R2_BUCKET
The endpoint is derived as https://<account>.r2.cloudflarestorage.com and can be
overridden with R2_ENDPOINT. Set R2_PUBLIC_BASE_URL only if the bucket is public;
otherwise playback goes through a short-lived presigned URL.
"""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import threading
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from ..config import Settings, get_settings

logger = logging.getLogger(__name__)

_SAFE_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")


def object_key(*parts: str) -> str:
    """Join and validate a storage key.

    Keys are generated server-side, so this is a guard against accidental
    traversal or an empty segment, not a user-input sanitizer.
    """
    cleaned = [str(part).strip("/") for part in parts if str(part).strip("/")]
    key = "/".join(cleaned)
    if not key or not _SAFE_KEY.match(key) or ".." in key.split("/"):
        raise ValueError(f"Invalid object key: {key!r}")
    return key


def audio_key(session_id: str, recording_id: str, *, now: datetime | None = None) -> str:
    """Date-partitioned key for one student microphone segment."""
    moment = now or datetime.now(timezone.utc)
    return object_key(
        "audio",
        "sessions",
        f"{moment:%Y}",
        f"{moment:%m}",
        session_id,
        f"{recording_id}.wav",
    )


class ObjectStorage(Protocol):
    backend: str
    enabled: bool

    async def put_file(self, key: str, path: Path, content_type: str = "application/octet-stream") -> None: ...

    async def delete(self, key: str) -> None: ...

    def local_path(self, key: str) -> Path | None: ...

    def presigned_get_url(self, key: str, expires_s: int = 3600) -> str | None: ...

    def presigned_put_url(
        self, key: str, content_type: str, expires_s: int = 900
    ) -> str | None: ...


class R2ObjectStorage:
    """Cloudflare R2 through boto3's S3 client.

    `upload_file` streams from disk and switches to multipart for large files,
    so a ten-minute recording never sits in RAM.
    """

    backend = "r2"
    enabled = True

    def __init__(self, settings: Settings) -> None:
        if not settings.r2_configured:
            raise RuntimeError("R2 storage selected but credentials are incomplete.")
        self._settings = settings
        self._client = None
        self._lock = threading.Lock()

    def _get_client(self):
        if self._client is None:
            import boto3
            from botocore.config import Config

            with self._lock:
                if self._client is None:
                    self._client = boto3.client(
                        "s3",
                        endpoint_url=self._settings.r2_endpoint_url,
                        aws_access_key_id=self._settings.r2_access_key_id,
                        aws_secret_access_key=self._settings.r2_secret_access_key,
                        region_name="auto",
                        config=Config(
                            signature_version="s3v4",
                            retries={"max_attempts": 3, "mode": "standard"},
                            connect_timeout=5,
                            read_timeout=30,
                        ),
                    )
        return self._client

    def _put_sync(self, key: str, path: Path, content_type: str) -> None:
        self._get_client().upload_file(
            str(path),
            self._settings.r2_bucket,
            key,
            ExtraArgs={"ContentType": content_type},
        )

    async def put_file(self, key: str, path: Path, content_type: str = "application/octet-stream") -> None:
        await asyncio.to_thread(self._put_sync, key, path, content_type)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(
            self._get_client().delete_object,
            Bucket=self._settings.r2_bucket,
            Key=key,
        )

    def local_path(self, key: str) -> Path | None:
        return None

    def presigned_get_url(self, key: str, expires_s: int = 3600) -> str | None:
        base = self._settings.r2_public_base_url
        if base:
            return f"{base.rstrip('/')}/{key}"
        return self._get_client().generate_presigned_url(
            "get_object",
            Params={"Bucket": self._settings.r2_bucket, "Key": key},
            ExpiresIn=expires_s,
        )

    def presigned_put_url(
        self, key: str, content_type: str, expires_s: int = 900
    ) -> str | None:
        """Short-lived URL for a direct browser-to-R2 upload (notes, images)."""
        return self._get_client().generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self._settings.r2_bucket,
                "Key": key,
                "ContentType": content_type,
            },
            ExpiresIn=expires_s,
        )


class LocalObjectStorage:
    """Development adapter: files live under STORAGE_LOCAL_DIR/objects."""

    backend = "local"
    enabled = True

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root) / "objects"
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        candidate = (self.root / key).resolve()
        if not candidate.is_relative_to(self.root.resolve()):
            raise ValueError("Object key escapes the storage root.")
        return candidate

    def _put_sync(self, key: str, path: Path) -> None:
        target = self._resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)

    async def put_file(self, key: str, path: Path, content_type: str = "application/octet-stream") -> None:
        await asyncio.to_thread(self._put_sync, key, path)

    async def delete(self, key: str) -> None:
        target = self._resolve(key)
        await asyncio.to_thread(target.unlink, missing_ok=True)

    def local_path(self, key: str) -> Path | None:
        target = self._resolve(key)
        return target if target.is_file() else None

    def presigned_get_url(self, key: str, expires_s: int = 3600) -> str | None:
        return None

    def presigned_put_url(
        self, key: str, content_type: str, expires_s: int = 900
    ) -> str | None:
        return None


class NoopObjectStorage:
    backend = "off"
    enabled = False

    async def put_file(self, key: str, path: Path, content_type: str = "application/octet-stream") -> None:
        logger.debug("Object storage is off; dropping %s", key)

    async def delete(self, key: str) -> None:
        return None

    def local_path(self, key: str) -> Path | None:
        return None

    def presigned_get_url(self, key: str, expires_s: int = 3600) -> str | None:
        return None

    def presigned_put_url(
        self, key: str, content_type: str, expires_s: int = 900
    ) -> str | None:
        return None


def build_object_storage(settings: Settings) -> ObjectStorage:
    mode = (settings.object_storage or "auto").lower()
    if mode == "off":
        return NoopObjectStorage()
    if mode == "r2":
        return R2ObjectStorage(settings)
    if mode == "local":
        return LocalObjectStorage(settings.storage_local_dir)
    if mode == "auto":
        if settings.r2_configured:
            return R2ObjectStorage(settings)
        return LocalObjectStorage(settings.storage_local_dir)
    raise RuntimeError(f"Unknown OBJECT_STORAGE value: {settings.object_storage}")


@lru_cache
def get_object_storage() -> ObjectStorage:
    settings = get_settings()
    storage = build_object_storage(settings)
    logger.info("Object storage backend: %s", storage.backend)
    return storage


__all__ = [
    "LocalObjectStorage",
    "NoopObjectStorage",
    "ObjectStorage",
    "R2ObjectStorage",
    "audio_key",
    "build_object_storage",
    "get_object_storage",
    "object_key",
]
