from __future__ import annotations

from copy import deepcopy
from threading import RLock
from uuid import uuid4


INITIAL_CLASSES = [
    {"id": "class-01", "code": "DA23TTA", "name": "Đại học CNTT A", "faculty": "Công nghệ thông tin", "cohort": "2023–2027", "status": "Đang hoạt động"},
    {"id": "class-02", "code": "DA23TTB", "name": "Đại học CNTT B", "faculty": "Công nghệ thông tin", "cohort": "2023–2027", "status": "Đang hoạt động"},
    {"id": "class-03", "code": "DA23TTC", "name": "Đại học CNTT C", "faculty": "Công nghệ thông tin", "cohort": "2023–2027", "status": "Đang hoạt động"},
]
INITIAL_COURSES = [
    {"id": "course-01", "code": "IT401", "name": "Lập trình Web", "credits": 3, "lecturer": "TS. Nguyễn Văn An", "status": "Đang hoạt động"},
    {"id": "course-02", "code": "IT302", "name": "Cơ sở dữ liệu", "credits": 3, "lecturer": "ThS. Trần Thị Bình", "status": "Đang hoạt động"},
    {"id": "course-03", "code": "IT201", "name": "Lập trình hướng đối tượng", "credits": 3, "lecturer": "ThS. Lê Văn Cường", "status": "Đang hoạt động"},
]
INITIAL_STUDENTS = [
    {"id": "student-01", "student_code": "23T102001", "full_name": "Nguyễn Minh Anh", "class_id": "class-01", "email": "anh.nm@mock.local", "phone": "0901234567", "status": "Đang học", "face_registered": True},
    {"id": "student-02", "student_code": "23T102002", "full_name": "Trần Quốc Bảo", "class_id": "class-01", "email": "bao.tq@mock.local", "phone": "0902234567", "status": "Đang học", "face_registered": True},
    {"id": "student-03", "student_code": "23T102003", "full_name": "Lê Thu Hà", "class_id": "class-02", "email": "ha.lt@mock.local", "phone": "0903234567", "status": "Đang học", "face_registered": False},
    {"id": "student-04", "student_code": "23T102004", "full_name": "Phạm Gia Huy", "class_id": "class-02", "email": "huy.pg@mock.local", "phone": "0904234567", "status": "Đang học", "face_registered": True},
    {"id": "student-05", "student_code": "23T102005", "full_name": "Võ Khánh Linh", "class_id": "class-03", "email": "linh.vk@mock.local", "phone": "0905234567", "status": "Tạm nghỉ", "face_registered": False},
]
INITIAL_ATTENDANCE = [
    {"id": "attendance-01", "session_id": "session-2026-09-10-class-01-course-01", "student_id": "student-01", "class_id": "class-01", "course_id": "course-01", "date": "2026-09-10", "attendance_time": "08:01:16", "status": "Có mặt", "method": "Nhận diện khuôn mặt"},
    {"id": "attendance-02", "session_id": "session-2026-09-10-class-01-course-01", "student_id": "student-02", "class_id": "class-01", "course_id": "course-01", "date": "2026-09-10", "attendance_time": "08:13:42", "status": "Đi trễ", "method": "Nhận diện khuôn mặt"},
]


class InMemoryRepository:
    def __init__(self, seed: list[dict]):
        self._seed = deepcopy(seed)
        self._items = deepcopy(seed)
        self._lock = RLock()

    def reset(self) -> None:
        with self._lock:
            self._items = deepcopy(self._seed)

    def list(self) -> list[dict]:
        with self._lock:
            return deepcopy(self._items)

    def get(self, item_id: str) -> dict | None:
        with self._lock:
            item = next((item for item in self._items if item["id"] == item_id), None)
            return deepcopy(item) if item else None

    def create(self, data: dict) -> dict:
        with self._lock:
            item = {"id": str(uuid4()), **deepcopy(data)}
            self._items.append(item)
            return deepcopy(item)

    def update(self, item_id: str, data: dict) -> dict | None:
        with self._lock:
            for index, item in enumerate(self._items):
                if item["id"] == item_id:
                    updated = {"id": item_id, **deepcopy(data)}
                    self._items[index] = updated
                    return deepcopy(updated)
            return None

    def delete(self, item_id: str) -> bool:
        with self._lock:
            for index, item in enumerate(self._items):
                if item["id"] == item_id:
                    self._items.pop(index)
                    return True
            return False


classes_repository = InMemoryRepository(INITIAL_CLASSES)
courses_repository = InMemoryRepository(INITIAL_COURSES)
students_repository = InMemoryRepository(INITIAL_STUDENTS)
attendance_repository = InMemoryRepository(INITIAL_ATTENDANCE)


def reset_all_repositories() -> None:
    for repository in (classes_repository, courses_repository, students_repository, attendance_repository):
        repository.reset()
