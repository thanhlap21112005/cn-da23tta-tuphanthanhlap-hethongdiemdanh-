"""Strict, memory-only decoding for face-upload endpoints."""

from __future__ import annotations

import cv2
import numpy as np
from fastapi import HTTPException, UploadFile, status

from ..core.config import settings

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_JPEG_SIGNATURE = b"\xff\xd8\xff"
_ALLOWED_MEDIA_TYPES = {"image/jpeg", "image/png"}


def _detect_media_type(payload: bytes) -> str | None:
    if payload.startswith(_PNG_SIGNATURE):
        return "image/png"
    if payload.startswith(_JPEG_SIGNATURE):
        return "image/jpeg"
    return None


def _declared_type(upload: UploadFile) -> str:
    declared_type = (upload.content_type or "").casefold()
    if declared_type and declared_type not in _ALLOWED_MEDIA_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Chỉ chấp nhận ảnh JPG, JPEG hoặc PNG.")
    return declared_type


def _decode(payload: bytes, declared_type: str) -> np.ndarray:
    if not payload:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "File ảnh đang trống.")
    if len(payload) > settings.max_face_upload_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Ảnh vượt quá dung lượng cho phép.")

    actual_type = _detect_media_type(payload)
    if actual_type is None or (declared_type and actual_type != declared_type):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Định dạng nội dung ảnh không hợp lệ.")

    image = cv2.imdecode(np.frombuffer(payload, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None or image.ndim != 3 or image.shape[2] != 3:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Không thể giải mã ảnh hợp lệ.")
    height, width = image.shape[:2]
    if not width or not height or max(width, height) > settings.max_face_image_dimension:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Kích thước ảnh vượt quá giới hạn cho phép.")
    return image


async def decode_uploaded_face_image(upload: UploadFile) -> np.ndarray:
    """Read only JPEG/PNG bytes from the request; never persist the original."""
    declared_type = _declared_type(upload)
    return _decode(await upload.read(settings.max_face_upload_bytes + 1), declared_type)


def read_uploaded_face_image(upload: UploadFile) -> np.ndarray:
    """Synchronous variant for endpoints that run in FastAPI's threadpool.

    Face analysis is CPU-bound; running it in a plain ``def`` endpoint keeps the
    event loop free for every other request while InsightFace is working.
    """
    declared_type = _declared_type(upload)
    upload.file.seek(0)
    return _decode(upload.file.read(settings.max_face_upload_bytes + 1), declared_type)
