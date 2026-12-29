# FaceAttendance Backend

FastAPI dùng SQLite/SQLAlchemy/Alembic. Dữ liệu demo chỉ được thêm idempotent,
không bị xóa khi khởi động lại.

## Chạy cục bộ trên Windows

Từ thư mục `src` (môi trường ảo `.venv` đặt ở thư mục gốc repo):

```powershell
Copy-Item backend\.env.example backend\.env
# Đặt AUTH_TOKEN_SECRET; tùy chọn đặt INITIAL_ADMIN_PASSWORD trước lần seed đầu.
..\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
..\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
..\.venv\Scripts\python.exe -m backend.app.seed
..\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

Lần seed đầu tiên tạo `admin1`. Nếu không đặt `INITIAL_ADMIN_PASSWORD`, lệnh
seed in một mật khẩu ngẫu nhiên một lần để lưu lại. Không commit `backend/.env`.

- Health: `http://127.0.0.1:8000/api/health`
- Swagger: `http://127.0.0.1:8000/docs`

## Xác thực và dữ liệu học vụ

- `POST /api/auth/login`, `GET /api/auth/me`
- API sinh viên, lớp, môn, buổi học và điểm danh yêu cầu Bearer token.
- POST/PUT/DELETE yêu cầu vai trò `Admin` hoặc `Giảng viên`.
- `GET/POST/PUT/DELETE /api/sessions` quản lý buổi học thật; không thể sửa/xóa
  buổi đã có bản ghi điểm danh.
- `GET /api/attendance` lọc theo `class_id`, `course_id`, `session_id`, ngày, trạng thái;
  `POST` ghi thủ công, `PUT /api/attendance/{id}` sửa kèm `reason` (Admin/Giảng viên),
  `DELETE /api/attendance/{id}?reason=...` chỉ Admin.
- `GET /api/audit-logs` (chỉ Admin): nhật ký thao tác nhạy cảm — điểm danh thủ công,
  sửa/xóa điểm danh, thêm/sửa/xóa/nhập sinh viên, kết thúc/xóa buổi học, bắt đầu/
  xử lý/thu hồi dữ liệu khuôn mặt.
- `POST /api/sessions/{id}/close` kết thúc buổi học và ghi `Vắng` cho mọi sinh
  viên `Đang học` của lớp chưa có bản ghi điểm danh.

## Sinh trắc học

InsightFace `buffalo_l` chạy bằng `CPUExecutionProvider`; embedding 512 chiều
không trả về frontend. Các endpoint face yêu cầu Bearer token và vai trò Admin
hoặc Giảng viên.

`buffalo_l` đã bao gồm nhận diện ArcFace: InsightFace dùng landmark để căn chỉnh
khuôn mặt, tạo embedding 512 chiều, rồi backend chuẩn hóa L2 và so khớp cosine.
Không thêm một package ArcFace thứ hai hoặc tự huấn luyện lại bằng ảnh điểm danh
ít mẫu, vì như vậy sẽ làm lệch model/embedding contract hiện có.

Luồng bắt buộc là `NOT_REGISTERED → COLLECTED → PROCESSING → TRAINED`:

1. `POST /api/face/registrations/{student_id}/start` với `consent=true` và 20–30 ảnh.
2. Gửi từng frame vào `.../capture`. Backend chỉ lưu ảnh JPEG riêng theo MSSV/
   phiên bản khi có đúng một mặt, đạt sáng/rõ nét và không trùng hash.
3. Gọi `.../train` khi đã đủ ảnh. Backend kiểm tra lại ảnh, chuẩn hóa L2,
   loại mẫu không nhất quán, lưu embedding mẫu cùng vector đại diện.
4. `POST /api/face/recognize` phải kèm `session_id`. Chỉ sinh viên `TRAINED`
   trong lớp của buổi học mới được so sánh; backend đòi hỏi nhiều frame ổn định,
   kiểm tra chênh lệch với ứng viên thứ hai và ràng buộc điểm danh duy nhất.
   `POST /api/face/recognize/many` xử lý mọi khuôn mặt trong khung hình: lọc
   chất lượng (`FACE_RECOGNITION_MIN_FACE_PX`, `FACE_RECOGNITION_MAX_YAW`),
   theo dõi từng khuôn mặt qua các frame và gộp embedding gần nhất, chấm điểm
   `max(cosine với vector đại diện, trung bình K mẫu gần nhất)`, rồi gán 1–1
   (điểm cao trước, phải hơn ứng viên còn lại `FACE_RECOGNITION_MIN_MARGIN`).
   Sau khi đổi cách chấm điểm, hãy hiệu chỉnh lại ngưỡng bằng
   `ai/tests/evaluate_face_threshold.py`, script dùng đúng giao thức này.
   Buổi học phải ở trạng thái `Đang diễn ra` và diễn ra trong hôm nay; đến muộn
   hơn `ATTENDANCE_LATE_AFTER_MINUTES` được ghi `Đi trễ`.
5. `DELETE /api/face/{student_id}` xóa ảnh, embedding và mẫu đang dùng. Đây cũng
   là cách làm lại khi một phiên đăng ký bị bỏ dở. Phiên kẹt ở `PROCESSING` do
   server dừng giữa chừng có thể gọi lại `.../train`.
   Giao diện điểm danh dùng `POST /api/face/recognize/many`: một frame có thể
   chứa nhiều khuôn mặt; mỗi sinh viên được theo dõi ổn định riêng và chỉ được
   ghi nhận tối đa một lần trong buổi học.

`DELETE /api/face/{student_id}` xóa ảnh/embedding mẫu theo yêu cầu thu hồi.
Các file ảnh nằm trong `backend/data/face-images/`, không được public hoặc log.
Ảnh được mã hóa AES-256-GCM khi lưu (khóa `FACE_IMAGE_ENCRYPTION_KEY` trong
`backend/.env`, đường dẫn tương đối của ảnh là dữ liệu xác thực kèm theo). Mất khóa
thì không đọc lại được ảnh, nên hãy sao lưu khóa an toàn. Mã hóa/kiểm tra ảnh cũ:
`..\.venv\Scripts\python.exe -m backend.scripts.encrypt_face_images [--check]`.

`FACE_RECOGNITION_THRESHOLD` không có mặc định. Khi được cấu hình, kết quả đạt
ngưỡng vẫn chỉ có trạng thái `experimental`; backend mới có thể tạo bản ghi demo
sau nhiều frame. Ngưỡng chưa được kiểm định FAR/FRR và chưa có liveness, nên
không được dùng để điểm danh chính thức.

Trước khi đặt hoặc thay đổi ngưỡng, chạy đánh giá trên ảnh đã có sự đồng ý. CSV
gồm `person_id,image_path`; mỗi người cần ít nhất hai ảnh. Script dùng đúng giao
thức runtime: một query ArcFace được đối chiếu với centroid L2-normalized của
các ảnh đăng ký còn lại (leave-one-out), rồi báo FAR/FRR ứng viên:

```powershell
..\.venv\Scripts\python.exe ai\tests\evaluate_face_threshold.py --manifest path\to\consented_manifest.csv --output threshold-report.json
```

Chỉ dùng kết quả sau khi tập kiểm thử đại diện điều kiện camera thực tế và đã
đánh giá liveness/chống giả mạo.

## Kiểm thử

```powershell
..\.venv\Scripts\python.exe -m pytest backend\tests -q
```

Pytest tạo SQLite tạm, chạy migration và seed riêng; không sửa
`backend/data/faceattendance.db`.
