from __future__ import annotations

from dataclasses import dataclass
import os

from .environment import load_local_environment

load_local_environment()


def _optional_float(name: str) -> float | None:
    value = os.getenv(name, "").strip()
    if not value:
        return None
    try:
        result = float(value)
    except ValueError as exc:
        raise RuntimeError(f"{name} phải là số thực trong khoảng 0 đến 1.") from exc
    if not 0.0 <= result <= 1.0:
        raise RuntimeError(f"{name} phải nằm trong khoảng 0 đến 1.")
    return result


@dataclass(frozen=True)
class Settings:
    app_name: str = "FaceAttendance API"
    api_prefix: str = "/api"
    cors_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    )
    # Phase 8 chưa có authentication thực. Vì vậy API sinh trắc học chỉ có thể
    # bật cục bộ cho development, với khóa tách riêng; production phải thay bằng
    # authentication/authorization thực trước khi bật.
    max_face_upload_bytes: int = int(os.getenv("FACE_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
    max_face_image_dimension: int = int(os.getenv("FACE_MAX_IMAGE_DIMENSION", "4096"))
    min_face_width_px: int = int(os.getenv("FACE_MIN_WIDTH_PX", "80"))
    min_face_height_px: int = int(os.getenv("FACE_MIN_HEIGHT_PX", "80"))
    min_face_detection_score: float = float(os.getenv("FACE_MIN_DETECTION_SCORE", "0.60"))
    # None nghĩa là chưa có ngưỡng được kiểm định: recognition chỉ trả kết quả
    # thử nghiệm, không xác nhận danh tính.
    recognition_threshold: float | None = _optional_float("FACE_RECOGNITION_THRESHOLD")
    # Workflow settings are intentionally explicit. The identity threshold has
    # no default because it must be validated with a representative dataset.
    face_collection_target: int = int(os.getenv("FACE_COLLECTION_TARGET", "25"))
    face_training_min_samples: int = int(os.getenv("FACE_TRAINING_MIN_SAMPLES", "20"))
    face_training_outlier_similarity: float = float(os.getenv("FACE_TRAINING_OUTLIER_SIMILARITY", "0.35"))
    recognition_min_margin: float = float(os.getenv("FACE_RECOGNITION_MIN_MARGIN", "0.03"))
    recognition_stable_frames: int = int(os.getenv("FACE_RECOGNITION_STABLE_FRAMES", "3"))
    # A count is meaningful only for consecutive frames, not for matches
    # separated by a camera pause or another person.
    recognition_stability_window_seconds: float = float(
        os.getenv("FACE_RECOGNITION_STABILITY_WINDOW_SECONDS", "5")
    )
    # Candidate vectors are reloaded quickly enough for a live enrollment or
    # student edit, while avoiding SQLite/JSON work on every camera frame.
    recognition_candidate_cache_seconds: float = max(0.1, float(os.getenv("FACE_RECOGNITION_CANDIDATE_CACHE_SECONDS", "2")))
    # 512 keeps CPU detection responsive for a close, single-person classroom
    # camera. It can be raised to 640 when small/distant faces are required.
    face_detection_size: int = min(640, max(320, int(os.getenv("FACE_DETECTION_SIZE", "512"))))
    min_face_brightness: float = float(os.getenv("FACE_MIN_BRIGHTNESS", "45"))
    max_face_brightness: float = float(os.getenv("FACE_MAX_BRIGHTNESS", "215"))
    min_face_sharpness: float = float(os.getenv("FACE_MIN_SHARPNESS", "45"))


settings = Settings()
