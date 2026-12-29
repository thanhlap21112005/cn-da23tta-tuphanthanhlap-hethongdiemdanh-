"""Kiểm tra face matching bằng cosine similarity giữa hai ảnh tĩnh.

Ví dụ chạy:
    ..\\.venv\\Scripts\\python.exe ai/tests/test_face_matching.py \
        --image-a path\\to\\known_face.jpg \
        --image-b path\\to\\query_face.jpg

Script chỉ xác nhận pipeline phát hiện/embedding/so khớp. Nó không áp dụng
threshold và không kết luận hai ảnh là cùng một người.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from insightface.app import FaceAnalysis

# Tránh lỗi UnicodeEncodeError khi PowerShell Windows không dùng code page UTF-8.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def parse_arguments() -> argparse.Namespace:
    """Đọc hai ảnh đầu vào từ dòng lệnh."""
    parser = argparse.ArgumentParser(
        description="So sánh embedding khuôn mặt giữa hai ảnh bằng InsightFace."
    )
    parser.add_argument(
        "--image-a",
        required=True,
        type=Path,
        help="Ảnh A: ảnh khuôn mặt đã biết.",
    )
    parser.add_argument(
        "--image-b",
        required=True,
        type=Path,
        help="Ảnh B: ảnh cần kiểm tra.",
    )
    return parser.parse_args()


def read_image(image_path: Path):
    """Đọc ảnh BGR bằng OpenCV, hỗ trợ đường dẫn Unicode trên Windows."""
    # cv2.imread có thể không đọc được đường dẫn như ``D:\\Chuyên_Ngành``.
    encoded_image = np.fromfile(str(image_path), dtype=np.uint8)
    return cv2.imdecode(encoded_image, cv2.IMREAD_COLOR)


def validate_and_load_image(label: str, path: Path):
    """Kiểm tra sự tồn tại và tải ảnh, trả về None nếu có lỗi rõ ràng."""
    resolved_path = path.expanduser().resolve()
    if not resolved_path.is_file():
        print(f"Lỗi: không tìm thấy ảnh {label}: {resolved_path}", file=sys.stderr)
        return None

    image = read_image(resolved_path)
    if image is None:
        print(f"Lỗi: OpenCV không thể đọc ảnh {label}: {resolved_path}", file=sys.stderr)
    return image


def get_single_face_embedding(label: str, faces):
    """Chỉ trả embedding khi ảnh có đúng một khuôn mặt, không tự chọn khuôn mặt."""
    print(f"Số khuôn mặt trong ảnh {label}: {len(faces)}")
    if not faces:
        print(f"Lỗi: ảnh {label} không có khuôn mặt; không thể tính similarity.", file=sys.stderr)
        return None
    if len(faces) > 1:
        print(
            f"Lỗi: ảnh {label} có {len(faces)} khuôn mặt; "
            "script không tự chọn một khuôn mặt để so khớp.",
            file=sys.stderr,
        )
        return None
    return faces[0].embedding


def normalize_embedding(embedding: np.ndarray, label: str):
    """Chuẩn hóa L2 trước khi dùng tích vô hướng làm cosine similarity."""
    embedding = np.asarray(embedding, dtype=np.float32).reshape(-1)
    norm = np.linalg.norm(embedding)
    if norm == 0:
        print(f"Lỗi: embedding ảnh {label} có norm bằng 0.", file=sys.stderr)
        return None
    return embedding / norm


def main() -> int:
    args = parse_arguments()
    image_a = validate_and_load_image("A", args.image_a)
    image_b = validate_and_load_image("B", args.image_b)
    if image_a is None or image_b is None:
        return 2

    # buffalo_l là model pack đang được dùng trong bước kiểm tra InsightFace trước đó.
    # CPU được chọn rõ ràng để kết quả không phụ thuộc cấu hình GPU.
    app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=-1, det_size=(640, 640))

    # Thời gian này bao gồm detection và tạo embedding của cả hai ảnh, không gồm tải model.
    started_at = time.perf_counter()
    faces_a = app.get(image_a)
    faces_b = app.get(image_b)
    elapsed_ms = (time.perf_counter() - started_at) * 1000

    embedding_a = get_single_face_embedding("A", faces_a)
    embedding_b = get_single_face_embedding("B", faces_b)
    if embedding_a is None or embedding_b is None:
        return 3

    # Chỉ cosine similarity khi hai vector có cùng số chiều.
    if embedding_a.size != embedding_b.size:
        print(
            "Lỗi: embedding A và B không cùng kích thước "
            f"({embedding_a.size} và {embedding_b.size}).",
            file=sys.stderr,
        )
        return 4

    normalized_a = normalize_embedding(embedding_a, "A")
    normalized_b = normalize_embedding(embedding_b, "B")
    if normalized_a is None or normalized_b is None:
        return 5

    cosine_similarity = float(np.dot(normalized_a, normalized_b))
    print("Model: buffalo_l")
    print("Execution provider: CPUExecutionProvider")
    print(f"Embedding dimension: {embedding_a.size}")
    print(f"Cosine similarity: {cosine_similarity:.6f}")
    print(f"Thời gian xử lý (2 ảnh): {elapsed_ms:.2f} ms")
    print("Kết luận: Tính cosine similarity thành công.")
    print(
        "Lưu ý: script không dùng threshold và không kết luận hai ảnh là cùng người."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
