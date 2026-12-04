from __future__ import annotations
from datetime import date, datetime, time
import math
from sqlalchemy import JSON, CheckConstraint, Date, DateTime, ForeignKey, Time, Unicode, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from .database import Base

# SQL Server maps Unicode to NVARCHAR, preserving Vietnamese data while SQLite
# continues to accept the same declarations in its flexible type system.
String = Unicode

class ClassModel(Base):
    __tablename__="lop_hoc"
    id: Mapped[str]=mapped_column(String(36),primary_key=True); code: Mapped[str]=mapped_column("ma_lop",String(30),unique=True); name: Mapped[str]=mapped_column("ten_lop",String(150)); description: Mapped[str|None]=mapped_column("mo_ta",String(500),nullable=True); faculty: Mapped[str]=mapped_column(String(150),default="Công nghệ thông tin"); cohort: Mapped[str]=mapped_column(String(40),default=""); status: Mapped[str]=mapped_column(String(30),default="Đang hoạt động")
    students=relationship("StudentModel",back_populates="class_",passive_deletes=True); sessions=relationship("SessionModel",back_populates="class_",passive_deletes=True)
class StudentModel(Base):
    __tablename__="sinh_vien"
    id: Mapped[str]=mapped_column(String(36),primary_key=True); student_code: Mapped[str]=mapped_column("mssv",String(30),unique=True); full_name: Mapped[str]=mapped_column("ho_ten",String(120)); email: Mapped[str]=mapped_column(String(254)); class_id: Mapped[str]=mapped_column("lop_id",ForeignKey("lop_hoc.id",ondelete="RESTRICT")); phone: Mapped[str|None]=mapped_column(String(25),nullable=True); status: Mapped[str]=mapped_column("trang_thai",String(30)); face_registered: Mapped[bool]=mapped_column(default=False)
    face_status: Mapped[str] = mapped_column(String(30), default="NOT_REGISTERED")
    face_registration_version: Mapped[int] = mapped_column(default=0)
    class_=relationship("ClassModel",back_populates="students"); attendance=relationship("AttendanceModel",back_populates="student",passive_deletes=True); faces=relationship("FaceModel",back_populates="student",passive_deletes=True)
class CourseModel(Base):
    __tablename__="mon_hoc"
    id: Mapped[str]=mapped_column(String(36),primary_key=True); code: Mapped[str]=mapped_column("ma_mon",String(30),unique=True); name: Mapped[str]=mapped_column("ten_mon",String(150)); credits: Mapped[int]=mapped_column("so_tin_chi"); lecturer: Mapped[str]=mapped_column(String(120),default="Chưa cập nhật"); status: Mapped[str]=mapped_column(String(30),default="Đang hoạt động")
    sessions=relationship("SessionModel",back_populates="course",passive_deletes=True)
class SessionModel(Base):
    __tablename__="buoi_hoc"; __table_args__=(CheckConstraint("gio_bat_dau < gio_ket_thuc",name="ck_buoi_hoc_time"),)
    id: Mapped[str]=mapped_column(String(80),primary_key=True); class_id: Mapped[str]=mapped_column("lop_id",ForeignKey("lop_hoc.id",ondelete="RESTRICT")); course_id: Mapped[str]=mapped_column("mon_id",ForeignKey("mon_hoc.id",ondelete="RESTRICT")); date: Mapped[date]=mapped_column("ngay_hoc",Date); start_time: Mapped[time]=mapped_column("gio_bat_dau",Time); end_time: Mapped[time]=mapped_column("gio_ket_thuc",Time); status: Mapped[str]=mapped_column("trang_thai",String(30),default="Đã kết thúc")
    class_=relationship("ClassModel",back_populates="sessions"); course=relationship("CourseModel",back_populates="sessions"); attendance=relationship("AttendanceModel",back_populates="session",passive_deletes=True)
class AttendanceModel(Base):
    __tablename__="diem_danh"; __table_args__=(UniqueConstraint("sinh_vien_id","buoi_hoc_id",name="uq_diem_danh_student_session"),)
    id: Mapped[str]=mapped_column(String(36),primary_key=True); student_id: Mapped[str]=mapped_column("sinh_vien_id",ForeignKey("sinh_vien.id",ondelete="RESTRICT")); session_id: Mapped[str]=mapped_column("buoi_hoc_id",ForeignKey("buoi_hoc.id",ondelete="RESTRICT")); attendance_time: Mapped[time|None]=mapped_column("thoi_gian_diem_danh",Time,nullable=True); status: Mapped[str]=mapped_column("trang_thai",String(20)); method: Mapped[str]=mapped_column("phuong_thuc",String(50))
    student=relationship("StudentModel",back_populates="attendance"); session=relationship("SessionModel",back_populates="attendance")
    @property
    def class_id(self): return self.session.class_id
    @property
    def course_id(self): return self.session.course_id
    @property
    def date(self): return self.session.date
class FaceModel(Base):
    __tablename__="khuon_mat"
    id: Mapped[str]=mapped_column(String(36),primary_key=True); student_id: Mapped[str]=mapped_column("sinh_vien_id",ForeignKey("sinh_vien.id",ondelete="RESTRICT")); embedding: Mapped[list[float]|None]=mapped_column(JSON,nullable=True); model_name: Mapped[str]=mapped_column(String(80)); created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow); consent_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True); revoked_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    student=relationship("StudentModel",back_populates="faces")
    @validates("embedding")
    def validate_embedding(self,_,value):
        if value is not None and (not isinstance(value,list) or len(value)!=512 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in value)): raise ValueError("Embedding phải có đúng 512 số hữu hạn.")
        return value


class FaceRegistrationModel(Base):
    __tablename__ = "phien_dang_ky_khuon_mat"
    __table_args__ = (UniqueConstraint("sinh_vien_id", "version", name="uq_face_registration_student_version"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    student_id: Mapped[str] = mapped_column("sinh_vien_id", ForeignKey("sinh_vien.id", ondelete="RESTRICT"), nullable=False)
    version: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    target_count: Mapped[int] = mapped_column(nullable=False)
    collected_count: Mapped[int] = mapped_column(default=0, nullable=False)
    valid_count: Mapped[int] = mapped_column(default=0, nullable=False)
    embedding_count: Mapped[int] = mapped_column(default=0, nullable=False)
    embedding_dimension: Mapped[int | None] = mapped_column(nullable=True)
    processing_time_ms: Mapped[float | None] = mapped_column(nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    consent_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class FaceImageModel(Base):
    __tablename__ = "anh_khuon_mat"
    __table_args__ = (UniqueConstraint("phien_dang_ky_id", "sha256", name="uq_face_image_registration_hash"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    registration_id: Mapped[str] = mapped_column("phien_dang_ky_id", ForeignKey("phien_dang_ky_khuon_mat.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[str] = mapped_column("sinh_vien_id", ForeignKey("sinh_vien.id", ondelete="RESTRICT"), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    brightness: Mapped[float] = mapped_column(nullable=False)
    sharpness: Mapped[float] = mapped_column(nullable=False)
    yaw: Mapped[float | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class FaceEmbeddingSampleModel(Base):
    __tablename__ = "embedding_khuon_mat"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    registration_id: Mapped[str] = mapped_column("phien_dang_ky_id", ForeignKey("phien_dang_ky_khuon_mat.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[str] = mapped_column("sinh_vien_id", ForeignKey("sinh_vien.id", ondelete="RESTRICT"), nullable=False)
    image_id: Mapped[str | None] = mapped_column("anh_id", ForeignKey("anh_khuon_mat.id", ondelete="RESTRICT"), nullable=True)
    embedding: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
class UserModel(Base):
    __tablename__="nguoi_dung"
    id: Mapped[str]=mapped_column(String(36),primary_key=True); username: Mapped[str]=mapped_column("ten_dang_nhap",String(80),unique=True); password_hash: Mapped[str]=mapped_column("mat_khau_hash",String(255)); role: Mapped[str]=mapped_column("vai_tro",String(50)); status: Mapped[str]=mapped_column("trang_thai",String(30))


class AuditLogModel(Base):
    """Who changed sensitive data, when, and how (attendance, biometrics, students, sessions)."""
    __tablename__ = "nhat_ky_thao_tac"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str | None] = mapped_column("nguoi_dung_id", ForeignKey("nguoi_dung.id", ondelete="RESTRICT"), nullable=True)
    username: Mapped[str] = mapped_column("ten_dang_nhap", String(80), nullable=False)
    action: Mapped[str] = mapped_column("hanh_dong", String(50), nullable=False)
    entity: Mapped[str] = mapped_column("doi_tuong", String(50), nullable=False)
    entity_id: Mapped[str | None] = mapped_column("doi_tuong_id", String(80), nullable=True)
    detail: Mapped[str | None] = mapped_column("chi_tiet", String(1000), nullable=True)
    # Local server time, like attendance times, so the log reads naturally.
    created_at: Mapped[datetime] = mapped_column("thoi_gian", DateTime, default=datetime.now, nullable=False, index=True)
