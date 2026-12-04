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
    recognition_candidate_cache_seconds: float = max(0.1, float(os.getenv("FACE_RECOGNITION_CANDIDATE_CACHE_SECONDS", "10")))
    # Detector input size (multiple of 32). 640 finds small faces in a group
    # frame; 800-1024 reaches farther at a higher CPU cost.
    face_detection_size: int = min(1280, max(320, int(os.getenv("FACE_DETECTION_SIZE", "640")) // 32 * 32))
    # Recognition-only quality gates. Enrollment keeps the stricter
    # FACE_MIN_WIDTH_PX/HEIGHT_PX; live group frames allow smaller faces.
    # Measured on buffalo_l: from ~45 px the embedding stays >= 0.94 cosine to
    # the full-resolution face; 48 px leaves headroom for camera noise.
    recognition_min_face_px: int = max(32, int(os.getenv("FACE_RECOGNITION_MIN_FACE_PX", "48")))
    # |yaw| is the nose offset from the eye midpoint divided by eye distance:
    # ~0 frontal, ~0.55 is roughly a 40-degree head turn.
    recognition_max_yaw: float = float(os.getenv("FACE_RECOGNITION_MAX_YAW", "0.55"))
    # A student's score is max(centroid similarity, mean of the K closest
    # enrollment samples), so a turned head can still match its nearest poses.
    recognition_sample_top_k: int = max(1, int(os.getenv("FACE_RECOGNITION_SAMPLE_TOP_K", "3")))
    # Recent frame embeddings of one tracked face are averaged before matching.
    recognition_track_history: int = max(1, int(os.getenv("FACE_RECOGNITION_TRACK_HISTORY", "5")))
    # A detection joins an existing track only if it also looks like it.
    recognition_track_min_similarity: float = float(os.getenv("FACE_RECOGNITION_TRACK_MIN_SIMILARITY", "0.35"))
    min_face_brightness: float = float(os.getenv("FACE_MIN_BRIGHTNESS", "45"))
    max_face_brightness: float = float(os.getenv("FACE_MAX_BRIGHTNESS", "215"))
    min_face_sharpness: float = float(os.getenv("FACE_MIN_SHARPNESS", "45"))
    # A recognized student arriving later than this after the session start is
    # recorded as "Đi trễ" instead of "Có mặt".
    attendance_late_after_minutes: int = max(0, int(os.getenv("ATTENDANCE_LATE_AFTER_MINUTES", "15")))
    # Load InsightFace in the background at startup so the first camera frame
    # does not wait for model initialisation (or its first download).
    face_preload_model: bool = os.getenv("FACE_PRELOAD_MODEL", "1").strip().casefold() not in {"0", "false", "no"}


settings = Settings()
