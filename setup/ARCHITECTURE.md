# Kiến trúc FaceAttendance hiện tại

## Thành phần

```text
React/Vite frontend
    │ HTTP, VITE_API_BASE_URL (không có secret)
    ▼
FastAPI backend ─── SQLAlchemy/Alembic ─── SQLite
    │
    └── InsightFace buffalo_l / CPUExecutionProvider
```

- `frontend`: React/TypeScript. API client tập trung tại `src/services`; không
  truy cập database, không giữ token/khóa trong `VITE_*`.
- `backend`: FastAPI, SQLAlchemy, Alembic; database mặc định là
  `backend/data/faceattendance.db`.
- `ai`: kiểm thử ảnh tĩnh và script đánh giá ngưỡng với tập ảnh có sự đồng ý.
- `khuon_mat`: embedding 512 chiều, tên model, consent/revocation metadata;
  không lưu ảnh gốc mặc định.

## API hiện có

`POST /api/auth/login` xác minh PBKDF2-SHA256 và phát Bearer token có hạn. Các
API sinh viên, lớp, môn, điểm danh và face status cần token; thao tác ghi cần
vai trò `Admin` hoặc `Giảng viên`. API sinh trắc học vẫn tắt mặc định và chỉ có
thể bật cục bộ trong development bằng khóa tạm riêng, không dành cho frontend
hay môi trường công khai.

## Luồng an toàn hiện tại

1. Frontend đăng nhập rồi giữ Bearer token trong bộ nhớ, không dùng browser
   storage, trước khi tải dữ liệu qua API URL được cấu hình.
2. Backend kiểm tra request ảnh trong bộ nhớ trước khi gọi InsightFace.
3. `buffalo_l` chỉ khởi tạo một lần mỗi process, sinh embedding 512 chiều.
4. Khi chưa có ngưỡng đã kiểm định, recognition chỉ là thử nghiệm và không
   xác nhận danh tính hoặc tạo điểm danh.
5. Camera frontend chỉ preview sau thao tác người dùng; không gửi khung hình
   hay ghi dữ liệu trong trạng thái hiện tại.

## Điều kiện trước khi mở điểm danh thật

- Quản lý user, refresh/revocation token và audit log hoàn chỉnh.
- Chính sách đồng ý, truy cập và xóa dữ liệu sinh trắc học.
- Ngưỡng được đánh giá bằng tập ảnh có sự đồng ý; không tự đặt ngưỡng.
- Kiểm thử liveness phù hợp; hiện chưa có chống ảnh/video giả mạo.
- Nghiệp vụ buổi học, audit log và xử lý điểm danh thủ công có phân quyền.
