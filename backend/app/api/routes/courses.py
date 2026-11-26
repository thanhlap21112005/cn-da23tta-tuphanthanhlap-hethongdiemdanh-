from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy.orm import Session
from ...core.access import require_authenticated_write_access
from ...core.security import get_current_user
from ...database import get_db
from ...models import CourseModel,SessionModel
from ...repositories.sqlalchemy import *
from ...schemas import Course,CourseCreate,CourseUpdate
router=APIRouter(prefix="/courses",tags=["Courses"],dependencies=[Depends(get_current_user)])
@router.get("",response_model=list[Course])
def listing(search:str|None=None,active_only:bool=False,db:Session=Depends(get_db)):
 t=search.casefold() if search else ""; return [x for x in list_models(db,CourseModel) if (not t or t in x.code.casefold() or t in x.name.casefold()) and(not active_only or x.status=="Đang hoạt động")]
@router.get("/{item_id}",response_model=Course)
def one(item_id:str,db:Session=Depends(get_db)):
 x=get(db,CourseModel,item_id)
 if not x: raise HTTPException(404,"Không tìm thấy môn học.")
 return x
@router.post("",response_model=Course,status_code=201,dependencies=[Depends(require_authenticated_write_access)])
def add(p:CourseCreate,db:Session=Depends(get_db)):
 if exists_value(db,CourseModel,"code",p.code): raise HTTPException(409,"Mã môn học đã tồn tại.")
 return create(db,CourseModel,p.model_dump())
@router.put("/{item_id}",response_model=Course,dependencies=[Depends(require_authenticated_write_access)])
def edit(item_id:str,p:CourseUpdate,db:Session=Depends(get_db)):
 x=one(item_id,db)
 if exists_value(db,CourseModel,"code",p.code,item_id): raise HTTPException(409,"Mã môn học đã tồn tại.")
 return update(db,x,p.model_dump())
@router.delete("/{item_id}",status_code=204,dependencies=[Depends(require_authenticated_write_access)])
def remove(item_id:str,db:Session=Depends(get_db)):
 x=one(item_id,db)
 if any(y.course_id==item_id for y in list_models(db,SessionModel)): raise HTTPException(409,"Không thể xóa môn học đang được tham chiếu.")
 delete(db,x)
