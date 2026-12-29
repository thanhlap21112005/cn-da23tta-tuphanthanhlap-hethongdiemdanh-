# Hệ thống quản lý điểm danh sinh viên ứng dụng nhận diện khuôn mặt với InsightFace (FaceAttendance)

Đồ án chuyên ngành – Khoa Công nghệ Thông tin, Trường Kỹ thuật và Công nghệ,
Trường Đại học Trà Vinh.

Backend FastAPI (SQLAlchemy/Alembic, SQLite mặc định hoặc SQL Server), frontend
React/Vite/TypeScript, nhận diện khuôn mặt bằng InsightFace `buffalo_l`.

## Thông tin tác giả

| | |
|---|---|
| Sinh viên thực hiện | Từ Phan Thành Lập |
| MSSV | 110123026 |
| Lớp | DA23TTA |
| Email | 110123026@st.tvu.edu.vn |
| Điện thoại | 0397039235 |
| Giảng viên hướng dẫn | ThS. Nguyễn Hoàng Duy Thiện |

## Cấu trúc thư mục

```text
.
├── README.md            Hướng dẫn chung, thông tin liên lạc (tệp này)
├── setup/               Hướng dẫn cài đặt, sơ đồ triển khai, dữ liệu thử
│   ├── README.md        Hướng dẫn cài đặt chi tiết và sơ đồ triển khai
│   ├── ARCHITECTURE.md  Kiến trúc hệ thống
│   └── du_lieu_mau/     Dữ liệu thử (danh sách sinh viên mẫu để nhập CSV)
├── src/                 Mã nguồn và dữ liệu thử nghiệm
│   ├── backend/         FastAPI, SQLAlchemy, Alembic, kiểm thử pytest
│   ├── frontend/        React + Vite + TypeScript
│   └── ai/              Script kiểm thử InsightFace, đánh giá ngưỡng nhận diện
├── progress-report/     Báo cáo tiến độ
└── thesis/              Tài liệu văn bản của đồ án
    ├── doc/             Báo cáo (.docx), đề cương chi tiết (.doc)
    ├── pdf/             Báo cáo và poster dạng PDF
    ├── html/            Báo cáo dạng web
    ├── abs/             Slide thuyết trình (.pptx), poster (.png)
    └── refs/            Tài liệu tham khảo
```

## Chạy nhanh trên Windows

Yêu cầu: Python 3.11, Node.js 22. Xem hướng dẫn chi tiết (SQL Server, khóa mã
hóa ảnh, xử lý lỗi) tại [setup/README.md](setup/README.md).

```powershell
# Tại thư mục gốc repo
py -3.11 -m venv .venv
Set-Location src
..\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env   # rồi sửa các giá trị trong backend\.env
..\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
..\.venv\Scripts\python.exe -m backend.app.seed
..\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

Mở PowerShell thứ hai cho frontend:

```powershell
Set-Location src\frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

- Swagger: `http://127.0.0.1:8000/docs`, health check: `http://127.0.0.1:8000/api/health`.
- Giao diện: `http://localhost:5173`, đăng nhập bằng tài khoản `admin1`.

## Kiểm thử

```powershell
Set-Location src
..\.venv\Scripts\python.exe -m pytest backend\tests -q
Set-Location frontend
npm run build
```

## Chức năng chính

- Đăng nhập Bearer token, phân quyền `Admin`/`Giảng viên`.
- Quản lý sinh viên, lớp, môn và buổi học; nhập danh sách sinh viên từ CSV.
- Đăng ký khuôn mặt theo quy trình `Thu thập ảnh → Học embedding → Nhận diện`;
  ảnh khuôn mặt được mã hóa AES-256-GCM khi lưu.
- Điểm danh bằng camera, nhận diện nhiều khuôn mặt cùng lúc, tự ghi `Có mặt`
  hoặc `Đi trễ`; kết thúc buổi học tự ghi `Vắng` cho sinh viên chưa điểm danh.
- Lịch sử điểm danh, ghi nhận/sửa thủ công kèm lý do, báo cáo chuyên cần, xuất CSV.
- Nhật ký thao tác cho các thao tác nhạy cảm.

## Giới hạn hiện tại

Chưa có quản lý người dùng hoàn chỉnh, refresh/revocation token, ngưỡng nhận
diện được kiểm định chính thức hoặc liveness detection (chống ảnh/video giả mạo).
Hệ thống phục vụ mục đích học tập và demo, chưa dùng để điểm danh thật.
