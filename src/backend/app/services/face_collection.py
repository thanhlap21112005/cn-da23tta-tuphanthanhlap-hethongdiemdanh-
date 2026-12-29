"""Capture validation and private file storage for face-registration sessions."""

from __future__ import annotations

import hashlib
from pathlib import Path

import cv2
import numpy as np

from ..core.config import settings
from . import face_image_crypto
from .face import DetectedFace, FaceProcessingError, estimate_yaw

FACE_IMAGE_ROOT = Path(__file__).resolve().parents[2] / "data" / "face-images"


def capture_quality(image: np.ndarray, face: DetectedFace) -> tuple[float, float, float | None]:
    x1, y1, x2, y2 = (max(0, int(value)) for value in face.bbox)
    crop = image[y1:y2, x1:x2]
    if crop.size == 0:
        raise FaceProcessingError("Không thể lấy vùng khuôn mặt để kiểm tra chất lượng.")
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    brightness = float(np.mean(gray))
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if not settings.min_face_brightness <= brightness <= settings.max_face_brightness:
        raise FaceProcessingError("Ánh sáng khuôn mặt chưa phù hợp; hãy di chuyển đến nơi đủ sáng.")
    if sharpness < settings.min_face_sharpness:
        raise FaceProcessingError("Ảnh khuôn mặt bị mờ; hãy giữ yên camera và chụp lại.")
    yaw = estimate_yaw(face.landmarks)
    return round(brightness, 2), round(sharpness, 2), yaw


def pose_instruction(collected_count: int) -> str:
    prompts = ("Nhìn thẳng vào camera", "Quay nhẹ sang trái", "Quay nhẹ sang phải", "Hơi ngẩng đầu", "Hơi cúi đầu")
    return prompts[collected_count % len(prompts)]


def persist_image(payload: bytes, student_code: str, version: int) -> tuple[str, str]:
    """Store the JPEG encrypted at rest; the digest is of the plaintext image."""
    digest = hashlib.sha256(payload).hexdigest()
    relative = Path(student_code) / f"v{version}" / f"{digest}.jpg"
    path = FACE_IMAGE_ROOT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(face_image_crypto.encrypt(payload, relative.as_posix()))
    return relative.as_posix(), digest


def read_image_bytes(relative_path: str) -> bytes:
    """Return the decrypted JPEG bytes of a stored registration image."""
    blob = image_path(relative_path).read_bytes()
    if not face_image_crypto.is_encrypted(blob):
        return blob  # legacy file not yet migrated by scripts/encrypt_face_images.py
    return face_image_crypto.decrypt(blob, Path(relative_path).as_posix())


def image_path(relative_path: str) -> Path:
    root = FACE_IMAGE_ROOT.resolve()
    path = (root / relative_path).resolve()
    if root not in path.parents:
        raise FaceProcessingError("Đường dẫn ảnh đăng ký không hợp lệ.")
    return path
