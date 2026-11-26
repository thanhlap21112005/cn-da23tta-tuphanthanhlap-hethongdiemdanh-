from __future__ import annotations

from fastapi import HTTPException, status

from ..repositories import attendance_repository, classes_repository, courses_repository, students_repository


def require(repository, item_id: str, label: str) -> dict:
    item = repository.get(item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy {label} với id '{item_id}'.")
    return item


def require_class(class_id: str) -> dict:
    return require(classes_repository, class_id, "lớp học")


def require_course(course_id: str) -> dict:
    return require(courses_repository, course_id, "môn học")


def require_student(student_id: str) -> dict:
    return require(students_repository, student_id, "sinh viên")


def ensure_unique(repository, field: str, value: str, label: str, exclude_id: str | None = None) -> None:
    normalized = value.casefold()
    duplicate = next((item for item in repository.list() if item["id"] != exclude_id and item[field].casefold() == normalized), None)
    if duplicate:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"{label} đã tồn tại.")


def ensure_deletable(repository, item_id: str, referenced_by: list[dict], message: str) -> None:
    require(repository, item_id, "bản ghi")
    if any(item_id in item.values() for item in referenced_by):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)


def validate_attendance_relations(student_id: str, class_id: str, course_id: str) -> None:
    student = require_student(student_id)
    require_class(class_id)
    require_course(course_id)
    if student["class_id"] != class_id:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Sinh viên không thuộc lớp học được chọn.")


def ensure_unique_attendance(student_id: str, session_id: str) -> None:
    exists = any(item["student_id"] == student_id and item["session_id"] == session_id for item in attendance_repository.list())
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sinh viên đã được ghi nhận trong buổi học này.")
