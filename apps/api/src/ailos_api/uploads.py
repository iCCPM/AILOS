"""Local image upload storage — TP-23 CaptureMistakePhoto / homework photo pipeline.

Storage root: AILOS_UPLOAD_DIR env (default: apps/api/.uploads).
Returns opaque image_ref ids consumable by OCR adapters (CI Stub).

Upload transport is JSON (base64) to avoid unapproved multipart dependency;
field names stay aligned with contracts (image_ref).
"""

from __future__ import annotations

import base64
import binascii
import os
import re
from pathlib import Path
from typing import Any
from uuid import uuid4

_SAFE_EXT = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif"})
_REF_RE = re.compile(r"^img-[0-9a-f]{32}$")


def upload_root() -> Path:
    raw = os.environ.get("AILOS_UPLOAD_DIR", "").strip()
    if raw:
        root = Path(raw)
    else:
        root = Path(__file__).resolve().parents[2] / ".uploads"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _ext_from_filename(filename: str | None, content_type: str | None) -> str:
    if filename:
        suffix = Path(filename).suffix.lower()
        if suffix in _SAFE_EXT:
            return suffix
    if content_type:
        ct = content_type.lower().split(";")[0].strip()
        mapping = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "image/gif": ".gif",
        }
        if ct in mapping:
            return mapping[ct]
    return ".jpg"


def store_image_bytes(
    data: bytes,
    *,
    filename: str | None = None,
    content_type: str | None = None,
) -> str:
    """Persist bytes; return image_ref id (e.g. img-<32hex>)."""
    if not data:
        raise ValueError("empty image upload")
    ext = _ext_from_filename(filename, content_type)
    image_ref = f"img-{uuid4().hex}"
    path = upload_root() / f"{image_ref}{ext}"
    path.write_bytes(data)
    meta = upload_root() / f"{image_ref}.path"
    meta.write_text(str(path.name), encoding="utf-8")
    return image_ref


def store_image_from_payload(payload: dict[str, Any]) -> str:
    """Accept { data_base64, filename?, content_type? } → image_ref."""
    raw_b64 = payload.get("data_base64")
    if not isinstance(raw_b64, str) or not raw_b64.strip():
        raise ValueError("data_base64 is required")
    text = raw_b64.strip()
    if "," in text and text.lower().startswith("data:"):
        text = text.split(",", 1)[1]
    try:
        data = base64.b64decode(text, validate=False)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("invalid data_base64") from exc
    filename = payload.get("filename")
    content_type = payload.get("content_type")
    return store_image_bytes(
        data,
        filename=str(filename) if filename else None,
        content_type=str(content_type) if content_type else None,
    )


def resolve_image_path(image_ref: str) -> Path | None:
    """Resolve stored file for an image_ref; None if missing."""
    ref = (image_ref or "").strip()
    if not _REF_RE.match(ref):
        return None
    meta = upload_root() / f"{ref}.path"
    if not meta.is_file():
        return None
    name = meta.read_text(encoding="utf-8").strip()
    path = upload_root() / name
    return path if path.is_file() else None
