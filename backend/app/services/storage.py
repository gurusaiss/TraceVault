from __future__ import annotations

import hashlib
import mimetypes
import re
import uuid
from pathlib import Path
from typing import Tuple

from app.core.config import get_settings

settings = get_settings()

ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
        "application/octet-stream",
    },
    ".xlsm": {
        "application/vnd.ms-excel.sheet.macroenabled.12",
        "application/zip",
        "application/octet-stream",
    },
    ".pptx": {
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/zip",
        "application/octet-stream",
    },
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".tif": {"image/tiff"},
    ".tiff": {"image/tiff"},
    ".txt": {"text/plain", "application/octet-stream"},
    ".csv": {"text/csv", "text/plain", "application/vnd.ms-excel", "application/octet-stream"},
    ".md": {"text/markdown", "text/plain", "application/octet-stream"},
}

MAGIC_SIGNATURES: dict[str, list[bytes]] = {
    ".pdf": [b"%PDF-"],
    ".docx": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
    ".xlsx": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
    ".xlsm": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
    ".pptx": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".tif": [b"II*\x00", b"MM\x00*"],
    ".tiff": [b"II*\x00", b"MM\x00*"],
}


class FileValidationError(ValueError):
    pass


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name.strip()
    base = re.sub(r"[^\w.\- ()\[\]]+", "_", base)
    return base[:240] or "unnamed_document"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def classify_document_type(filename: str, ext: str) -> str:
    lower = filename.lower()
    if any(k in lower for k in ["p&id", "pid", "piping", "instrumentation"]):
        return "pid_drawing"
    if any(k in lower for k in ["pfd", "process_flow", "process flow", "flowsheet"]):
        return "pfd_drawing"
    if any(k in lower for k in ["dwg", "drawing", "layout", "schematic", "isometric", "iso"]):
        return "engineering_drawing"
    if ext in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
        return "engineering_drawing"
    if ext in {".xlsx", ".xlsm", ".csv"}:
        return "calculation_workbook"
    if ext == ".pptx":
        return "presentation"
    if any(k in lower for k in ["spec", "specification", "datasheet", "data sheet"]):
        return "specification"
    if any(k in lower for k in ["sop", "manual", "procedure", "guideline"]):
        return "manual"
    return "technical_report"


def validate_upload(filename: str, content_type: str | None, data: bytes) -> Tuple[str, str, str]:
    """Validate extension, size, non-empty content, and magic bytes.

    Returns (safe_filename, ext, canonical_mime).
    """
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext in {".doc", ".xls", ".ppt"}:
        raise FileValidationError(
            f"Old Office format '{ext}' is not supported directly. Please save it as '{ext}x' and upload again."
        )

    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS.keys()))}"
        )

    if not data or len(data) == 0:
        raise FileValidationError("File is empty (0 bytes).")

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(data) > max_bytes:
        raise FileValidationError(f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB.")

    # Verify magic bytes for binary formats
    sigs = MAGIC_SIGNATURES.get(ext)
    if sigs and not any(data.startswith(sig) for sig in sigs):
        raise FileValidationError(
            f"File content signature does not match extension '{ext}'. File may be corrupted or mislabeled."
        )

    guessed_mime, _ = mimetypes.guess_type(safe_name)
    canonical_mime = guessed_mime or content_type or "application/octet-stream"
    return safe_name, ext, canonical_mime


def save_to_vault(data: bytes, ext: str, subdir: str = "documents") -> str:
    """Persist bytes under a UUID storage key inside the private vault."""
    folder = settings.storage_path / subdir
    folder.mkdir(parents=True, exist_ok=True)
    storage_key = f"{subdir}/{uuid.uuid4().hex}{ext.lower()}"
    target = settings.storage_path / storage_key
    target.write_bytes(data)
    return storage_key


def resolve_vault_path(storage_key: str) -> Path:
    base = settings.storage_path.resolve()
    resolved = (base / storage_key).resolve()
    if not str(resolved).startswith(str(base)):
        raise ValueError("Invalid storage key path traversal attempt detected.")
    return resolved


def delete_from_vault(storage_key: str) -> None:
    try:
        path = resolve_vault_path(storage_key)
        if path.exists() and path.is_file():
            path.unlink()
    except Exception:
        pass
