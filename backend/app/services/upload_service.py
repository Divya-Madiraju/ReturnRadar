"""Secure file upload validation, magic-byte verification, and sanitized storage."""

import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import DomainNotFoundError, DomainValidationError
from app.models.auth import User
from app.models.returns import ReturnRequest
from app.services.auth_service import record_audit_event

ALLOWED_MIME_EXTENSIONS: dict[str, tuple[str, ...]] = {
    "image/png": (".png",),
    "image/jpeg": (".jpg", ".jpeg"),
    "image/webp": (".webp",),
    "application/pdf": (".pdf",),
    "text/plain": (".txt",),
}


def _verify_magic_bytes(content: bytes, content_type: str) -> None:
    if content_type == "image/png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise DomainValidationError("File bytes do not match PNG signature")
    if content_type == "image/jpeg" and not content.startswith(b"\xff\xd8\xff"):
        raise DomainValidationError("File bytes do not match JPEG signature")
    if content_type == "image/webp" and not (
        content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    ):
        raise DomainValidationError("File bytes do not match WEBP signature")
    if content_type == "application/pdf" and not content.startswith(b"%PDF"):
        raise DomainValidationError("File bytes do not match PDF signature")


def store_verified_upload(
    *,
    filename: str,
    content_type: str,
    content: bytes,
    subdir: str = "returns",
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate MIME, magic bytes, and size, then write sanitized file under base_dir."""
    settings = get_settings()
    if content_type not in ALLOWED_MIME_EXTENSIONS:
        raise DomainValidationError(f"Unsupported upload content type '{content_type}'")

    safe_name = Path(filename or "document").name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_MIME_EXTENSIONS[content_type]:
        raise DomainValidationError(
            f"File extension '{ext}' does not match content type '{content_type}'"
        )

    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) == 0 or len(content) > max_bytes:
        raise DomainValidationError(
            f"Upload size must be between 1 byte and {settings.max_upload_mb} MB"
        )

    _verify_magic_bytes(content, content_type)

    root = (base_dir or settings.upload_dir).resolve()
    target_dir = (root / subdir).resolve()
    if not target_dir.is_relative_to(root):
        raise DomainValidationError("Invalid upload target directory")
    target_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    target_path = (target_dir / stored_name).resolve()
    if not target_path.is_relative_to(target_dir):
        raise DomainValidationError("Invalid upload path")

    target_path.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    return {
        "id": uuid.uuid4().hex,
        "original_filename": safe_name,
        "stored_path": f"{subdir}/{stored_name}",
        "content_type": content_type,
        "size_bytes": len(content),
        "sha256": digest,
        "uploaded_at": datetime.now(UTC).isoformat(),
    }


async def attach_return_document(
    db: Session,
    *,
    return_id: uuid.UUID,
    file: UploadFile,
    actor: User,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Read and validate uploaded file and attach metadata to return_request."""
    req = db.get(ReturnRequest, return_id)
    if req is None:
        raise DomainNotFoundError("Return request not found")

    raw = await file.read()
    meta = store_verified_upload(
        filename=file.filename or "upload.bin",
        content_type=file.content_type or "",
        content=raw,
        subdir=f"returns/{return_id}",
        base_dir=base_dir,
    )
    docs = list(req.documentation_files or [])
    docs.append(meta)
    req.documentation_files = docs
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="return.document_uploaded",
        entity_type="return_request",
        entity_id=str(req.id),
        details={"filename": meta["original_filename"], "sha256": meta["sha256"]},
    )
    db.commit()
    return meta
