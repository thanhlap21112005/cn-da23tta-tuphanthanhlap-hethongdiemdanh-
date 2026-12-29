def student_payload(**overrides):
    payload = {
        "student_code": "23T109999",
        "full_name": "Sinh viên Mẫu",
        "class_id": "class-01",
        "email": "sinhvien.mau@mock.local",
        "phone": "0909999999",
        "status": "Đang học",
        "consent": True,
        "face_registered": False,
    }
    return {**payload, **overrides}


def test_health_and_face_status(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["storage"] == "sqlite"

    face = client.get("/api/face/status")
    assert face.status_code == 200
    assert face.json()["insightface_integrated"] is True
    assert face.json()["biometric_endpoints_enabled"] is True


def test_unauthenticated_write_routes_are_disabled(client):
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as unauthenticated_client:
        response = unauthenticated_client.post("/api/students", json=student_payload())
    assert response.status_code == 401
    assert "đăng nhập" in response.json()["detail"]


def test_login_returns_token_for_valid_credentials(client):
    login = client.post("/api/auth/login", json={"username": "testadmin", "password": "test-password-123"})
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    assert login.json()["user"]["role"] == "Admin"


def test_student_crud_search_and_duplicate_code(client):
    import uuid
    payload = student_payload(student_code=f"TEST-{uuid.uuid4().hex[:12]}", email=f"{uuid.uuid4().hex[:8]}@mock.local")
    created = client.post("/api/students", json=payload)
    assert created.status_code == 201
    student_id = created.json()["id"]

    searched = client.get("/api/students", params={"search": "Mẫu"})
    assert searched.status_code == 200
    assert student_id in [item["id"] for item in searched.json()]

    duplicate = client.post("/api/students", json={**payload, "email": "other@mock.local"})
    assert duplicate.status_code == 409

    updated = client.put(f"/api/students/{student_id}", json={**payload, "full_name": "Sinh viên Đã sửa"})
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Sinh viên Đã sửa"

    deleted = client.delete(f"/api/students/{student_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/students/{student_id}").status_code == 404


def test_import_students_csv_is_atomic_and_creates_no_face_templates(client):
    content = (
        "student_code;full_name;email;phone;class_code;status\n"
        "IMPORT-001;Nguyễn Văn Nhập;import1@example.local;0901000001;DA23TTA;Đang học\n"
        "IMPORT-002;Trần Thị Nhập;import2@example.local;;DA23TTA;Tạm nghỉ\n"
    ).encode("utf-8")
    response = client.post("/api/students/import", files={"file": ("students.csv", content, "text/csv")}, data={"consent": "true"})
    assert response.status_code == 201
    assert response.json()["imported_count"] == 2
    assert all(item["face_registered"] is False and item["face_status"] == "NOT_REGISTERED" for item in response.json()["students"])

    invalid = client.post("/api/students/import", files={"file": ("students.csv", b"student_code,full_name,email,class_code\nIMPORT-003,Invalid,bad-email,DA23TTA\n", "text/csv")}, data={"consent": "true"})
    assert invalid.status_code == 422
    assert all(item["student_code"] != "IMPORT-003" for item in client.get("/api/students").json())


def test_validation_and_not_found_errors(client):
    invalid = client.post("/api/students", json={"student_code": "x"})
    assert invalid.status_code == 422
    assert invalid.json()["detail"] == "Dữ liệu yêu cầu không hợp lệ."
    assert client.get("/api/courses/not-a-course").status_code == 404


def test_class_and_course_crud(client):
    new_class = {"code": "DA24TTA", "name": "Đại học CNTT mới", "faculty": "Công nghệ thông tin", "cohort": "2024–2028", "status": "Đang hoạt động"}
    class_response = client.post("/api/classes", json=new_class)
    assert class_response.status_code == 201
    class_id = class_response.json()["id"]
    assert client.put(f"/api/classes/{class_id}", json={**new_class, "name": "Đại học CNTT đã sửa"}).json()["name"] == "Đại học CNTT đã sửa"
    assert client.delete(f"/api/classes/{class_id}").status_code == 204

    new_course = {"code": "IT999", "name": "Môn học mẫu", "credits": 2, "lecturer": "GV Mẫu", "status": "Đang hoạt động"}
    course_response = client.post("/api/courses", json=new_course)
    assert course_response.status_code == 201
    course_id = course_response.json()["id"]
    assert client.put(f"/api/courses/{course_id}", json={**new_course, "credits": 3}).json()["credits"] == 3
    assert client.delete(f"/api/courses/{course_id}").status_code == 204


def test_attendance_filter_and_duplicate_protection(client):
    payload = {"session_id": "session-01", "student_id": "student-02", "class_id": "class-01", "course_id": "course-01", "date": "2026-10-09", "attendance_time": "08:01:00", "status": "Có mặt", "method": "Ghi nhận thủ công"}
    created = client.post("/api/attendance", json=payload)
    assert created.status_code == 201
    attendance_id = created.json()["id"]
    assert client.get(f"/api/attendance/{attendance_id}").status_code == 200

    duplicate = client.post("/api/attendance", json=payload)
    assert duplicate.status_code == 409

    filtered = client.get("/api/attendance", params={"student_id": "student-02", "status": "Có mặt"})
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1


def test_sessions_are_live_data_and_protect_attendance_history(client):
    listed = client.get("/api/sessions")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == ["session-01"]

    payload = {"class_id": "class-02", "course_id": "course-02", "date": "2026-10-10", "start_time": "13:00:00", "end_time": "15:00:00", "status": "Đang diễn ra"}
    created = client.post("/api/sessions", json=payload)
    assert created.status_code == 201
    session_id = created.json()["id"]
    assert client.put(f"/api/sessions/{session_id}", json={**payload, "end_time": "12:00:00"}).status_code == 422
    assert client.delete(f"/api/sessions/{session_id}").status_code == 204


def test_student_face_flag_is_owned_by_the_face_workflow(client):
    import uuid

    created = client.post("/api/students", json=student_payload(student_code=f"NO-FACE-{uuid.uuid4().hex[:10]}", email=f"{uuid.uuid4().hex[:8]}@mock.local", face_registered=True))
    assert created.status_code == 201
    assert created.json()["face_registered"] is False
    assert created.json()["face_status"] == "NOT_REGISTERED"
    registration = client.get(f"/api/face/registrations/{created.json()['id']}")
    assert registration.status_code == 200
    assert registration.json()["version"] == 1


def test_new_student_can_start_its_initial_face_registration(client):
    import uuid

    created = client.post("/api/students", json=student_payload(student_code=f"START-FACE-{uuid.uuid4().hex[:10]}", email=f"{uuid.uuid4().hex[:8]}@mock.local"))
    assert created.status_code == 201
    started = client.post(f"/api/face/registrations/{created.json()['id']}/start", data={"consent": "true", "target_count": "20"})
    assert started.status_code == 200
    assert started.json()["status"] == "NOT_REGISTERED"
    assert started.json()["target_count"] == 20


def test_delete_student_removes_biometric_template_and_attendance_history(client):
    from backend.app import database
    from backend.app.models import FaceModel

    db = database.SessionLocal()
    try:
        db.add(FaceModel(id="template-for-delete", student_id="student-01", embedding=[1.0] * 512, model_name="buffalo_l"))
        db.commit()
    finally:
        db.close()

    assert client.delete("/api/students/student-01").status_code == 204
    assert client.get("/api/students/student-01").status_code == 404
    attendance = {"session_id": "session-01", "student_id": "student-02", "class_id": "class-01", "course_id": "course-01", "date": "2026-10-09", "attendance_time": "08:01:00", "status": "Có mặt", "method": "Ghi nhận thủ công"}
    assert client.post("/api/attendance", json=attendance).status_code == 201
    assert client.delete("/api/students/student-02").status_code == 204
    assert client.get("/api/students/student-02").status_code == 404
    assert client.get("/api/attendance", params={"student_id": "student-02"}).json() == []


def test_seed_can_bootstrap_admin_once(client):
    from backend.app.seed import seed

    assert seed(admin_password="safe-local-password") is True
    assert client.post("/api/auth/login", json={"username": "admin1", "password": "safe-local-password"}).status_code == 200
    assert seed(admin_password="different-local-password") is False


def test_cors_is_limited_to_local_frontend(client):
    allowed = client.options("/api/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Authorization"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "authorization" in allowed.headers["access-control-allow-headers"].casefold()
    rejected = client.options("/api/health", headers={"Origin": "https://untrusted.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in rejected.headers


def test_empty_phone_is_stored_as_missing(client):
    import uuid
    created = client.post("/api/students", json=student_payload(student_code=f"PHONE-{uuid.uuid4().hex[:10]}", email=f"{uuid.uuid4().hex[:8]}@mock.local", phone="  "))
    assert created.status_code == 201
    assert created.json()["phone"] is None


def test_phone_allows_at_most_ten_digits(client):
    import uuid

    def unique(**overrides):
        return student_payload(student_code=f"PHONE-{uuid.uuid4().hex[:10]}", email=f"{uuid.uuid4().hex[:8]}@mock.local", **overrides)

    assert client.post("/api/students", json=unique(phone="0901234567")).status_code == 201
    for bad in ("09012345678", "090-123-456", "+84901234", "09O1234567", "０９０１２３４５６７"):
        assert client.post("/api/students", json=unique(phone=bad)).status_code == 422, bad

    created = client.post("/api/students", json=unique(phone="0901")).json()
    assert client.put(f"/api/students/{created['id']}", json=unique(phone="01234567894")).status_code == 422

    content = (
        "student_code,full_name,email,phone,class_code\n"
        "PHONE-CSV-1,Sinh viên CSV,phone.csv@example.local,01234567894,DA23TTA\n"
    ).encode("utf-8")
    response = client.post("/api/students/import", files={"file": ("students.csv", content, "text/csv")}, data={"consent": "true"})
    assert response.status_code == 422
    assert "tối đa 10 số" in response.text


def test_closing_a_session_records_absent_students_once(client):
    payload = {"class_id": "class-01", "course_id": "course-01", "date": "2026-10-12", "start_time": "08:00:00", "end_time": "10:00:00", "status": "Đang diễn ra"}
    session_id = client.post("/api/sessions", json=payload).json()["id"]
    present = {"session_id": session_id, "student_id": "student-01", "class_id": "class-01", "course_id": "course-01", "date": "2026-10-12", "attendance_time": "08:01:00", "status": "Có mặt", "method": "Ghi nhận thủ công"}
    assert client.post("/api/attendance", json=present).status_code == 201

    closed = client.post(f"/api/sessions/{session_id}/close")
    assert closed.status_code == 200
    assert closed.json()["absent_count"] == 1
    assert closed.json()["session"]["status"] == "Đã kết thúc"
    records = {item["student_id"]: item for item in client.get("/api/attendance").json() if item["session_id"] == session_id}
    assert records["student-01"]["status"] == "Có mặt"
    assert records["student-02"]["status"] == "Vắng"
    assert records["student-02"]["method"] == "Kết thúc buổi học"

    again = client.post(f"/api/sessions/{session_id}/close")
    assert again.status_code == 200
    assert again.json()["absent_count"] == 0


def test_login_with_wrong_password_is_rejected(client):
    """TC01: a wrong password returns 401 without a token."""
    response = client.post("/api/auth/login", json={"username": "testadmin", "password": "wrong-password-1"})
    assert response.status_code == 401
    assert "access_token" not in response.json()


def test_session_with_unknown_class_or_course_is_rejected(client):
    """TC04: a session cannot reference a class or course that does not exist."""
    payload = {"class_id": "class-unknown", "course_id": "course-01", "date": "2026-10-10", "start_time": "07:00:00", "end_time": "09:00:00", "status": "Đang diễn ra"}
    assert client.post("/api/sessions", json=payload).status_code == 422
    assert client.post("/api/sessions", json={**payload, "class_id": "class-01", "course_id": "course-unknown"}).status_code == 422
    assert [item["id"] for item in client.get("/api/sessions").json()] == ["session-01"]
