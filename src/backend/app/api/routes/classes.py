from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy.orm import Session
from ...core.access import require_authenticated_write_access
from ...core.security import get_current_user
from ...database import get_db
from ...models import ClassModel,StudentModel,SessionModel
from ...repositories.sqlalchemy import *
from ...schemas import ClassCreate,ClassRecord,ClassUpdate
router=APIRouter(prefix="/classes",tags=["Classes"],dependencies=[Depends(get_current_user)])
@router.get("",response_model=list[ClassRecord])
def listing(search:str|None=None,db:Session=Depends(get_db)):
 t=search.casefold() if search else ""; return [x for x in list_models(db,ClassModel) if not t or t in x.code.casefold() or t in x.name.casefold()]
@router.get("/{item_id}",response_model=ClassRecord)
def one(item_id:str,db:Session=Depends(get_db)):
 x=get(db,ClassModel,item_id)
 if not x: raise HTTPException(404,"Không tìm thấy lớp học.")
 return x
@router.post("",response_model=ClassRecord,status_code=201,dependencies=[Depends(require_authenticated_write_access)])
def add(p:ClassCreate,db:Session=Depends(get_db)):
 if exists_value(db,ClassModel,"code",p.code): raise HTTPException(409,"Mã lớp đã tồn tại.")
 return create(db,ClassModel,p.model_dump())
@router.put("/{item_id}",response_model=ClassRecord,dependencies=[Depends(require_authenticated_write_access)])
def edit(item_id:str,p:ClassUpdate,db:Session=Depends(get_db)):
 x=one(item_id,db)
 if exists_value(db,ClassModel,"code",p.code,item_id): raise HTTPException(409,"Mã lớp đã tồn tại.")
 return update(db,x,p.model_dump())
@router.delete("/{item_id}",status_code=204,dependencies=[Depends(require_authenticated_write_access)])
def remove(item_id:str,db:Session=Depends(get_db)):
 x=one(item_id,db)
 if any(y.class_id==item_id for y in list_models(db,StudentModel))+any(y.class_id==item_id for y in list_models(db,SessionModel)): raise HTTPException(409,"Không thể xóa lớp đang được tham chiếu.")
 delete(db,x)
