# Hướng dẫn cài đặt và triển khai FaceAttendance

Thư mục này chứa hướng dẫn cài đặt, sơ đồ triển khai và dữ liệu thử của đồ án.
Mã nguồn nằm trong [`../src`](../src). Mọi lệnh Python bên dưới chạy **từ thư
mục `src`**, môi trường ảo `.venv` đặt ở thư mục gốc repo.

## 1. Sơ đồ triển khai

```text
┌──────────────────────── Máy tính giảng viên (Windows) ────────────────────────┐
│                                                                                │
│  Trình duyệt (Chrome/Edge) + Webcam                                            │
│        │  http://localhost:5173                                                │
│        ▼                                                                       │
│  Frontend React/Vite (src/frontend, Node.js 22)                                │
│        │  HTTP/JSON + Bearer token, VITE_API_BASE_URL=http://127.0.0.1:8000    │
│        ▼                                                                       │
│  Backend FastAPI + Uvicorn (src/backend, Python 3.11, cổng 8000)               │
│        ├── InsightFace buffalo_l (ONNX Runtime, CPU) → embedding 512 chiều     │
│        ├── Ảnh khuôn mặt mã hóa AES-256-GCM: src/backend/data/face-images/     │
│        └── SQLAlchemy/Alembic                                                  │
│               ├── SQLite (mặc định): src/backend/data/faceattendance.db        │
│               └── hoặc SQL Server 2022 (ODBC Driver 18)                        │
└────────────────────────────────────────────────────────────────────────────────┘
```

Kiến trúc chi tiết: [ARCHITECTURE.md](ARCHITECTURE.md).

## 2. Phần mềm cần cài

| Phần mềm | Phiên bản | Ghi chú |
|---|---|---|
| Python | 3.11 (đã dùng 3.11.9) | https://www.python.org/downloads/ |
| Node.js | 22 LTS (đã dùng 22.16.0) | https://nodejs.org/ |
| Microsoft Visual C++ Redistributable | 2015–2022 x64 | Cần cho onnxruntime/opencv |
| SQL Server 2022 + ODBC Driver 18 | Tùy chọn | Chỉ khi không dùng SQLite |
| Webcam | | Dùng cho đăng ký khuôn mặt và điểm danh |

Lần chạy đầu tiên, InsightFace tự tải model `buffalo_l` (vài trăm MB) về
`%USERPROFILE%\.insightface\models`, nên máy cần có Internet.

## 3. Cài đặt backend

```powershell
# Tại thư mục gốc repo
py -3.11 -m venv .venv
Set-Location src
..\.venv\Scripts\python.exe -m pip install --upgrade pip
..\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Sửa `src\backend\.env`:

- `AUTH_TOKEN_SECRET`: chuỗi ngẫu nhiên dài.
- `FACE_IMAGE_ENCRYPTION_KEY`: tạo bằng lệnh
  `..\.venv\Scripts\python.exe -m backend.scripts.encrypt_face_images --generate-key`
  và sao lưu khóa này cẩn thận (mất khóa thì không đọc lại được ảnh khuôn mặt).
- `INITIAL_ADMIN_PASSWORD`: mật khẩu cho tài khoản `admin1` tạo ở lần seed đầu.
- (Tùy chọn) `DATABASE_URL` để dùng SQL Server, xem mục 5.

Tạo cơ sở dữ liệu, dữ liệu demo và chạy server:

```powershell
..\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
..\.venv\Scripts\python.exe -m backend.app.seed
..\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

Kiểm tra: `http://127.0.0.1:8000/api/health` và Swagger `http://127.0.0.1:8000/docs`.

## 4. Cài đặt frontend

```powershell
Set-Location src\frontend
Copy-Item .env.example .env.local     # VITE_API_BASE_URL=http://127.0.0.1:8000
npm install
npm run dev
```

Mở `http://localhost:5173`, đăng nhập `admin1` với mật khẩu đã đặt. Bản build
production: `npm run build` (kết quả ở `src/frontend/dist`).

## 5. Dùng SQL Server thay cho SQLite (tùy chọn)

1. Tạo database `FaceAttendance` trên SQL Server 2022, cài ODBC Driver 18.
2. Trong `src\backend\.env`, bỏ dấu `#` ở dòng `DATABASE_URL=mssql+pyodbc://...`.
3. Chạy lại `alembic ... upgrade head` và `backend.app.seed` như mục 3.
4. Chuyển dữ liệu SQLite đang có sang SQL Server (database đích phải trống):
   `..\.venv\Scripts\python.exe -m backend.scripts.migrate_sqlite_to_sqlserver`.

## 6. Dữ liệu thử

- [`du_lieu_mau/sinh_vien_mau.csv`](du_lieu_mau/sinh_vien_mau.csv): danh sách
  sinh viên mẫu (thông tin giả lập) để nhập tại trang **Sinh viên → Nhập CSV**.
  Các cột: `student_code, full_name, email, phone, class_code, status`.
- Lệnh `backend.app.seed` tạo sẵn lớp, môn, buổi học demo.
- Ảnh khuôn mặt **không** được đưa lên repo vì là dữ liệu sinh trắc học; khi
  chạy lại, đăng ký khuôn mặt trực tiếp bằng webcam: trang **Sinh viên** → chọn
  sinh viên → **Đăng ký và học khuôn mặt** (`/face-registration`).

## 7. Kiểm thử

```powershell
Set-Location src
..\.venv\Scripts\python.exe -m pytest backend\tests -q
```

Script đánh giá ngưỡng nhận diện với tập ảnh có sự đồng ý:
`..\.venv\Scripts\python.exe ai\tests\evaluate_face_threshold.py --manifest path\to\manifest.csv --output threshold-report.json`.

## 8. Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| `ModuleNotFoundError: backend` | Chạy lệnh từ thư mục `src`, không phải thư mục gốc |
| Lỗi cài `insightface`/`onnxruntime` | Dùng đúng Python 3.11 64-bit, cài Visual C++ Redistributable |
| Frontend báo không kết nối được API | Kiểm tra backend đang chạy ở cổng 8000 và `VITE_API_BASE_URL` |
| Không đọc được ảnh khuôn mặt | `FACE_IMAGE_ENCRYPTION_KEY` khác khóa đã dùng khi lưu ảnh |
| Camera không bật | Cho phép trình duyệt truy cập camera, chạy qua `localhost` |
