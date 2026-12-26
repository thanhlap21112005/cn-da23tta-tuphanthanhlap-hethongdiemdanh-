"""At-rest encryption for consented face images (AES-256-GCM).

File layout: MAGIC (8 bytes) | nonce (12 bytes) | ciphertext + GCM tag (16 bytes).
The image's relative path is bound as associated data, so an encrypted file
cannot be swapped onto another student's path without failing authentication.
The key comes from FACE_IMAGE_ENCRYPTION_KEY (URL-safe base64 of 32 bytes).
"""

from __future__ import annotations

import base64
import binascii
import os
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ..core.environment import load_local_environment

MAGIC = b"FAENC\x00\x01\x00"
NONCE_SIZE = 12
KEY_ENV = "FACE_IMAGE_ENCRYPTION_KEY"


class FaceImageCryptoError(RuntimeError):
    """The key is missing/invalid or an encrypted image failed authentication."""


def generate_key() -> str:
    return base64.urlsafe_b64encode(AESGCM.generate_key(bit_length=256)).decode("ascii")


@lru_cache(maxsize=1)
def _cipher() -> AESGCM:
    load_local_environment()
    encoded = os.getenv(KEY_ENV, "").strip()
    if not encoded:
        raise FaceImageCryptoError(
            f"Chưa cấu hình {KEY_ENV} trong backend/.env; không thể đọc/ghi ảnh khuôn mặt."
        )
    try:
        key = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    except (binascii.Error, ValueError) as exc:
        raise FaceImageCryptoError(f"{KEY_ENV} không phải base64 hợp lệ.") from exc
    if len(key) != 32:
        raise FaceImageCryptoError(f"{KEY_ENV} phải là khóa 32 byte (AES-256).")
    return AESGCM(key)


def is_encrypted(blob: bytes) -> bool:
    return blob.startswith(MAGIC)


def encrypt(plaintext: bytes, associated_data: str) -> bytes:
    nonce = os.urandom(NONCE_SIZE)
    return MAGIC + nonce + _cipher().encrypt(nonce, plaintext, associated_data.encode("utf-8"))


def decrypt(blob: bytes, associated_data: str) -> bytes:
    if not is_encrypted(blob):
        raise FaceImageCryptoError("Tệp ảnh khuôn mặt chưa được mã hóa.")
    nonce = blob[len(MAGIC):len(MAGIC) + NONCE_SIZE]
    try:
        return _cipher().decrypt(nonce, blob[len(MAGIC) + NONCE_SIZE:], associated_data.encode("utf-8"))
    except InvalidTag as exc:
        raise FaceImageCryptoError("Ảnh khuôn mặt bị sửa đổi hoặc sai khóa giải mã.") from exc
