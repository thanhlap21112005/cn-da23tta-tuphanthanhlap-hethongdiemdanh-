"""Short-lived, invalidatable recognition candidates for live attendance.

The database remains the source of truth.  This cache only avoids decoding and
normalising the same JSON embeddings on every camera frame; writes explicitly
invalidate it and the short TTL also covers changes made by another process.
"""

from __future__ import annotations

from dataclasses import dataclass
import time

import numpy as np
from sqlalchemy.orm import Session

from ..core.config import settings
from ..repositories import faces as face_repository
from .face import FaceProcessingError, MODEL_NAME, normalize_embedding


@dataclass(frozen=True)
class RecognitionCandidates:
    student_ids: tuple[str, ...]
    student_codes: tuple[str, ...]
    full_names: tuple[str, ...]
    embeddings: np.ndarray


_cache: dict[str | None, tuple[int, float, RecognitionCandidates]] = {}
_revision = 0


def invalidate_recognition_candidates() -> None:
    """Make the next request reload candidates after a biometric/student write."""
    global _revision
    _revision += 1
    _cache.clear()


def get_recognition_candidates(db: Session, class_id: str | None) -> RecognitionCandidates:
    """Return a vector matrix suitable for one fast matrix multiplication."""
    now = time.monotonic()
    cached = _cache.get(class_id)
    if cached and cached[0] == _revision and cached[1] > now:
        return cached[2]

    templates = (
        face_repository.trained_faces_for_class(db, MODEL_NAME, class_id)
        if class_id
        else [template for template in face_repository.list_active_faces_for_model(db, MODEL_NAME)
              if template.student.face_status == "TRAINED" and template.student.face_registered]
    )
    student_ids: list[str] = []
    student_codes: list[str] = []
    full_names: list[str] = []
    vectors: list[np.ndarray] = []
    for template in templates:
        try:
            vector = normalize_embedding(np.asarray(template.embedding, dtype=np.float32))
        except FaceProcessingError:
            continue
        student_ids.append(template.student.id)
        student_codes.append(template.student.student_code)
        full_names.append(template.student.full_name)
        vectors.append(vector)

    candidates = RecognitionCandidates(
        student_ids=tuple(student_ids),
        student_codes=tuple(student_codes),
        full_names=tuple(full_names),
        embeddings=np.stack(vectors).astype(np.float32, copy=False) if vectors else np.empty((0, 512), dtype=np.float32),
    )
    _cache[class_id] = (_revision, now + settings.recognition_candidate_cache_seconds, candidates)
    return candidates
