import csv
import io
import re
import unicodedata
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter,Depends,File,Form,HTTPException,Query,UploadFile,status
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ...core.access import require_authenticated_write_access
from ...core.config import settings
from ...core.security import get_current_user, require_admin_or_lecturer
from ...database import get_db
from ...models import UserModel,AttendanceModel,ClassModel,FaceEmbeddingSampleModel,FaceImageModel,FaceModel,FaceRegistrationModel,StudentModel
from ...repositories.sqlalchemy import create,delete,exists_value,get,list_models,update
from ...schemas import Student,StudentCreate,StudentImportResult,StudentInput,StudentUpdate
from ...services.face_collection import image_path
from ...services import audit
from ...services.recognition_candidates import invalidate_recognition_candidates
router=APIRouter(prefix="/students",tags=["Students"],dependencies=[Depends(get_current_user)])

_IMPORT_MAX_BYTES = 2 * 1024 * 1024
_IMPORT_MAX_ROWS = 1000


def _normalise_csv_header(value: str) -> str:
 value = "".join(character for character in unicodedata.normalize("NFD", value.lstrip("\ufeff").strip().casefold()) if unicodedata.category(character) != "Mn")
 return re.sub(r"[^a-z0-9]+", "_", value).strip("_")


def _import_error(rows: list[dict[str, object]]) -> HTTPException:
 preview = "; ".join(f"Dòng {item['row']}: {item['message']}" for item in rows[:5])
 suffix = "" if len(rows) <= 5 else f"; và {len(rows) - 5} lỗi khác"
 return HTTPException(422, f"Không thể nhập danh sách. {preview}{suffix}")


@router.post("/import", response_model=StudentImportResult, status_code=201, dependencies=[Depends(require_authenticated_write_access)])
async def import_students(file: UploadFile = File(...), consent: bool = Form(...), db: Session = Depends(get_db), current_user: UserModel = Depends(require_admin_or_lecturer)):
 """Import a UTF-8 CSV after validating every row; no partial batch is saved."""
 if not consent:
  raise HTTPException(422, "Cần xác nhận đã có sự đồng ý hợp lệ cho toàn bộ sinh viên trong tệp.")
 if not (file.filename or "").casefold().endswith(".csv"):
  raise HTTPException(415, "Chỉ hỗ trợ tệp CSV UTF-8 (.csv).")
 payload = await file.read(_IMPORT_MAX_BYTES + 1)
 if len(payload) > _IMPORT_MAX_BYTES:
  raise HTTPException(413, "Tệp CSV vượt quá giới hạn 2 MB.")
 try:
  text = payload.decode("utf-8-sig")
 except UnicodeDecodeError as exc:
  raise HTTPException(422, "Tệp CSV phải được mã hóa UTF-8.") from exc
 delimiter = ";" if text.count(";") > text.count(",") else ","
 reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
 if not reader.fieldnames:
  raise HTTPException(422, "Tệp CSV phải có dòng tiêu đề.")
 fields = {_normalise_csv_header(name): name for name in reader.fieldnames if name}
 aliases = {
  "student_code": ("student_code", "mssv", "ma_sinh_vien"),
  "full_name": ("full_name", "ho_ten", "ten_sinh_vien"),
  "email": ("email",),
  "phone": ("phone", "so_dien_thoai", "dien_thoai"),
  "class_code": ("class_code", "ma_lop"),
  "status": ("status", "trang_thai"),
 }
 columns = {name: next((fields[alias] for alias in names if alias in fields), None) for name, names in aliases.items()}
 required = ("student_code", "full_name", "email", "class_code")
 missing = [name for name in required if not columns[name]]
 if missing:
  raise HTTPException(422, f"Thiếu cột bắt buộc: {', '.join(missing)}.")
 classes_by_code = {item.code.casefold(): item for item in list_models(db, ClassModel)}
 existing_codes = {item.student_code.casefold() for item in list_models(db, StudentModel)}
 candidates: list[StudentInput] = []
 errors: list[dict[str, object]] = []
 seen_codes: set[str] = set()
 for row_number, row in enumerate(reader, start=2):
  if not any((value or "").strip() for value in row.values()):
   continue
  if len(candidates) + len(errors) >= _IMPORT_MAX_ROWS:
   errors.append({"row": row_number, "message": f"Chỉ được nhập tối đa {_IMPORT_MAX_ROWS} dòng."})
   break
  values = {name: ((row.get(column) or "").strip() if column else "") for name, column in columns.items()}
  class_model = classes_by_code.get(values["class_code"].casefold())
  if not class_model:
   errors.append({"row": row_number, "message": f"Mã lớp '{values['class_code']}' không tồn tại."})
   continue
  try:
   candidate = StudentInput.model_validate({
    "student_code": values["student_code"], "full_name": values["full_name"], "email": values["email"],
    "phone": values["phone"] or None, "class_id": class_model.id,
    "status": values["status"] or "Đang học",
   })
  except ValidationError as exc:
   phone_error = next((str(e["ctx"]["error"]) for e in exc.errors() if e["loc"] == ("phone",) and e["type"] == "value_error"), None)
   errors.append({"row": row_number, "message": phone_error or "Dữ liệu sinh viên không hợp lệ."})
   continue
  code = candidate.student_code.casefold()
  if code in existing_codes or code in seen_codes:
   errors.append({"row": row_number, "message": f"MSSV '{candidate.student_code}' đã tồn tại hoặc bị lặp trong tệp."})
   continue
  seen_codes.add(code)
  candidates.append(candidate)
 if errors:
  raise _import_error(errors)
 if not candidates:
  raise HTTPException(422, "Tệp CSV không có dòng sinh viên hợp lệ để nhập.")
 students: list[StudentModel] = []
 try:
  for candidate in candidates:
   student = StudentModel(id=str(uuid4()), **candidate.model_dump(), face_registered=False, face_status="NOT_REGISTERED", face_registration_version=1)
   db.add(student)
   students.append(student)
  # Flush students first because FaceRegistrationModel does not have an ORM
  # relationship to StudentModel that would otherwise establish flush order.
  db.flush()
  for student in students:
   db.add(FaceRegistrationModel(id=str(uuid4()), student_id=student.id, version=1, status="NOT_REGISTERED", target_count=settings.face_collection_target, consent_at=datetime.utcnow()))
  audit.record(db, current_user, "Nhập danh sách CSV", "Sinh viên", None, f"{len(students)} sinh viên từ tệp {file.filename}; đã xác nhận đồng ý thu thập khuôn mặt.")
  db.commit()
  for student in students: db.refresh(student)
 except IntegrityError as exc:
  db.rollback()
  raise HTTPException(409, "Không thể nhập vì một MSSV vừa được tạo bởi phiên khác. Hãy tải lại danh sách và thử lại.") from exc
 invalidate_recognition_candidates()
 return StudentImportResult(imported_count=len(students), students=students)


@router.get("",response_model=list[Student])
def list_students(search:str|None=Query(None),class_id:str|None=None,face_registered:bool|None=None,db:Session=Depends(get_db)):
 t=search.casefold() if search else ""; return [x for x in list_models(db,StudentModel) if (not t or t in x.student_code.casefold() or t in x.full_name.casefold()) and (not class_id or x.class_id==class_id) and (face_registered is None or x.face_registered is face_registered)]
@router.get("/{student_id}",response_model=Student)
def get_student(student_id:str,db:Session=Depends(get_db)):
 x=get(db,StudentModel,student_id)
 if not x: raise HTTPException(404,"Không tìm thấy sinh viên.")
 return x
@router.post("",response_model=Student,status_code=201,dependencies=[Depends(require_authenticated_write_access)])
def create_student(payload:StudentCreate,db:Session=Depends(get_db),current_user:UserModel=Depends(require_admin_or_lecturer)):
 if not payload.consent: raise HTTPException(422,"Cần xác nhận sự đồng ý hợp lệ để đăng ký khuôn mặt ngay khi thêm sinh viên.")
 if not get(db,ClassModel,payload.class_id): raise HTTPException(422,"Lớp học không hợp lệ.")
 if exists_value(db,StudentModel,"student_code",payload.student_code): raise HTTPException(409,"MSSV đã tồn tại.")
 student=StudentModel(id=str(uuid4()),**payload.model_dump(exclude={"consent"}),face_registered=False,face_status="NOT_REGISTERED",face_registration_version=1)
 db.add(student); db.flush()
 registration=FaceRegistrationModel(id=str(uuid4()),student_id=student.id,version=1,status="NOT_REGISTERED",target_count=settings.face_collection_target,consent_at=datetime.utcnow())
 db.add(registration)
 audit.record(db,current_user,"Thêm sinh viên","Sinh viên",student.id,f"{student.student_code} — {student.full_name}; đã xác nhận đồng ý thu thập khuôn mặt.")
 try:
  db.commit(); db.refresh(student)
 except IntegrityError as exc:
  db.rollback(); raise HTTPException(409,"MSSV đã tồn tại.") from exc
 return student
@router.put("/{student_id}",response_model=Student,dependencies=[Depends(require_authenticated_write_access)])
def update_student(student_id:str,payload:StudentUpdate,db:Session=Depends(get_db),current_user:UserModel=Depends(require_admin_or_lecturer)):
 x=get_student(student_id,db)
 if not get(db,ClassModel,payload.class_id): raise HTTPException(422,"Lớp học không hợp lệ.")
 if exists_value(db,StudentModel,"student_code",payload.student_code,student_id): raise HTTPException(409,"MSSV đã tồn tại.")
 changes=[f"{key}: {getattr(x,key)} → {value}" for key,value in payload.model_dump().items() if getattr(x,key)!=value]
 if changes: audit.record(db,current_user,"Sửa sinh viên","Sinh viên",x.id,f"{x.student_code}: "+"; ".join(changes))
 updated=update(db,x,payload.model_dump()); invalidate_recognition_candidates(); return updated
@router.delete("/{student_id}",status_code=204,dependencies=[Depends(require_authenticated_write_access)])
def delete_student(student_id:str,db:Session=Depends(get_db),current_user:UserModel=Depends(require_admin_or_lecturer)):
 x=get_student(student_id,db)
 # Deleting a student is explicit user action. Attendance history and biometric
 # records must be removed first so SQLite foreign keys remain consistent.
 registrations=list(db.query(FaceRegistrationModel).filter_by(student_id=student_id))
 image_paths=[item.file_path for registration in registrations for item in db.query(FaceImageModel).filter_by(registration_id=registration.id)]
 db.query(AttendanceModel).filter_by(student_id=student_id).delete(synchronize_session=False)
 for registration in registrations:
  db.query(FaceEmbeddingSampleModel).filter_by(registration_id=registration.id).delete(synchronize_session=False)
  db.query(FaceImageModel).filter_by(registration_id=registration.id).delete(synchronize_session=False)
  db.delete(registration)
 db.query(FaceModel).filter_by(student_id=student_id).delete(synchronize_session=False)
 try:
  audit.record(db,current_user,"Xóa sinh viên","Sinh viên",x.id,f"{x.student_code} — {x.full_name}; xóa kèm điểm danh, ảnh và dữ liệu khuôn mặt.")
  db.delete(x); db.commit(); invalidate_recognition_candidates()
 except IntegrityError as exc:
  db.rollback(); raise HTTPException(409,"Không thể xóa sinh viên vì còn dữ liệu liên quan được bảo vệ.") from exc
 for relative_path in image_paths:
  try: image_path(relative_path).unlink(missing_ok=True)
  except (OSError, ValueError): pass
