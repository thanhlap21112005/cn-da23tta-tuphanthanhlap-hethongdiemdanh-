"""One-to-one identity assignment for all faces of a single camera frame."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class FaceDecision:
    candidate_index: int | None
    score: float | None
    reason: str = ""

    @property
    def matched(self) -> bool:
        return self.candidate_index is not None


BELOW_THRESHOLD = "Kết quả không đạt ngưỡng thử nghiệm."
AMBIGUOUS = "Không đủ phân biệt giữa các sinh viên có khuôn mặt gần giống nhau."
TAKEN = "Khuôn mặt trùng với kết quả tốt hơn trong cùng khung hình."


def assign_identities(scores: np.ndarray, threshold: float, margin: float) -> list[FaceDecision]:
    """Assign each face at most one student and each student at most one face.

    Pairs are taken from the highest score down, so a confident match is never
    displaced by a weaker one.  A face is accepted only when its score clears
    the threshold and beats every other still-available student by ``margin``;
    an ambiguous face is rejected instead of being guessed.
    """
    face_count = scores.shape[0] if scores.ndim == 2 else 0
    student_count = scores.shape[1] if scores.ndim == 2 else 0
    decisions: list[FaceDecision | None] = [None] * face_count
    used = np.zeros(student_count, dtype=bool)
    if face_count and student_count:
        for flat in np.argsort(-scores, axis=None, kind="stable"):
            face, student = divmod(int(flat), student_count)
            score = float(scores[face, student])
            if score < threshold:
                break
            if decisions[face] is not None or used[student]:
                continue
            others = ~used
            others[student] = False
            runner_up = float(scores[face, others].max()) if others.any() else None
            if runner_up is not None and score - runner_up < margin:
                decisions[face] = FaceDecision(None, score, AMBIGUOUS)
                continue
            decisions[face] = FaceDecision(student, score)
            used[student] = True
    result: list[FaceDecision] = []
    for face, decision in enumerate(decisions):
        if decision is not None:
            result.append(decision)
            continue
        best = float(scores[face].max()) if student_count else None
        result.append(FaceDecision(None, best, TAKEN if best is not None and best >= threshold else BELOW_THRESHOLD))
    return result
