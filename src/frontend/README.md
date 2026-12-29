# FaceAttendance Frontend — Phase 12

## Kết nối API

Tạo `frontend/.env.local` từ `.env.example`, chỉ đặt URL API (không đặt khóa,
password hay token vào biến `VITE_*`):

```powershell
Copy-Item frontend\.env.example frontend\.env.local
Set-Location frontend
npm run dev
```

API client dùng `VITE_API_BASE_URL`, timeout 12 giây và thông báo tiếng Việt cho
lỗi kết nối hoặc HTTP. Các trang Sinh viên, Lớp, Môn, Lịch sử, Dashboard, Báo
cáo và trạng thái InsightFace đọc dữ liệu trực tiếp từ FastAPI.

Đăng nhập bằng tài khoản backend; access token chỉ giữ trong bộ nhớ trình duyệt,
không lưu trong localStorage hoặc sessionStorage.

## Giới hạn an toàn

Frontend chưa mở lại biểu mẫu POST/PUT/DELETE, không gửi ảnh khuôn mặt và không
tự động ghi điểm danh. Camera chỉ là preview được người dùng chủ động bật/tắt.
Các tính năng này vẫn cần ngưỡng nhận diện đã kiểm định, liveness và nghiệp vụ
buổi học trước khi kết nối.
