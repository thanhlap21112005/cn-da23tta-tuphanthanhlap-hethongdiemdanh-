from __future__ import annotations

from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

StudentStatus = Literal["Đang học", "Tạm nghỉ", "Đã nghỉ"]
CourseStatus = Literal["Đang hoạt động", "Tạm ngưng"]
ClassStatus = Literal["Đang hoạt động", "Tạm dừng"]
AttendanceStatus = Literal["Có mặt", "Đi trễ", "Vắng"]
AttendanceMethod = Literal["Nhận diện khuôn mặt", "Ghi nhận thủ công", "Kết thúc buổi học"]


class Schema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, from_attributes=True)


PHONE_MAX_DIGITS = 10


class StudentFields(Schema):
    student_code: str = Field(min_length=3, max_length=30, examples=["23T102011"])
    full_name: str = Field(min_length=2, max_length=120)
    class_id: str = Field(min_length=1)
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=254)
    phone: str | None = Field(default=None, max_length=25)
    status: StudentStatus = "Đang học"

    @field_validator("phone", mode="before")
    @classmethod
    def _empty_phone_is_missing(cls, value):
        # An empty form field means "no phone", not an empty-string phone number.
        if isinstance(value, str) and not value.strip():
            return None
        return value


class StudentInput(StudentFields):
    # Only incoming data is checked: rows saved before this rule existed must
    # still be readable through `Student`.
    @field_validator("phone")
    @classmethod
    def _phone_has_at_most_ten_digits(cls, value: str | None):
        if value is not None and not (value.isascii() and value.isdigit() and len(value) <= PHONE_MAX_DIGITS):
            raise ValueError(f"Số điện thoại chỉ gồm chữ số và tối đa {PHONE_MAX_DIGITS} số.")
        return value


class StudentCreate(StudentInput):
    consent: bool = Field(description="Xác nhận đã có sự đồng ý hợp lệ để bắt đầu đăng ký khuôn mặt.")


class StudentUpdate(StudentInput):
    pass


class Student(StudentFields):
    id: str
    # This value is owned by the biometric-template workflow.  It must not be
    # accepted from ordinary create/update payloads because that can drift from
    # the actual active template stored in `khuon_mat`.
    face_registered: bool
    face_status: Literal["NOT_REGISTERED", "COLLECTED", "PROCESSING", "TRAINED", "FAILED"] = "NOT_REGISTERED"
    face_registration_version: int = 0


class StudentImportResult(Schema):
    imported_count: int
    students: list[Student]


class ClassInput(Schema):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=150)
    faculty: str = Field(min_length=2, max_length=150)
    cohort: str = Field(min_length=2, max_length=40)
    status: ClassStatus = "Đang hoạt động"


class ClassCreate(ClassInput):
    pass


class ClassUpdate(ClassInput):
    pass


class ClassRecord(ClassInput):
    id: str


class CourseInput(Schema):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=150)
    credits: int = Field(ge=1, le=12)
    lecturer: str = Field(min_length=2, max_length=120)
    status: CourseStatus = "Đang hoạt động"


class CourseCreate(CourseInput):
    pass


class CourseUpdate(CourseInput):
    pass


class Course(CourseInput):
    id: str


SessionStatus = Literal["Đang diễn ra", "Đã kết thúc", "Đã hủy"]


class SessionInput(Schema):
    class_id: str = Field(min_length=1)
    course_id: str = Field(min_length=1)
    date: date
    start_time: time
    end_time: time
    status: SessionStatus = "Đang diễn ra"


class SessionCreate(SessionInput):
    pass


class SessionUpdate(SessionInput):
    pass


class SessionRecord(SessionInput):
    id: str


class SessionCloseResult(Schema):
    session: SessionRecord
    absent_count: int = Field(ge=0)


class AttendanceCreate(Schema):
    session_id: str = Field(min_length=1, max_length=80, description="Định danh buổi học để chống ghi nhận trùng.")
    student_id: str = Field(min_length=1)
    class_id: str = Field(min_length=1)
    course_id: str = Field(min_length=1)
    date: date
    attendance_time: time | None = None
    status: AttendanceStatus
    method: AttendanceMethod = "Ghi nhận thủ công"


class Attendance(AttendanceCreate):
    id: str


class AttendanceUpdate(Schema):
    """Manual correction of one record by an authorised lecturer/admin."""
    status: AttendanceStatus
    attendance_time: time | None = None
    reason: str = Field(min_length=3, max_length=300, description="Lý do chỉnh sửa, được lưu vào nhật ký thao tác.")


class AuditLog(Schema):
    id: str
    user_id: str | None
    username: str
    action: str
    entity: str
    entity_id: str | None
    detail: str | None
    created_at: datetime


class HealthResponse(Schema):
    status: Literal["ok"]
    service: str
    storage: str


class LoginRequest(Schema):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=256)


class AuthUser(Schema):
    id: str
    username: str
    role: str


class LoginResponse(Schema):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: int
    user: AuthUser


class FaceStatusResponse(Schema):
    integration: Literal["insightface"]
    insightface_integrated: bool
    image_processing_enabled: bool
    embedding_storage_enabled: bool
    model_name: str
    execution_provider: str
    embedding_dimension: int
    biometric_endpoints_enabled: bool
    recognition_mode: Literal["disabled", "experimental"]
    message: str


class FaceBoundingBox(Schema):
    x1: float
    y1: float
    x2: float
    y2: float


class FaceDetection(Schema):
    bounding_box: FaceBoundingBox
    detection_score: float = Field(ge=0.0, le=1.0)
    embedding_dimension: Literal[512]


class FaceDetectResponse(Schema):
    face_count: int = Field(ge=0)
    faces: list[FaceDetection]
    processing_time_ms: float = Field(ge=0)


class FaceRecognizeResponse(Schema):
    recognized: bool
    recognition_state: Literal["unverified", "experimental", "unknown"]
    student_id: str | None = None
    student_code: str | None = None
    full_name: str | None = None
    similarity_score: float | None = Field(default=None, ge=-1.0, le=1.0)
    processing_time_ms: float = Field(ge=0)
    message: str
    attendance_state: Literal["not_requested", "stabilizing", "recorded", "already_attended", "unknown"] = "not_requested"
    stable_frames: int = Field(default=0, ge=0)
    required_stable_frames: int = Field(default=0, ge=0)


class FaceRecognitionMatch(Schema):
    """Recognition outcome for one detected face in a camera frame."""

    bounding_box: FaceBoundingBox
    recognized: bool
    recognition_state: Literal["unverified", "experimental", "unknown"]
    student_id: str | None = None
    student_code: str | None = None
    full_name: str | None = None
    similarity_score: float | None = Field(default=None, ge=-1.0, le=1.0)
    message: str
    attendance_state: Literal["not_requested", "stabilizing", "recorded", "already_attended", "unknown"] = "not_requested"
    stable_frames: int = Field(default=0, ge=0)
    required_stable_frames: int = Field(default=0, ge=0)


class FaceRecognizeManyResponse(Schema):
    """All faces detected and evaluated from one submitted camera frame."""

    face_count: int = Field(ge=0)
    faces: list[FaceRecognitionMatch]
    processing_time_ms: float = Field(ge=0)
    message: str


class FaceRegistrationResponse(Schema):
    id: str
    student_id: str
    student_code: str
    status: Literal["NOT_REGISTERED", "COLLECTED", "PROCESSING", "TRAINED", "FAILED"]
    version: int
    target_count: int
    collected_count: int
    valid_count: int
    embedding_count: int
    embedding_dimension: int | None = None
    processing_time_ms: float | None = None
    failure_reason: str | None = None
    next_instruction: str | None = None


class FaceCaptureResponse(FaceRegistrationResponse):
    brightness: float
    sharpness: float
    yaw: float | None = None


class FaceDeleteResponse(Schema):
    status: Literal["revoked"]
    student_id: str
    message: str
