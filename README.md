# FaceAttendance

Đồ án quản lý điểm danh sinh viên ứng dụng InsightFace. Backend FastAPI dùng
SQLite/SQLAlchemy/Alembic; frontend React/Vite dùng API qua cấu hình môi trường.

## Chạy trên Windows

Từ thư mục gốc:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv\Scripts\python.exe -m backend.app.seed
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

Mở Swagger tại `http://127.0.0.1:8000/docs` và health check tại
`http://127.0.0.1:8000/api/health`.

Mở PowerShell thứ hai cho frontend:

```powershell
Copy-Item frontend\.env.example frontend\.env.local
Set-Location frontend
npm install
npm run dev
```

`frontend/.env.local` chỉ cần `VITE_API_BASE_URL=http://127.0.0.1:8000`. Không
đưa password, token hoặc khóa sinh trắc học vào biến `VITE_*`.

Lần seed đầu tiên tạo tài khoản `admin1`. Đặt `INITIAL_ADMIN_PASSWORD` trong
`backend/.env` trước khi seed; nếu bỏ trống, lệnh seed in một mật khẩu ngẫu nhiên
một lần để bạn lưu lại. Token chỉ lưu trong bộ nhớ trình duyệt; tải lại trang sẽ
yêu cầu đăng nhập lại. Khi triển khai ngoài local, phải đặt
`AUTH_TOKEN_SECRET` dài, ngẫu nhiên và không commit.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -q
Set-Location frontend
npm run build
```

## Hiện có

- Đăng nhập Bearer token với phân quyền `Admin`/`Giảng viên`; API đọc và API
  ghi quản trị đều yêu cầu đăng nhập.
- Frontend quản lý sinh viên, lớp, môn và **buổi học** (thêm/sửa/xóa, bắt đầu,
  kết thúc). Lịch sử, dashboard và báo cáo CSV đọc dữ liệu thật từ API.
- Điểm danh bằng camera chỉ chạy cho buổi học **Đang diễn ra trong hôm nay**.
  Sinh viên đến sau `ATTENDANCE_LATE_AFTER_MINUTES` (mặc định 15 phút) được ghi
  `Đi trễ`. Khi kết thúc buổi học, sinh viên đang học chưa điểm danh được ghi
  `Vắng`, nên tỷ lệ chuyên cần phản ánh đúng thực tế.
- InsightFace `buffalo_l`, `CPUExecutionProvider`, embedding 512 chiều và luồng
  phiên bản hóa `Thu thập ảnh → Học embedding → Nhận diện điểm danh`; API không
  trả embedding thô. Chỉ trạng thái `TRAINED` mới được phép nhận diện.
- Model InsightFace được nạp nền khi backend khởi động; xử lý khuôn mặt chạy
  trong threadpool nên các trang khác không bị chặn khi camera đang quét.
- Lịch sử điểm danh lọc theo lớp, môn, buổi, ngày; ghi nhận thủ công, sửa kết
  quả kèm lý do (Admin/Giảng viên) và xóa bản ghi (chỉ Admin). Báo cáo theo cùng
  bộ lọc, có bảng chuyên cần từng sinh viên và xuất CSV.
- Nhật ký thao tác (bảng `nhat_ky_thao_tac`, migration 0004) ghi người thực hiện,
  thời gian và nội dung trước – sau của các thao tác nhạy cảm; Admin xem tại
  trang Cài đặt.
- Nhận diện nhiều người cùng lúc: frontend gửi khung hình 1280 px và vẽ khung
  tên lên video; backend chỉ nạp model detection + recognition (nhanh ~3 lần),
  lọc mặt quá nhỏ (< 48 px) hoặc quay nghiêng, chấm điểm mỗi sinh viên bằng
  `max(vector đại diện, trung bình 3 mẫu gần nhất)`, gán 1–1 trong khung hình và
  theo dõi từng khuôn mặt qua các frame (gộp embedding, phải ra cùng một người
  liên tiếp) trước khi ghi điểm danh.
- Camera chỉ là preview do người dùng chủ động bật và luôn giải phóng khi kết
  thúc/rời trang. Khi bắt đầu, hệ thống quét liên tục từng frame, nhận diện
  nhiều khuôn mặt cùng lúc và theo dõi độ ổn định riêng cho từng sinh viên.

## Giới hạn an toàn hiện tại

Đã có login Bearer token cơ bản, nhưng chưa có quản lý người dùng hoàn chỉnh,
refresh/revocation token, ngưỡng nhận diện được kiểm định hoặc liveness
detection. Backend chỉ tạo điểm danh demo sau khi ứng viên `TRAINED` thuộc lớp
buổi học đạt ngưỡng, đủ chênh lệch với ứng viên khác và ổn định qua nhiều frame.
Không sử dụng hệ thống để điểm danh thật cho đến khi các điều kiện này được hoàn
thành.
