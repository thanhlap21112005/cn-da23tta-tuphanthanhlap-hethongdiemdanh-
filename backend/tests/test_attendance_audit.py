"""Manual attendance correction, filters, and the audit log."""

from backend.app import database
from backend.app.core.security import create_access_token, hash_password
from backend.app.models import UserModel


def _lecturer_headers() -> dict[str, str]:
    db = database.SessionLocal()
    try:
        user = UserModel(id="lecturer-1", username="giangvien1", password_hash=hash_password("lecturer-pass-1"), role="Giảng viên", status="Đang hoạt động")
        db.add(user); db.commit()
        token, _ = create_access_token(user)
    finally:
        db.close()
    return {"Authorization": f"Bearer {token}"}


def _record(client, student_id="student-02", status="Có mặt"):
    payload = {"session_id": "session-01", "student_id": student_id, "class_id": "class-01", "course_id": "course-01", "date": "2026-10-09", "attendance_time": "08:05:00", "status": status, "method": "Ghi nhận thủ công"}
    response = client.post("/api/attendance", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_manual_record_can_be_corrected_and_is_audited(client):
    record = _record(client)
    corrected = client.put(f"/api/attendance/{record['id']}", json={"status": "Đi trễ", "attendance_time": "08:20:00", "reason": "Camera ghi sai giờ"})
    assert corrected.status_code == 200
    assert corrected.json()["status"] == "Đi trễ" and corrected.json()["attendance_time"] == "08:20:00"

    absent = client.put(f"/api/attendance/{record['id']}", json={"status": "Vắng", "reason": "Sinh viên rời lớp"})
    assert absent.json()["attendance_time"] is None
    assert client.put(f"/api/attendance/{record['id']}", json={"status": "Vắng", "reason": "Không đổi"}).status_code == 422

    logs = client.get("/api/audit-logs", params={"entity": "Điểm danh"}).json()
    assert [item["action"] for item in logs] == ["Sửa điểm danh", "Sửa điểm danh", "Ghi điểm danh thủ công"]
    assert "Có mặt" in logs[1]["detail"] and "Đi trễ" in logs[1]["detail"] and "Camera ghi sai giờ" in logs[1]["detail"]
    assert logs[0]["username"] == "testadmin"


def test_only_admin_can_delete_records_or_read_the_audit_log(client):
    record = _record(client)
    lecturer = _lecturer_headers()
    assert client.delete(f"/api/attendance/{record['id']}", params={"reason": "Ghi nhầm"}, headers=lecturer).status_code == 403
    assert client.get("/api/audit-logs", headers=lecturer).status_code == 403
    # A lecturer may still correct a record.
    assert client.put(f"/api/attendance/{record['id']}", json={"status": "Vắng", "reason": "Kiểm tra lại"}, headers=lecturer).status_code == 200

    assert client.delete(f"/api/attendance/{record['id']}", params={"reason": "Ghi nhầm"}).status_code == 204
    assert client.get(f"/api/attendance/{record['id']}").status_code == 404
    actions = [(item["action"], item["username"]) for item in client.get("/api/audit-logs").json()]
    assert ("Xóa điểm danh", "testadmin") in actions and ("Sửa điểm danh", "giangvien1") in actions


def test_attendance_filters_by_class_course_and_session(client):
    _record(client)
    other = client.post("/api/sessions", json={"class_id": "class-02", "course_id": "course-02", "date": "2026-10-10", "start_time": "13:00:00", "end_time": "15:00:00", "status": "Đang diễn ra"}).json()["id"]
    assert len(client.get("/api/attendance", params={"session_id": "session-01"}).json()) == 1
    assert client.get("/api/attendance", params={"session_id": other}).json() == []
    assert len(client.get("/api/attendance", params={"class_id": "class-01", "course_id": "course-01"}).json()) == 1
    assert client.get("/api/attendance", params={"course_id": "course-02"}).json() == []


def test_deleting_a_student_is_audited(client):
    assert client.delete("/api/students/student-02").status_code == 204
    log = client.get("/api/audit-logs", params={"entity": "Sinh viên"}).json()[0]
    assert log["action"] == "Xóa sinh viên" and "23T102002" in log["detail"]
