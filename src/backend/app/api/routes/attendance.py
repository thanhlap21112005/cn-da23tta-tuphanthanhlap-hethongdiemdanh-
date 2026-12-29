"""Attendance records: listing with filters, manual entry, correction and deletion."""

from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...core.security import get_current_user, require_admin, require_admin_or_lecturer
from ...database import get_db
from ...models import AttendanceModel, SessionModel, StudentModel, UserModel
from ...repositories.sqlalchemy import get
from ...schemas import Attendance, AttendanceCreate, AttendanceStatus, AttendanceUpdate
from ...services import audit

router = APIRouter(prefix="/attendance", tags=["Attendance"], dependencies=[Depends(get_current_user)])


def _get_record(db: Session, item_id: str) -> AttendanceModel:
    item = get(db, AttendanceModel, item_id)
    if not item:
        raise HTTPException(404, "Không tìm thấy bản ghi điểm danh.")
    return item


def _describe(item: AttendanceModel) -> str:
    return f"{item.status}, giờ {item.attendance_time or '—'}, phương thức {item.method}"


@router.get("", response_model=list[Attendance])
def listing(
    student_id: str | None = None,
    class_id: str | None = None,
    course_id: str | None = None,
    session_id: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    status_filter: AttendanceStatus | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
):
    query = select(AttendanceModel).join(SessionModel).order_by(SessionModel.date.desc(), SessionModel.start_time.desc(), AttendanceModel.attendance_time)
    if student_id: query = query.where(AttendanceModel.student_id == student_id)
    if class_id: query = query.where(SessionModel.class_id == class_id)
    if course_id: query = query.where(SessionModel.course_id == course_id)
    if session_id: query = query.where(AttendanceModel.session_id == session_id)
    if date_from: query = query.where(SessionModel.date >= date_from)
    if date_to: query = query.where(SessionModel.date <= date_to)
    if status_filter: query = query.where(AttendanceModel.status == status_filter)
    return list(db.scalars(query))


@router.get("/{item_id}", response_model=Attendance)
def one(item_id: str, db: Session = Depends(get_db)):
    return _get_record(db, item_id)


@router.post("", response_model=Attendance, status_code=status.HTTP_201_CREATED)
def add(payload: AttendanceCreate, db: Session = Depends(get_db), current_user: UserModel = Depends(require_admin_or_lecturer)):
    """Manual attendance entry, e.g. when the camera cannot verify a student."""
    student = get(db, StudentModel, payload.student_id); session = get(db, SessionModel, payload.session_id)
    if not student or not session: raise HTTPException(422, "Sinh viên hoặc buổi học không hợp lệ.")
    if student.class_id != session.class_id or payload.class_id != session.class_id or payload.course_id != session.course_id or payload.date != session.date:
        raise HTTPException(422, "Sinh viên/lớp/môn/ngày không khớp buổi học.")
    if session.status == "Đã hủy": raise HTTPException(409, "Không thể điểm danh cho buổi học đã hủy.")
    duplicate = HTTPException(409, "Sinh viên đã được ghi nhận trong buổi học này.")
    if db.scalar(select(AttendanceModel.id).where(AttendanceModel.student_id == payload.student_id, AttendanceModel.session_id == payload.session_id)): raise duplicate
    data = payload.model_dump(); [data.pop(key) for key in ("class_id", "course_id", "date")]
    if data["status"] == "Vắng": data["attendance_time"] = None
    try:
        item = AttendanceModel(id=str(uuid4()), **data)
        db.add(item)
        audit.record(db, current_user, "Ghi điểm danh thủ công", "Điểm danh", item.id, f"{student.student_code} — buổi {session.date}: {_describe(item)}")
        db.commit(); db.refresh(item)
        return item
    except IntegrityError as exc:
        # Another request recorded the same student/session between the check and the insert.
        db.rollback(); raise duplicate from exc


@router.put("/{item_id}", response_model=Attendance)
def edit(item_id: str, payload: AttendanceUpdate, db: Session = Depends(get_db), current_user: UserModel = Depends(require_admin_or_lecturer)):
    """Correct a record (e.g. a wrong camera result); the old and new values are audited."""
    item = _get_record(db, item_id)
    if item.session.status == "Đã hủy": raise HTTPException(409, "Không thể sửa điểm danh của buổi học đã hủy.")
    before = _describe(item)
    item.status = payload.status
    item.attendance_time = None if payload.status == "Vắng" else payload.attendance_time or item.attendance_time
    if payload.status != "Vắng" and item.attendance_time is None:
        raise HTTPException(422, "Cần nhập giờ điểm danh cho trạng thái Có mặt hoặc Đi trễ.")
    if before == _describe(item):
        raise HTTPException(422, "Không có thay đổi nào để lưu.")
    audit.record(db, current_user, "Sửa điểm danh", "Điểm danh", item.id, f"{item.student.student_code} — buổi {item.session.date}: {before} → {_describe(item)}. Lý do: {payload.reason}")
    db.commit(); db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove(item_id: str, reason: str = Query(..., min_length=3, max_length=300), db: Session = Depends(get_db), current_user: UserModel = Depends(require_admin)):
    item = _get_record(db, item_id)
    audit.record(db, current_user, "Xóa điểm danh", "Điểm danh", item.id, f"{item.student.student_code} — buổi {item.session.date}: {_describe(item)}. Lý do: {reason}")
    db.delete(item); db.commit()
