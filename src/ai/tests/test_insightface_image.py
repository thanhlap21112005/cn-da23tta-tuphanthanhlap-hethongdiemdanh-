"""Kiểm tra InsightFace trên duy nhất một ảnh tĩnh chứa khuôn mặt.

Ví dụ chạy:
    ..\\.venv\\Scripts\\python.exe ai/tests/test_insightface_image.py --image path\\to\\face.jpg

Thêm ``--output annotated.jpg`` để lưu ảnh đã vẽ bounding box.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from insightface.app import FaceAnalysis

# PowerShell Windows có thể dùng code page không biểu diễn được tiếng Việt.
# UTF-8 giúp script in được báo cáo mà không làm gián đoạn sau khi suy luận xong.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def parse_arguments() -> argparse.Namespace:
    """Đọc đường dẫn ảnh và các tuỳ chọn chạy từ dòng lệnh."""
    parser = argparse.ArgumentParser(
        description="Phát hiện khuôn mặt và trích xuất embedding bằng InsightFace."
    )
    parser.add_argument(
        "--image",
        required=True,
        type=Path,
        help="Đường dẫn đến ảnh tĩnh có khuôn mặt.",
    )
    parser.add_argument(
        "--model",
        default="buffalo_l",
        help="Tên model pack InsightFace (mặc định: buffalo_l).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Đường dẫn ảnh kết quả có bounding box (không bắt buộc).",
    )
    return parser.parse_args()


def draw_face_annotations(image, faces) -> None:
    """Vẽ bounding box và detection score cho từng khuôn mặt lên ảnh BGR."""
    for index, face in enumerate(faces, start=1):
        x1, y1, x2, y2 = face.bbox.astype(int)
        score = float(face.det_score)
        cv2.rectangle(image, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(
            image,
            f"Face {index}: {score:.4f}",
            (x1, max(y1 - 10, 20)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 0),
            2,
            cv2.LINE_AA,
        )


def read_image_with_opencv(image_path: Path):
    """Đọc ảnh bằng OpenCV, kể cả khi đường dẫn Windows có ký tự Unicode."""
    # cv2.imread có thể không mở được đường dẫn như ``Chuyên_Ngành`` trên Windows.
    # NumPy đọc byte từ file theo API Unicode của Windows, rồi OpenCV giải mã byte ảnh.
    file_bytes = np.fromfile(str(image_path), dtype=np.uint8)
    return cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)


def main() -> int:
    args = parse_arguments()
    image_path: Path = args.image.expanduser().resolve()

    if not image_path.is_file():
        print(f"Lỗi: không tìm thấy file ảnh: {image_path}", file=sys.stderr)
        return 2

    # OpenCV giải mã ảnh thành BGR, đúng định dạng đầu vào của FaceAnalysis.
    image = read_image_with_opencv(image_path)
    if image is None:
        print("Lỗi: OpenCV không thể đọc ảnh; hãy kiểm tra định dạng hoặc file hỏng.", file=sys.stderr)
        return 2

    # Chỉ định CPUExecutionProvider để kết quả không phụ thuộc GPU ở giai đoạn kiểm tra.
    # Lần chạy đầu InsightFace có thể tải model pack được chọn về máy.
    app = FaceAnalysis(name=args.model, providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=-1, det_size=(640, 640))

    # Đo riêng thời gian suy luận: phát hiện khuôn mặt và sinh embedding cho toàn bộ ảnh.
    started_at = time.perf_counter()
    faces = app.get(image)
    elapsed_ms = (time.perf_counter() - started_at) * 1000

    print(f"Model: {args.model}")
    print("Execution provider: CPUExecutionProvider")
    print(f"Ảnh: {image_path}")
    print(f"Số lượng khuôn mặt: {len(faces)}")

    for index, face in enumerate(faces, start=1):
        bbox = face.bbox.astype(int).tolist()
        embedding = face.embedding
        print(f"\nKhuôn mặt {index}")
        print(f"  Bounding box [x1, y1, x2, y2]: {bbox}")
        print(f"  Detection score: {float(face.det_score):.6f}")
        print(f"  Embedding size: {embedding.size}")
        # Không in vector sinh trắc học ra terminal/log; chỉ báo kích thước để
        # xác nhận pipeline. Vector chỉ nằm trong bộ nhớ trong thời gian chạy.

    print(f"\nThời gian suy luận: {elapsed_ms:.2f} ms")

    # Chỉ tạo ảnh kết quả khi người chạy cung cấp --output; script không mở webcam hay GUI.
    if args.output:
        output_path = args.output.expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        annotated_image = image.copy()
        draw_face_annotations(annotated_image, faces)
        if not cv2.imwrite(str(output_path), annotated_image):
            print(f"Lỗi: không thể ghi ảnh kết quả: {output_path}", file=sys.stderr)
            return 3
        print(f"Ảnh bounding box: {output_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
