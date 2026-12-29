"""Evaluate experimental cosine thresholds from consented, local test images.

The CSV manifest must contain ``person_id,image_path``. It is intentionally
not populated by this project. The script prints aggregate statistics only.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

# PowerShell Windows may still use a legacy code page, while the CLI text is
# Vietnamese. Keep reports readable without affecting JSON file output.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Khi chạy trực tiếp ``python ai/tests/...``, Python chỉ thêm ai/tests vào
# sys.path. Thêm root dự án để tái sử dụng FaceService backend thay vì tạo một
# pipeline InsightFace trùng lặp trong script đánh giá.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.services.face import FaceProcessingError, get_face_service, normalize_embedding
from backend.app.services.face_training import representative_embedding
from backend.app.services.recognition_candidates import RecognitionCandidates


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Đánh giá FAR/FRR từ tập ảnh có sự đồng ý.")
    parser.add_argument("--manifest", required=True, type=Path, help="CSV gồm person_id,image_path.")
    parser.add_argument("--output", type=Path, help="JSON thống kê tổng hợp, không chứa embedding.")
    return parser.parse_args()


def read_image(path: Path):
    return cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)


def main() -> int:
    args = parse_args()
    if not args.manifest.is_file():
        print("Không tìm thấy manifest.", file=sys.stderr)
        return 2
    rows = list(csv.DictReader(args.manifest.open(encoding="utf-8", newline="")))
    if not rows or {"person_id", "image_path"} - set(rows[0]):
        print("Manifest phải có hai cột person_id,image_path.", file=sys.stderr)
        return 2
    service = get_face_service()
    samples: list[tuple[str, np.ndarray]] = []
    rejected = 0
    for row in rows:
        image_path = Path(row["image_path"])
        if not image_path.is_absolute():
            image_path = args.manifest.parent / image_path
        image = read_image(image_path)
        if image is None:
            rejected += 1
            continue
        result = service.analyse(image)
        if len(result.faces) != 1:
            rejected += 1
            continue
        try:
            samples.append((row["person_id"], normalize_embedding(result.faces[0].embedding)))
        except FaceProcessingError:
            rejected += 1
    # Evaluate the same operation used by the API: a normalized ArcFace query
    # scored as max(centroid similarity, mean of the K nearest enrollment
    # samples).  Leave one image out for each genuine query so no query is part
    # of its own enrollment.
    by_person: dict[str, list[np.ndarray]] = defaultdict(list)
    for person_id, embedding in samples:
        by_person[person_id].append(embedding)
    genuine, impostor = [], []
    for person_id, person_embeddings in by_person.items():
        if len(person_embeddings) < 2:
            continue
        others = [other_id for other_id, other_embeddings in by_person.items() if other_id != person_id and other_embeddings]
        impostors = RecognitionCandidates.from_vectors(
            others, [representative_embedding(by_person[other_id]) for other_id in others], {other_id: by_person[other_id] for other_id in others},
        )
        for index, query in enumerate(person_embeddings):
            enrollment = person_embeddings[:index] + person_embeddings[index + 1:]
            own = RecognitionCandidates.from_vectors([person_id], [representative_embedding(enrollment)], {person_id: enrollment})
            genuine.append(float(own.score(query)[0, 0]))
            if others:
                impostor.extend(float(score) for score in impostors.score(query)[0])
    if not genuine or not impostor:
        print("Cần ít nhất một cặp cùng người và một cặp khác người sau khi lọc ảnh.", file=sys.stderr)
        return 3
    options = []
    for threshold in sorted(set(genuine + impostor)):
        far = sum(score >= threshold for score in impostor) / len(impostor)
        frr = sum(score < threshold for score in genuine) / len(genuine)
        options.append((abs(far - frr), threshold, far, frr))
    _, candidate, far, frr = min(options)
    report = {"model_name": service.model_name, "embedding_dimension": 512, "score_protocol": "leave-one-out ArcFace query: max(centroid cosine, mean of top-K enrollment sample cosines)", "accepted_images": len(samples), "rejected_images": rejected, "genuine_pair_count": len(genuine), "impostor_pair_count": len(impostor), "genuine_score_range": [min(genuine), max(genuine)], "impostor_score_range": [min(impostor), max(impostor)], "equal_error_rate_candidate": {"threshold": candidate, "far": far, "frr": frr}, "warning": "Đây chỉ là ngưỡng ứng viên từ tập kiểm thử có sự đồng ý; không phải ngưỡng chính thức cho điểm danh."}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.output:
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
