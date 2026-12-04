"""Authenticated CRUD endpoints for actual class sessions."""

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...core.access import require_authenticated_write_access
from ...core.security import get_current_user, require_admin_or_lecturer
from ...database import get_db
from ...models import AttendanceModel, ClassModel, CourseModel, SessionModel, StudentModel, UserModel
from ...repositories.sqlalchemy import create, delete, get, update
from ...services import audit
from ...schemas.models import SessionCloseResult, SessionCreate, SessionRecord, SessionUpdate

router = APIRouter(prefix="/sessions", tags=["Sessions"], dependencies=[Depends(get_current_user)])


def _get_session(item_id: str, db: Session) -> SessionModel:
    item = get(db, SessionModel, item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy buổi học.")
    return item


def _has_attendance(db: Session, session_id: str) -> bool:
    return db.scalar(select(AttendanceModel.id).where(AttendanceModel.session_id == session_id).limit(1)) is not None


def _validate_payload(payload: SessionCreate | SessionUpdate, db: Session) -> None:
    if payload.start_time >= payload.end_time:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Giờ bắt đầu phải sớm hơn giờ kết thúc.")
    if not get(db, ClassModel, payload.class_id) or not get(db, CourseModel, payload.course_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lớp học hoặc môn học không hợp lệ.")


@router.get("", response_model=list[SessionRecord])
def listing(class_id: str | None = None, course_id: str | None = None, db: Session = Depends(get_db)):
    query = select(SessionModel).order_by(SessionModel.date.desc(), SessionModel.start_time.desc())
    if class_id:
        query = query.where(SessionModel.class_id == class_id)
    if course_id:
        query = query.where(SessionModel.course_id == course_id)
    return list(db.scalars(query))


@router.get("/{item_id}", response_model=SessionRecord)
def one(item_id: str, db: Session = Depends(get_db)):
    return _get_session(item_id, db)


@router.post("", response_model=SessionRecord, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_authenticated_write_access)])
def add(payload: SessionCreate, db: Session = Depends(get_db)):
    _validate_payload(payload, db)
    return create(db, SessionModel, payload.model_dump(), item_id=str(uuid4()))


@router.put("/{item_id}", response_model=SessionRecord, dependencies=[Depends(require_authenticated_write_access)])
def edit(item_id: str, payload: SessionUpdate, db: Session = Depends(get_db)):
    item = _get_session(item_id, db)
    _validate_payload(payload, db)
    if _has_attendance(db, item_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Không thể sửa buổi học đã có bản ghi điểm danh. Dùng chức năng Kết thúc buổi học để đóng buổi.")
    return update(db, item, payload.model_dump())


@router.post("/{item_id}/close", response_model=SessionCloseResult, dependencies=[Depends(require_authenticated_write_access)])
def close(item_id: str, db: Session = Depends(get_db), current_user: UserModel = Depends(require_admin_or_lecturer)):
    """End a session and record every studying student without attendance as absent."""
    item = _get_session(item_id, db)
    if item.status == "Đã hủy":
        raise HTTPException(status.HTTP_409_CONFLICT, "Không thể kết thúc buổi học đã hủy.")
    attended = set(db.scalars(select(AttendanceModel.student_id).where(AttendanceModel.session_id == item_id)))
    students = db.scalars(select(StudentModel).where(StudentModel.class_id == item.class_id, StudentModel.status == "Đang học"))
    absent = [student for student in students if student.id not in attended]
    for student in absent:
        db.add(AttendanceModel(id=str(uuid4()), student_id=student.id, session_id=item_id, attendance_time=None, status="Vắng", method="Kết thúc buổi học"))
    item.status = "Đã kết thúc"
    audit.record(db, current_user, "Kết thúc buổi học", "Buổi học", item.id, f"Buổi {item.date} lớp {item.class_.code}: ghi Vắng {len(absent)} sinh viên.")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Có sinh viên vừa được điểm danh trong lúc kết thúc buổi học. Hãy thử lại.") from exc
    db.refresh(item)
    return SessionCloseResult(session=SessionRecord.model_validate(item), absent_count=len(absent))


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_authenticated_write_access)])
def remove(item_id: str, db: Session = Depends(get_db), current_user: UserModel = Depends(require_admin_or_lecturer)):
    item = _get_session(item_id, db)
    if _has_attendance(db, item_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Không thể xóa buổi học đã có bản ghi điểm danh.")
    audit.record(db, current_user, "Xóa buổi học", "Buổi học", item.id, f"Buổi {item.date} {item.start_time}–{item.end_time} lớp {item.class_.code}.")
    delete(db, item)
