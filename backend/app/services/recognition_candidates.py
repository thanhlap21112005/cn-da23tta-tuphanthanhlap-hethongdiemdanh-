"""Short-lived, invalidatable recognition candidates for live attendance.

The database remains the source of truth.  This cache only avoids decoding and
normalising the same JSON embeddings on every camera frame; writes explicitly
invalidate it and the TTL also covers changes made by another process.

Scoring: each student has an L2-normalised centroid plus the per-image samples
of the current registration.  A student's score for a query is

    max(query · centroid, mean of the K highest query · sample)

The centroid is robust for a frontal face; the nearest samples cover poses
(left/right/up/down) that were captured during enrollment but are blurred
together in the centroid.  Taking the maximum never lowers a score relative to
the centroid-only protocol, and the margin and multi-frame checks still guard
against confusing two students.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import threading
import time

import numpy as np
from sqlalchemy.orm import Session

from ..core.config import settings
from ..repositories import faces as face_repository
from .face import EMBEDDING_DIMENSION, FaceProcessingError, MODEL_NAME, normalize_embedding


@dataclass(frozen=True)
class RecognitionCandidates:
    student_ids: tuple[str, ...]
    student_codes: tuple[str, ...]
    full_names: tuple[str, ...]
    # (S, 512) normalised centroids.
    embeddings: np.ndarray
    # (S, M, 512) normalised samples, zero-padded; sample_counts[s] are valid.
    samples: np.ndarray
    sample_counts: np.ndarray

    @classmethod
    def from_vectors(
        cls,
        student_ids: list[str],
        centroids: list[np.ndarray],
        samples_by_student: dict[str, list[np.ndarray]] | None = None,
        student_codes: list[str] | None = None,
        full_names: list[str] | None = None,
    ) -> "RecognitionCandidates":
        samples_by_student = samples_by_student or {}
        width = max((len(samples_by_student.get(student_id, [])) for student_id in student_ids), default=0)
        samples = np.zeros((len(student_ids), width, EMBEDDING_DIMENSION), dtype=np.float32)
        counts = np.zeros(len(student_ids), dtype=np.int64)
        for row, student_id in enumerate(student_ids):
            vectors = samples_by_student.get(student_id, [])
            if vectors:
                samples[row, :len(vectors)] = np.stack(vectors)
                counts[row] = len(vectors)
        return cls(
            student_ids=tuple(student_ids),
            student_codes=tuple(student_codes or student_ids),
            full_names=tuple(full_names or student_ids),
            embeddings=np.stack(centroids).astype(np.float32, copy=False) if centroids else np.empty((0, EMBEDDING_DIMENSION), dtype=np.float32),
            samples=samples,
            sample_counts=counts,
        )

    def score(self, queries: np.ndarray) -> np.ndarray:
        """Cosine score of every query (F, 512) against every student -> (F, S), clipped to [-1, 1]."""
        query = np.atleast_2d(np.asarray(queries, dtype=np.float32))
        scores = query @ self.embeddings.T
        if self.samples.shape[1]:
            similarities = np.einsum("fd,smd->fsm", query, self.samples)
            valid = np.arange(self.samples.shape[1])[None, :] < self.sample_counts[:, None]
            ordered = -np.sort(-np.where(valid[None], similarities, -np.inf), axis=2)
            top_k = np.minimum(self.sample_counts, settings.recognition_sample_top_k)
            cumulative = np.cumsum(np.where(np.isfinite(ordered), ordered, 0.0), axis=2)
            index = np.broadcast_to(np.maximum(top_k - 1, 0)[None, :, None], (query.shape[0], len(top_k), 1))
            nearest = np.take_along_axis(cumulative, index, axis=2)[..., 0] / np.maximum(top_k, 1)
            scores = np.maximum(scores, np.where(top_k[None, :] > 0, nearest, -np.inf))
        return np.clip(scores, -1.0, 1.0)


_cache: dict[str | None, tuple[int, float, RecognitionCandidates]] = {}
_cache_lock = threading.Lock()
_revision = 0


def invalidate_recognition_candidates() -> None:
    """Make the next request reload candidates after a biometric/student write."""
    global _revision
    with _cache_lock:
        _revision += 1
        _cache.clear()


def get_recognition_candidates(db: Session, class_id: str | None) -> RecognitionCandidates:
    """Return centroid and sample matrices suitable for fast vectorised scoring."""
    now = time.monotonic()
    with _cache_lock:
        revision = _revision
        cached = _cache.get(class_id)
        if cached and cached[0] == revision and cached[1] > now:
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
    centroids: list[np.ndarray] = []
    seen: set[str] = set()
    for template in templates:
        if template.student.id in seen:
            continue
        try:
            vector = normalize_embedding(np.asarray(template.embedding, dtype=np.float32))
        except FaceProcessingError:
            continue
        seen.add(template.student.id)
        student_ids.append(template.student.id)
        student_codes.append(template.student.student_code)
        full_names.append(template.student.full_name)
        centroids.append(vector)

    samples: dict[str, list[np.ndarray]] = defaultdict(list)
    for student_id, embedding in face_repository.active_samples_for_students(db, MODEL_NAME, student_ids):
        try:
            samples[student_id].append(normalize_embedding(np.asarray(embedding, dtype=np.float32)))
        except FaceProcessingError:
            continue

    candidates = RecognitionCandidates.from_vectors(student_ids, centroids, samples, student_codes, full_names)
    with _cache_lock:
        # Do not cache a result computed before a concurrent invalidation.
        if revision == _revision:
            _cache[class_id] = (revision, now + settings.recognition_candidate_cache_seconds, candidates)
    return candidates
