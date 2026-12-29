"""Follow each physical face across consecutive frames of one attendance scan.

Matching a single frame is noisy.  A track links detections of the same face
over time (by position and appearance), averages its recent embeddings before
identification, and counts how many consecutive frames produced the same
student.  Attendance is recorded only for a track that stays on one identity,
so a face flickering between two students never becomes "stable".
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import threading
import time

import numpy as np

from ..core.config import settings

ScanKey = tuple[str, str]  # (user_id, session_id)
_IOU_MATCH = 0.3
_CENTER_MATCH = 0.5  # centre distance as a fraction of the face width


@dataclass(eq=False)
class FaceTrack:
    bbox: tuple[float, float, float, float]
    last_seen: float
    embeddings: deque = field(default_factory=lambda: deque(maxlen=settings.recognition_track_history))
    student_id: str | None = None
    streak: int = 0

    def aggregate(self) -> np.ndarray:
        vector = np.sum(np.stack(self.embeddings), axis=0)
        norm = float(np.linalg.norm(vector))
        return vector / norm if norm else vector


def _iou(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _position_score(track_box: tuple[float, ...], box: tuple[float, ...]) -> float:
    """IoU when boxes overlap well, otherwise a smaller score from centre distance."""
    iou = _iou(track_box, box)
    if iou >= _IOU_MATCH:
        return iou
    width = max(track_box[2] - track_box[0], box[2] - box[0], 1.0)
    distance = np.hypot((track_box[0] + track_box[2] - box[0] - box[2]) / 2, (track_box[1] + track_box[3] - box[1] - box[3]) / 2) / width
    return _IOU_MATCH * (1 - distance / _CENTER_MATCH) * 0.99 if distance < _CENTER_MATCH else 0.0


class FaceTracker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tracks: dict[ScanKey, list[FaceTrack]] = {}

    def clear(self, key: ScanKey | None = None) -> None:
        with self._lock:
            if key is None:
                self._tracks.clear()
            else:
                self._tracks.pop(key, None)

    def observe(self, key: ScanKey, detections: list[tuple[list[float], np.ndarray]], now: float | None = None) -> list[FaceTrack]:
        """Attach every (bbox, normalised embedding) to a track; returns tracks in input order."""
        now = time.monotonic() if now is None else now
        window = settings.recognition_stability_window_seconds
        with self._lock:
            # Forget faces that left the frame, and scans nobody continued.
            for scan in list(self._tracks):
                self._tracks[scan] = [track for track in self._tracks[scan] if now - track.last_seen <= window]
                if not self._tracks[scan]:
                    del self._tracks[scan]
            tracks = self._tracks.setdefault(key, [])
            pairs: list[tuple[float, int, int]] = []
            for det_index, (bbox, embedding) in enumerate(detections):
                box = tuple(float(value) for value in bbox)
                for track_index, track in enumerate(tracks):
                    position = _position_score(track.bbox, box)
                    if position <= 0:
                        continue
                    # A different person stepping into the same spot starts a new track.
                    if float(np.dot(track.aggregate(), embedding)) < settings.recognition_track_min_similarity:
                        continue
                    pairs.append((position, det_index, track_index))
            assigned: list[FaceTrack | None] = [None] * len(detections)
            taken: set[int] = set()
            for _, det_index, track_index in sorted(pairs, reverse=True):
                if assigned[det_index] is None and track_index not in taken:
                    assigned[det_index] = tracks[track_index]
                    taken.add(track_index)
            for det_index, (bbox, embedding) in enumerate(detections):
                track = assigned[det_index]
                if track is None:
                    track = FaceTrack(bbox=tuple(float(value) for value in bbox), last_seen=now)
                    tracks.append(track)
                    assigned[det_index] = track
                track.bbox = tuple(float(value) for value in bbox)
                track.last_seen = now
                track.embeddings.append(np.asarray(embedding, dtype=np.float32))
            return [track for track in assigned if track is not None]

    def commit(self, track: FaceTrack, student_id: str | None) -> int:
        """Record this frame's identity for a track; returns its consecutive streak."""
        with self._lock:
            if student_id is None:
                track.student_id, track.streak = None, 0
            elif track.student_id == student_id:
                track.streak += 1
            else:
                track.student_id, track.streak = student_id, 1
            return track.streak


face_tracker = FaceTracker()
