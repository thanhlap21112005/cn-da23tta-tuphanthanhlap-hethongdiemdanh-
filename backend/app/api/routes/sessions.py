"""Authenticated CRUD endpoints for actual class sessions."""

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.access import require_authenticated_write_access
from ...core.security import get_current_user
from ...database import get_db
from ...models import AttendanceModel, ClassModel, CourseModel, SessionModel
from ...repositories.sqlalchemy import create, delete, get, list_models, update
from ...schemas.models import SessionCreate, SessionRecord, SessionUpdate

router = APIRouter(prefix="/sessions", tags=["Sessions"], dependencies=[Depends(get_current_user)])


def _get_session(item_id: str, db: Session) -> SessionModel:
    item = get(db, SessionModel, item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy buổi học.")
    return item


def _validate_payload(payload: SessionCreate | SessionUpdate, db: Session) -> None:
    if payload.start_time >= payload.end_time:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Giờ bắt đầu phải sớm hơn giờ kết thúc.")
    if not get(db, ClassModel, payload.class_id) or not get(db, CourseModel, payload.course_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lớp học hoặc môn học không hợp lệ.")


@router.get("", response_model=list[SessionRecord])
def listing(class_id: str | None = None, course_id: str | None = None, db: Session = Depends(get_db)):
    return [item for item in list_models(db, SessionModel) if (not class_id or item.class_id == class_id) and (not course_id or item.course_id == course_id)]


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
    if any(record.session_id == item_id for record in list_models(db, AttendanceModel)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Không thể sửa buổi học đã có bản ghi điểm danh.")
    return update(db, item, payload.model_dump())


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_authenticated_write_access)])
def remove(item_id: str, db: Session = Depends(get_db)):
    item = _get_session(item_id, db)
    if any(record.session_id == item_id for record in list_models(db, AttendanceModel)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Không thể xóa buổi học đã có bản ghi điểm danh.")
    delete(db, item)
