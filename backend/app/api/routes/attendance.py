from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from ...core.access import require_authenticated_write_access
from ...core.security import get_current_user
from ...database import get_db
from ...models import AttendanceModel, SessionModel, StudentModel
from ...repositories.sqlalchemy import create, get, list_models
from ...schemas import Attendance, AttendanceCreate, AttendanceStatus
router=APIRouter(prefix="/attendance",tags=["Attendance"],dependencies=[Depends(get_current_user)])
@router.get("",response_model=list[Attendance])
def listing(student_id:str|None=None,class_id:str|None=None,course_id:str|None=None,date_from:date|None=None,date_to:date|None=None,status_filter:AttendanceStatus|None=Query(None,alias="status"),db:Session=Depends(get_db)):
 out=[]
 for item in list_models(db,AttendanceModel):
  s=item.session
  if (not student_id or item.student_id==student_id) and (not class_id or s.class_id==class_id) and (not course_id or s.course_id==course_id) and (not date_from or s.date>=date_from) and (not date_to or s.date<=date_to) and (not status_filter or item.status==status_filter): out.append(item)
 return out
@router.get("/{item_id}",response_model=Attendance)
def one(item_id:str,db:Session=Depends(get_db)):
 item=get(db,AttendanceModel,item_id)
 if not item: raise HTTPException(404,"Không tìm thấy bản ghi điểm danh.")
 return item
@router.post("",response_model=Attendance,status_code=status.HTTP_201_CREATED,dependencies=[Depends(require_authenticated_write_access)])
def add(payload:AttendanceCreate,db:Session=Depends(get_db)):
 student=get(db,StudentModel,payload.student_id); session=get(db,SessionModel,payload.session_id)
 if not student or not session: raise HTTPException(422,"Sinh viên hoặc buổi học không hợp lệ.")
 if student.class_id!=session.class_id or payload.class_id!=session.class_id or payload.course_id!=session.course_id or payload.date!=session.date: raise HTTPException(422,"Sinh viên/lớp/môn/ngày không khớp buổi học.")
 if any(x.student_id==payload.student_id and x.session_id==payload.session_id for x in list_models(db,AttendanceModel)): raise HTTPException(409,"Sinh viên đã được ghi nhận trong buổi học này.")
 data=payload.model_dump(); [data.pop(key) for key in ("class_id","course_id","date")]
 return create(db,AttendanceModel,data)
