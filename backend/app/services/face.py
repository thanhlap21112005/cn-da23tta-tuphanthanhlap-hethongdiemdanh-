"""In-memory InsightFace processing. This module never writes biometrics to logs."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import time

import numpy as np
from insightface.app import FaceAnalysis

from ..core.config import settings

MODEL_NAME = "buffalo_l"
EMBEDDING_DIMENSION = 512


class FaceProcessingError(ValueError):
    """A safe, client-facing image or face-processing failure."""


@dataclass(frozen=True)
class DetectedFace:
    bbox: list[float]
    detection_score: float
    embedding: np.ndarray
    landmarks: list[list[float]] | None = None


@dataclass(frozen=True)
class FaceAnalysisResult:
    faces: list[DetectedFace]
    processing_time_ms: float


class FaceService:
    """Load buffalo_l once per backend process and analyse BGR images."""

    def __init__(self) -> None:
        self.model_name = MODEL_NAME
        self.provider = "CPUExecutionProvider"
        self._app = FaceAnalysis(name=self.model_name, providers=[self.provider])
        self._app.prepare(ctx_id=-1, det_size=(settings.face_detection_size, settings.face_detection_size))

    def analyse(self, image: np.ndarray) -> FaceAnalysisResult:
        started_at = time.perf_counter()
        raw_faces = self._app.get(image)
        elapsed_ms = (time.perf_counter() - started_at) * 1000
        faces: list[DetectedFace] = []
        for face in raw_faces:
            embedding = np.asarray(face.embedding, dtype=np.float32).reshape(-1)
            if embedding.size != EMBEDDING_DIMENSION or not np.isfinite(embedding).all():
                raise FaceProcessingError("Embedding từ model không hợp lệ.")
            faces.append(
                DetectedFace(
                    bbox=[float(value) for value in np.asarray(face.bbox).reshape(-1).tolist()],
                    detection_score=float(face.det_score),
                    embedding=embedding,
                    landmarks=np.asarray(getattr(face, "kps", []), dtype=np.float32).reshape(-1, 2).astype(float).tolist() if getattr(face, "kps", None) is not None else None,
                )
            )
        return FaceAnalysisResult(faces=faces, processing_time_ms=round(elapsed_ms, 2))


@lru_cache(maxsize=1)
def get_face_service() -> FaceService:
    return FaceService()


def normalize_embedding(embedding: np.ndarray) -> np.ndarray:
    vector = np.asarray(embedding, dtype=np.float32).reshape(-1)
    if vector.size != EMBEDDING_DIMENSION or not np.isfinite(vector).all():
        raise FaceProcessingError("Embedding phải gồm 512 số hữu hạn.")
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        raise FaceProcessingError("Embedding có norm bằng 0.")
    return vector / norm


def validate_face_quality(face: DetectedFace) -> None:
    x1, y1, x2, y2 = face.bbox
    if x2 - x1 < settings.min_face_width_px or y2 - y1 < settings.min_face_height_px:
        raise FaceProcessingError("Khuôn mặt quá nhỏ; cần ảnh rõ hơn.")
    if face.detection_score < settings.min_face_detection_score:
        raise FaceProcessingError("Độ tin cậy phát hiện khuôn mặt chưa đủ.")
