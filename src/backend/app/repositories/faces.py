"""The sole database access layer for biometric templates."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from ..models import FaceEmbeddingSampleModel, FaceImageModel, FaceModel, FaceRegistrationModel, StudentModel


def get_active_face_for_student(db: Session, student_id: str) -> FaceModel | None:
    return db.scalar(
        select(FaceModel)
        .where(FaceModel.student_id == student_id, FaceModel.revoked_at.is_(None), FaceModel.embedding.is_not(None))
        .order_by(FaceModel.created_at.desc())
    )


def list_active_faces_for_model(db: Session, model_name: str) -> list[FaceModel]:
    return list(db.scalars(select(FaceModel).options(joinedload(FaceModel.student)).where(FaceModel.model_name == model_name, FaceModel.revoked_at.is_(None), FaceModel.embedding.is_not(None))))


def get_latest_registration(db: Session, student_id: str) -> FaceRegistrationModel | None:
    return db.scalar(select(FaceRegistrationModel).where(FaceRegistrationModel.student_id == student_id).order_by(FaceRegistrationModel.version.desc()))


def get_registration(db: Session, registration_id: str) -> FaceRegistrationModel | None:
    return db.get(FaceRegistrationModel, registration_id)


def list_registration_images(db: Session, registration_id: str) -> list[FaceImageModel]:
    return list(db.scalars(select(FaceImageModel).where(FaceImageModel.registration_id == registration_id).order_by(FaceImageModel.created_at)))


def registration_has_hash(db: Session, registration_id: str, digest: str) -> bool:
    return db.scalar(select(FaceImageModel.id).where(FaceImageModel.registration_id == registration_id, FaceImageModel.sha256 == digest)) is not None


def trained_faces_for_class(db: Session, model_name: str, class_id: str) -> list[FaceModel]:
    return list(db.scalars(select(FaceModel).options(joinedload(FaceModel.student)).join(StudentModel).where(
        FaceModel.model_name == model_name, FaceModel.revoked_at.is_(None), FaceModel.embedding.is_not(None),
        StudentModel.class_id == class_id, StudentModel.face_status == "TRAINED", StudentModel.face_registered == True)))  # noqa: E712


def delete_registration_embeddings(db: Session, registration_id: str) -> None:
    db.execute(delete(FaceEmbeddingSampleModel).where(FaceEmbeddingSampleModel.registration_id == registration_id))


def create_face_template(db: Session, *, student_id: str, embedding: list[float], model_name: str) -> FaceModel:
    template = FaceModel(id=str(uuid4()), student_id=student_id, embedding=embedding, model_name=model_name, consent_at=datetime.utcnow())
    db.add(template)
    return template


def revoke_active_face_templates(db: Session, student_id: str) -> int:
    templates = list(db.scalars(select(FaceModel).where(FaceModel.student_id == student_id, FaceModel.revoked_at.is_(None))))
    revoked_at = datetime.utcnow()
    for template in templates:
        # Erase the biometric vector while retaining minimal consent/revocation audit metadata.
        template.embedding = None
        template.revoked_at = revoked_at
    return len(templates)


def active_samples_for_students(db: Session, model_name: str, student_ids: list[str]) -> list[tuple[str, list[float]]]:
    """Per-image embeddings of each student's current, TRAINED registration.

    Samples of an older version (a re-registration in progress, or revoked)
    are excluded because only the registration whose version equals the
    student's current version can be TRAINED and active.
    """
    rows: list[tuple[str, list[float]]] = []
    # Chunked to respect SQL Server's 2100-parameter limit.
    for start in range(0, len(student_ids), 1000):
        chunk = student_ids[start:start + 1000]
        rows.extend(db.execute(
            select(FaceEmbeddingSampleModel.student_id, FaceEmbeddingSampleModel.embedding)
            .join(FaceRegistrationModel, FaceRegistrationModel.id == FaceEmbeddingSampleModel.registration_id)
            .join(StudentModel, StudentModel.id == FaceEmbeddingSampleModel.student_id)
            .where(
                FaceEmbeddingSampleModel.model_name == model_name,
                FaceEmbeddingSampleModel.student_id.in_(chunk),
                FaceRegistrationModel.status == "TRAINED",
                FaceRegistrationModel.version == StudentModel.face_registration_version,
            )
        ).tuples())
    return rows
