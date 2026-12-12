"""Object storage for uploaded and generated artifacts.

R2 is the production backend; local disk is the development fallback. Files
stream from disk, never through memory. Keys are server-generated and
date-partitioned. ``OBJECT_STORAGE`` selects ``auto | r2 | local | off``.
"""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import threading
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.settings import Settings, get_settings
from app.time_utils import to_local

logger = logging.getLogger(__name__)

_SAFE_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")

# Generated speech is read on every turn, so a local copy pays for itself.
# Recordings and uploads are one-shot and would only fill the disk.
CACHE_PREFIXES = ("tts/",)
CACHE_PRUNE_EVERY = 64


def object_key(*parts: str) -> str:
    """Join and validate a server-generated key against traversal."""
    cleaned = [str(part).strip("/") for part in parts if str(part).strip("/")]
    key = "/".join(cleaned)
    if not key or not _SAFE_KEY.match(key) or ".." in key.split("/"):
        raise ValueError(f"Invalid object key: {key!r}")
    return key


def audio_key(
    session_id: str,
    recording_id: str,
    *,
    now: datetime | None = None,
    track: str = "mic",
    question_number: int | None = None,
) -> str:
    """A date-partitioned key for one recorded track.

    ``track`` is mic, assistant or mix; a question segment includes its number.
    """
    moment = to_local(now or datetime.now(UTC))
    stem = f"q{int(question_number):02d}-{recording_id}" if question_number else recording_id
    filename = f"{stem}.wav" if track == "mic" else f"{stem}-{track}.wav"
    return object_key(
        "audio",
        "sessions",
        f"{moment:%Y}",
        f"{moment:%m}",
        session_id,
        filename,
    )


def slugify(value: str | None, fallback: str = "student") -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return (slug[:40] or fallback)


def session_artifact_key(
    session_id: str,
    *,
    class_level: str | None,
    student_name: str | None,
    filename: str,
    now: datetime | None = None,
) -> str:
    """A readable transcript/export key: class, student, session, date."""
    moment = to_local(now or datetime.now(UTC))
    return object_key(
        "sessions",
        f"{moment:%Y}",
        f"{moment:%m}",
        f"{moment:%d}",
        slugify(class_level, "class"),
        slugify(student_name),
        session_id,
        filename,
    )


def material_image_key(
    user_id: str,
    upload_id: str,
    index: int,
    content_type: str,
    *,
    now: datetime | None = None,
) -> str:
    """A page photo lives under its own date/user/upload prefix."""
    suffix = {
        "image/png": "png",
        "image/webp": "webp",
        "image/heic": "heic",
        "image/heif": "heif",
    }.get((content_type or "").lower(), "jpg")
    moment = to_local(now or datetime.now(UTC))
    return object_key(
        "materials",
        f"{moment:%Y}",
        f"{moment:%m}",
        f"{moment:%d}",
        slugify(user_id, "user"),
        upload_id,
        f"page-{max(1, int(index)):02d}.{suffix}",
    )


class ObjectStorage(Protocol):
    backend: str
    enabled: bool

    async def put_file(self, key: str, path: Path, content_type: str = "application/octet-stream") -> None: ...

    async def get_bytes(self, key: str) -> bytes | None: ...

    async def exists(self, key: str) -> bool: ...

    async def delete(self, key: str) -> None: ...

    def local_path(self, key: str) -> Path | None: ...

    def presigned_get_url(self, key: str, expires_s: int = 3600) -> str | None: ...

    def presigned_put_url(
        self, key: str, content_type: str, expires_s: int = 900
    ) -> str | None: ...


class R2ObjectStorage:
    """Cloudflare R2 through boto3's S3 client; uploads stream from disk."""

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

    def _get_sync(self, key: str) -> bytes:
        response = self._get_client().get_object(Bucket=self._settings.r2_bucket, Key=key)
        return response["Body"].read()

    async def get_bytes(self, key: str) -> bytes | None:
        try:
            return await asyncio.to_thread(self._get_sync, key)
        except Exception:  # noqa: BLE001 - a broken object must read as a miss
            logger.warning("Object not readable from R2: %s", key)
            return None

    def _exists_sync(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self._get_client().head_object(Bucket=self._settings.r2_bucket, Key=key)
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
        return True

    async def exists(self, key: str) -> bool:
        # A missing object is a fact, not an outage. Any other error is an
        # outage and must reach the caller (only the compile path calls this).
        return await asyncio.to_thread(self._exists_sync, key)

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

    def _put_bytes_sync(self, key: str, data: bytes) -> None:
        target = self._resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        # A cache read must never observe half an object while a fill is in
        # flight, so write beside the target and replace it atomically.
        temp = target.with_name(f".{target.name}.{threading.get_ident()}.tmp")
        temp.write_bytes(data)
        temp.replace(target)

    async def put_bytes(self, key: str, data: bytes) -> None:
        await asyncio.to_thread(self._put_bytes_sync, key, data)

    async def get_bytes(self, key: str) -> bytes | None:
        target = self._resolve(key)
        if not target.is_file():
            return None
        return await asyncio.to_thread(target.read_bytes)

    def prune(self, prefix: str, max_bytes: int) -> int:
        """Delete the oldest cached objects until ``prefix`` fits the budget."""
        if max_bytes <= 0:
            return 0
        base = (self.root / prefix).resolve()
        if not base.is_dir() or not base.is_relative_to(self.root.resolve()):
            return 0
        entries: list[tuple[float, int, Path]] = []
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            stat = path.stat()
            entries.append((stat.st_mtime, stat.st_size, path))
        total = sum(size for _, size, _ in entries)
        removed = 0
        for _, size, path in sorted(entries, key=lambda entry: (entry[0], entry[2].name)):
            if total <= max_bytes:
                break
            try:
                path.unlink()
            except FileNotFoundError:
                continue
            total -= size
            removed += 1
        return removed

    async def exists(self, key: str) -> bool:
        return self._resolve(key).is_file()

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

    async def get_bytes(self, key: str) -> bytes | None:
        return None

    async def exists(self, key: str) -> bool:
        return False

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


class AutoObjectStorage:
    """R2 is canonical; local disk is a bounded hot cache and a fallback.

    ``auto`` never fails a lesson because storage is down; ``r2`` stays strict.
    Generated speech is mirrored locally so a warm process reads from disk.
    """

    backend = "auto"
    enabled = True

    def __init__(
        self,
        primary: ObjectStorage,
        fallback: ObjectStorage,
        *,
        cache_prefixes: tuple[str, ...] = CACHE_PREFIXES,
        cache_max_bytes: int = 0,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self._cache_prefixes = tuple(cache_prefixes)
        self._cache_max_bytes = max(0, int(cache_max_bytes))
        self._writes_since_prune = 0

    def _cacheable(self, key: str) -> bool:
        return any(key.startswith(prefix) for prefix in self._cache_prefixes)

    async def _mirror_file(self, key: str, path: Path, content_type: str) -> None:
        try:
            await self.fallback.put_file(key, path, content_type)
        except Exception:
            # The canonical copy is already in R2. A failed cache fill must
            # not turn a successful compile into a lesson outage.
            logger.warning("Could not cache %s locally", key, exc_info=True)

    async def _cache_bytes(self, key: str, data: bytes) -> None:
        put_bytes = getattr(self.fallback, "put_bytes", None)
        if put_bytes is None:
            return
        try:
            await put_bytes(key, data)
        except Exception:
            logger.warning("Could not cache %s locally", key, exc_info=True)

    async def prune_cache(self) -> int:
        """Trim every cached prefix to the configured budget."""
        if self._cache_max_bytes <= 0:
            return 0
        prune = getattr(self.fallback, "prune", None)
        if prune is None:
            return 0
        removed = 0
        for prefix in self._cache_prefixes:
            removed += await asyncio.to_thread(prune, prefix, self._cache_max_bytes)
        if removed:
            logger.info("Pruned %s cached speech objects", removed)
        return removed

    async def _maybe_prune(self) -> None:
        self._writes_since_prune += 1
        if self._writes_since_prune < CACHE_PRUNE_EVERY:
            return
        self._writes_since_prune = 0
        try:
            await self.prune_cache()
        except Exception:
            logger.warning("Local speech cache prune failed", exc_info=True)

    async def put_file(self, key: str, path: Path, content_type: str = "application/octet-stream") -> None:
        try:
            await self.primary.put_file(key, path, content_type)
        except Exception:
            logger.exception("Primary storage failed for %s; keeping it locally", key)
            await self.fallback.put_file(key, path, content_type)
            return
        if self._cacheable(key):
            await self._mirror_file(key, path, content_type)
            await self._maybe_prune()

    async def exists(self, key: str) -> bool:
        return await self.primary.exists(key) or await self.fallback.exists(key)

    async def delete(self, key: str) -> None:
        try:
            await self.primary.delete(key)
        except Exception:
            logger.exception("Primary storage delete failed for %s", key)
        await self.fallback.delete(key)

    async def get_bytes(self, key: str) -> bytes | None:
        # Prefer the local copy: it is a plain disk read and it is also the
        # copy the writer just verified.
        local = await self.fallback.get_bytes(key)
        if local is not None:
            return local
        try:
            data = await self.primary.get_bytes(key)
        except Exception:  # noqa: BLE001 - the local copy already missed; this is a miss
            return None
        if data is not None and self._cacheable(key):
            await self._cache_bytes(key, data)
            await self._maybe_prune()
        return data

    def local_path(self, key: str) -> Path | None:
        # A fallback copy is readable locally even when the primary is R2.
        return self.fallback.local_path(key)

    def presigned_get_url(self, key: str, expires_s: int = 3600) -> str | None:
        return self.primary.presigned_get_url(key, expires_s) or self.fallback.presigned_get_url(
            key, expires_s
        )

    def presigned_put_url(
        self, key: str, content_type: str, expires_s: int = 900
    ) -> str | None:
        return self.primary.presigned_put_url(key, content_type, expires_s)


def build_object_storage(settings: Settings) -> ObjectStorage:
    mode = (settings.object_storage or "auto").lower()
    if mode == "off":
        return NoopObjectStorage()
    if mode == "r2":
        return R2ObjectStorage(settings)
    if mode == "local":
        if settings.r2_configured and settings.tts_cache_enabled:
            # The warm clips live in R2. With local storage the tutor cannot
            # read them, so every line is synthesized fresh even though the
            # assets exist. Say so once at startup instead of hiding it in a
            # per-line debug log.
            logger.warning(
                "OBJECT_STORAGE=local while R2 is configured: stored speech "
                "will be re-synthesized. Use OBJECT_STORAGE=auto or r2 to read "
                "the prewarmed clips."
            )
        return LocalObjectStorage(settings.storage_local_dir)
    if mode == "auto":
        if settings.r2_configured:
            try:
                return AutoObjectStorage(
                    R2ObjectStorage(settings),
                    LocalObjectStorage(settings.storage_local_dir),
                    cache_max_bytes=settings.storage_cache_max_mb * 1024 * 1024,
                )
            except Exception:
                logger.exception("R2 is configured but unavailable; using local storage")
        return LocalObjectStorage(settings.storage_local_dir)
    raise RuntimeError(f"Unknown OBJECT_STORAGE value: {settings.object_storage}")


@lru_cache
def get_object_storage() -> ObjectStorage:
    settings = get_settings()
    storage = build_object_storage(settings)
    logger.info("Object storage backend: %s", storage.backend)
    return storage


__all__ = [
    "AutoObjectStorage",
    "LocalObjectStorage",
    "NoopObjectStorage",
    "ObjectStorage",
    "R2ObjectStorage",
    "audio_key",
    "build_object_storage",
    "get_object_storage",
    "material_image_key",
    "object_key",
]
