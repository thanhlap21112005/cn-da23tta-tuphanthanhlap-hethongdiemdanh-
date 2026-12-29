"""Batch embedding extraction for a collected registration version."""

from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np

from ..core.config import settings
from .face import FaceProcessingError, FaceService, normalize_embedding, validate_face_quality
from .face_collection import read_image_bytes


def representative_embedding(embeddings: list[np.ndarray]) -> np.ndarray:
    """Create the L2-normalized ArcFace centroid used as one student template.

    ArcFace features are compared by cosine similarity.  Normalizing every
    sample and the resulting centroid keeps the persisted template on the same
    unit hypersphere as a live query.
    """
    if not embeddings:
        raise FaceProcessingError("Không có embedding hợp lệ để tạo vector đại diện.")
    return normalize_embedding(np.mean(embeddings, axis=0))


def extract_embeddings(image_paths: list[str], service: FaceService) -> tuple[list[tuple[int, np.ndarray]], int, float]:
    started = time.perf_counter()
    valid: list[tuple[int, np.ndarray]] = []
    for index, relative_path in enumerate(image_paths):
        data = np.frombuffer(read_image_bytes(relative_path), dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            continue
        try:
            result = service.analyse(image)
            if len(result.faces) != 1:
                continue
            validate_face_quality(result.faces[0])
            valid.append((index, normalize_embedding(result.faces[0].embedding)))
        except FaceProcessingError:
            continue
    if not valid:
        return [], 0, round((time.perf_counter() - started) * 1000, 2)
    mean = representative_embedding([embedding for _, embedding in valid])
    consistent = [(index, embedding) for index, embedding in valid if float(np.dot(embedding, mean)) >= settings.face_training_outlier_similarity]
    return consistent, len(valid), round((time.perf_counter() - started) * 1000, 2)
