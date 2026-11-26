from datetime import date,time
import os
import secrets
from sqlalchemy import select
from . import database
from .core.security import hash_password
from .models import ClassModel,CourseModel,SessionModel,StudentModel,UserModel
def add(db,model,x):
 if not db.get(model,x["id"]): db.add(model(**x))
def seed(*, admin_password: str | None = None):
 db=database.SessionLocal()
 created_admin=False
 try:
  for x in [{"id":"class-01","code":"DA23TTA","name":"Đại học CNTT A","faculty":"Công nghệ thông tin","cohort":"2023–2027","status":"Đang hoạt động"},{"id":"class-02","code":"DA23TTB","name":"Đại học CNTT B","faculty":"Công nghệ thông tin","cohort":"2023–2027","status":"Đang hoạt động"}]: add(db,ClassModel,x)
  for x in [{"id":"course-01","code":"IT401","name":"Lập trình Web","credits":3,"lecturer":"Giảng viên mẫu","status":"Đang hoạt động"},{"id":"course-02","code":"IT302","name":"Cơ sở dữ liệu","credits":3,"lecturer":"Giảng viên mẫu","status":"Đang hoạt động"}]: add(db,CourseModel,x)
  for x in [{"id":"student-01","student_code":"23T102001","full_name":"Sinh viên Mẫu A","class_id":"class-01","email":"a@mock.local","phone":None,"status":"Đang học","face_registered":False},{"id":"student-02","student_code":"23T102002","full_name":"Sinh viên Mẫu B","class_id":"class-01","email":"b@mock.local","phone":None,"status":"Đang học","face_registered":False}]: add(db,StudentModel,x)
  add(db,SessionModel,{"id":"session-01","class_id":"class-01","course_id":"course-01","date":date(2026,10,9),"start_time":time(8),"end_time":time(10),"status":"Đã kết thúc"}); db.commit()
  if admin_password and not db.scalar(select(UserModel).where(UserModel.username=="admin1")):
   db.add(UserModel(id="admin-01",username="admin1",password_hash=hash_password(admin_password),role="Admin",status="Đang hoạt động")); db.commit(); created_admin=True
 finally: db.close()
 return created_admin
if __name__=="__main__":
 password=os.getenv("INITIAL_ADMIN_PASSWORD") or secrets.token_urlsafe(18)
 created_admin=seed(admin_password=password)
 print("Demo seed completed (idempotent).")
 if created_admin:
  print("Initial admin username: admin1")
  if not os.getenv("INITIAL_ADMIN_PASSWORD"): print(f"Initial admin password (save it now): {password}")
 else: print("admin1 already exists; its password was not changed.")
