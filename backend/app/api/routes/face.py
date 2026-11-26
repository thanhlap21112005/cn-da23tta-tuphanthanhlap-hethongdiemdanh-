"""Versioned collection, embedding processing, and attendance recognition APIs."""
from __future__ import annotations
from datetime import datetime
import hashlib
import time
from uuid import uuid4
import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import delete
from sqlalchemy.orm import Session
from ...core.config import settings
from ...core.security import get_current_user, require_admin_or_lecturer
from ...database import get_db
from ...models import AttendanceModel, FaceEmbeddingSampleModel, FaceImageModel, FaceRegistrationModel, SessionModel, StudentModel, UserModel
from ...repositories import faces as face_repository
from ...schemas.models import FaceBoundingBox, FaceCaptureResponse, FaceDeleteResponse, FaceDetectResponse, FaceDetection, FaceRecognitionMatch, FaceRecognizeManyResponse, FaceRecognizeResponse, FaceRegistrationResponse, FaceStatusResponse
from ...services.face import EMBEDDING_DIMENSION, MODEL_NAME, FaceAnalysisResult, FaceProcessingError, FaceService, get_face_service, normalize_embedding, validate_face_quality
from ...services.face_collection import capture_quality, image_path, persist_image, pose_instruction
from ...services.face_image import decode_uploaded_face_image
from ...services.face_training import extract_embeddings, representative_embedding
from ...services.recognition_candidates import get_recognition_candidates, invalidate_recognition_candidates

router = APIRouter(prefix="/face", tags=["Face"], dependencies=[Depends(get_current_user)])
_stability: dict[tuple[str, str, str], tuple[int, float]] = {}


def _reset_stability(user_id: str, session_id: str) -> None:
    """Forget a sequence when a frame cannot be verified as the same face."""
    for key in [key for key in _stability if key[:2] == (user_id, session_id)]:
        _stability.pop(key, None)


def _next_stable_frame(user_id: str, session_id: str, student_id: str) -> int:
    """Count recent matching frames independently for every detected student."""
    key = (user_id, session_id, student_id)
    now = time.monotonic()
    previous = _stability.get(key)
    stable = (
        previous[0] + 1
        if previous
        and now - previous[1] <= settings.recognition_stability_window_seconds
        else 1
    )
    _stability[key] = (stable, now)
    return stable

def _as_detection_response(result: FaceAnalysisResult) -> FaceDetectResponse:
    return FaceDetectResponse(face_count=len(result.faces), faces=[FaceDetection(bounding_box=FaceBoundingBox(x1=f.bbox[0], y1=f.bbox[1], x2=f.bbox[2], y2=f.bbox[3]), detection_score=f.detection_score, embedding_dimension=EMBEDDING_DIMENSION) for f in result.faces], processing_time_ms=result.processing_time_ms)

def _one(result: FaceAnalysisResult):
    if not result.faces: raise HTTPException(422, "Ảnh không có khuôn mặt.")
    if len(result.faces) != 1: raise HTTPException(422, "Ảnh phải có đúng một khuôn mặt.")
    try: validate_face_quality(result.faces[0])
    except FaceProcessingError as exc: raise HTTPException(422, str(exc)) from exc
    return result.faces[0]

def _response(reg: FaceRegistrationModel, student: StudentModel, brightness: float | None = None, sharpness: float | None = None, yaw: float | None = None):
    data = dict(id=reg.id, student_id=student.id, student_code=student.student_code, status=reg.status, version=reg.version, target_count=reg.target_count, collected_count=reg.collected_count, valid_count=reg.valid_count, embedding_count=reg.embedding_count, embedding_dimension=reg.embedding_dimension, processing_time_ms=reg.processing_time_ms, failure_reason=reg.failure_reason, next_instruction=pose_instruction(reg.collected_count) if reg.status == "NOT_REGISTERED" else None)
    return FaceCaptureResponse(**data, brightness=brightness, sharpness=sharpness, yaw=yaw) if brightness is not None and sharpness is not None else FaceRegistrationResponse(**data)

@router.get("/status", response_model=FaceStatusResponse)
def get_face_status():
    return FaceStatusResponse(integration="insightface", insightface_integrated=True, image_processing_enabled=True, embedding_storage_enabled=True, model_name=MODEL_NAME, execution_provider="CPUExecutionProvider", embedding_dimension=EMBEDDING_DIMENSION, biometric_endpoints_enabled=True, recognition_mode="experimental" if settings.recognition_threshold is not None else "disabled", message="Phải hoàn tất Thu thập → Học trước khi nhận diện. Chưa có chống giả mạo và ngưỡng chưa kiểm định, chỉ dùng thử nghiệm có giám sát.")

@router.post("/detect", response_model=FaceDetectResponse, dependencies=[Depends(require_admin_or_lecturer)])
async def detect_face(file: UploadFile = File(...), service: FaceService = Depends(get_face_service)):
    try: return _as_detection_response(service.analyse(await decode_uploaded_face_image(file)))
    except FaceProcessingError as exc: raise HTTPException(422, str(exc)) from exc

@router.get("/registrations/{student_id}", response_model=FaceRegistrationResponse, dependencies=[Depends(require_admin_or_lecturer)])
def registration_status(student_id: str, db: Session = Depends(get_db)):
    student = db.get(StudentModel, student_id)
    if not student: raise HTTPException(404, "Không tìm thấy sinh viên.")
    registration = face_repository.get_latest_registration(db, student_id)
    if registration: return _response(registration, student)
    return FaceRegistrationResponse(id="", student_id=student.id, student_code=student.student_code, status=student.face_status, version=student.face_registration_version, target_count=settings.face_collection_target, collected_count=0, valid_count=0, embedding_count=0)

@router.post("/registrations/{student_id}/start", response_model=FaceRegistrationResponse, dependencies=[Depends(require_admin_or_lecturer)])
def start_registration(student_id: str, consent: bool = Form(...), target_count: int = Form(settings.face_collection_target), db: Session = Depends(get_db)):
    if not consent: raise HTTPException(422, "Cần xác nhận sự đồng ý hợp lệ trước khi thu thập khuôn mặt.")
    if not 20 <= target_count <= 30: raise HTTPException(422, "Số ảnh cần thu thập phải trong khoảng 20 đến 30.")
    student = db.get(StudentModel, student_id)
    if not student: raise HTTPException(404, "Không tìm thấy sinh viên.")
    latest = face_repository.get_latest_registration(db, student_id)
    # A student created from the management page already owns an empty v1
    # registration. Activate that record instead of treating it as a blocked
    # unfinished session, so the first capture can be saved immediately.
    if latest and latest.status == "NOT_REGISTERED":
        if latest.collected_count == 0:
            latest.target_count, latest.consent_at = target_count, datetime.utcnow()
            db.commit()
        return _response(latest, student)
    if latest and latest.status in {"COLLECTED", "PROCESSING"}: raise HTTPException(409, "Sinh viên đang có phiên đăng ký chưa hoàn tất. Hãy tiếp tục hoặc hủy phiên đó.")
    # New photos always invalidate the old active representative to prevent
    # recognition with an embedding belonging to a different version.
    face_repository.revoke_active_face_templates(db, student.id)
    version = student.face_registration_version + 1
    registration = FaceRegistrationModel(id=str(uuid4()), student_id=student.id, version=version, status="NOT_REGISTERED", target_count=target_count, consent_at=datetime.utcnow())
    student.face_registration_version, student.face_registered, student.face_status = version, False, "NOT_REGISTERED"
    db.add(registration); db.commit(); invalidate_recognition_candidates()
    return _response(registration, student)

@router.post("/registrations/{student_id}/capture", response_model=FaceCaptureResponse, dependencies=[Depends(require_admin_or_lecturer)])
async def capture_registration_image(student_id: str, file: UploadFile = File(...), db: Session = Depends(get_db), service: FaceService = Depends(get_face_service)):
    student, registration = db.get(StudentModel, student_id), face_repository.get_latest_registration(db, student_id)
    if not student or not registration: raise HTTPException(409, "Hãy bắt đầu phiên đăng ký khuôn mặt trước.")
    if registration.status != "NOT_REGISTERED": raise HTTPException(409, "Phiên này đã đủ ảnh hoặc đang được xử lý; không thể thêm ảnh.")
    image = await decode_uploaded_face_image(file)
    try:
        face = _one(service.analyse(image)); brightness, sharpness, yaw = capture_quality(image, face)
        ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 92])
        if not ok: raise FaceProcessingError("Không thể mã hóa ảnh thu thập.")
        encoded_bytes = encoded.tobytes()
        digest = hashlib.sha256(encoded_bytes).hexdigest()
        if face_repository.registration_has_hash(db, registration.id, digest):
            raise HTTPException(409, "Ảnh quá giống ảnh đã thu thập; hãy đổi góc mặt rồi chụp lại.")
        relative, digest = persist_image(encoded_bytes, student.student_code, registration.version)
    except FaceProcessingError as exc: raise HTTPException(422, str(exc)) from exc
    db.add(FaceImageModel(id=str(uuid4()), registration_id=registration.id, student_id=student.id, file_path=relative, sha256=digest, brightness=brightness, sharpness=sharpness, yaw=yaw))
    registration.collected_count += 1
    if registration.collected_count >= registration.target_count: registration.status, student.face_status = "COLLECTED", "COLLECTED"
    db.commit()
    return _response(registration, student, brightness, sharpness, yaw)

@router.post("/registrations/{student_id}/train", response_model=FaceRegistrationResponse, dependencies=[Depends(require_admin_or_lecturer)])
def train_registration(student_id: str, db: Session = Depends(get_db), service: FaceService = Depends(get_face_service)):
    student, registration = db.get(StudentModel, student_id), face_repository.get_latest_registration(db, student_id)
    if not student or not registration: raise HTTPException(409, "Chưa có dữ liệu khuôn mặt để học.")
    if registration.status not in {"COLLECTED", "FAILED"}: raise HTTPException(409, "Chỉ có thể học khi đã thu thập đủ ảnh hoặc học lại từ trạng thái FAILED.")
    images = face_repository.list_registration_images(db, registration.id)
    if len(images) < registration.target_count: raise HTTPException(409, "Chưa thu thập đủ số ảnh đã cấu hình.")
    registration.status, registration.failure_reason, student.face_status = "PROCESSING", None, "PROCESSING"; db.commit()
    try:
        embeddings, valid_count, elapsed = extract_embeddings([item.file_path for item in images], service)
        registration.valid_count, registration.embedding_count, registration.processing_time_ms = valid_count, len(embeddings), elapsed
        registration.embedding_dimension = EMBEDDING_DIMENSION if embeddings else None
        if len(embeddings) < settings.face_training_min_samples: raise FaceProcessingError(f"Chỉ có {len(embeddings)} embedding nhất quán; cần ít nhất {settings.face_training_min_samples}.")
        face_repository.delete_registration_embeddings(db, registration.id)
        for index, embedding in embeddings: db.add(FaceEmbeddingSampleModel(id=str(uuid4()), registration_id=registration.id, student_id=student.id, image_id=images[index].id, embedding=embedding.astype(float).tolist(), model_name=MODEL_NAME))
        representative = representative_embedding([embedding for _, embedding in embeddings])
        face_repository.create_face_template(db, student_id=student.id, embedding=representative.astype(float).tolist(), model_name=MODEL_NAME)
        registration.status, student.face_status, student.face_registered = "TRAINED", "TRAINED", True; db.commit(); invalidate_recognition_candidates()
    except Exception as exc:
        db.rollback(); registration, student = face_repository.get_registration(db, registration.id), db.get(StudentModel, student_id)
        assert registration is not None and student is not None
        registration.status, student.face_status, student.face_registered = "FAILED", "FAILED", False
        registration.failure_reason = str(exc)[:500] if isinstance(exc, FaceProcessingError) else "Không thể xử lý dữ liệu khuôn mặt."
        db.commit()
    return _response(registration, student)

@router.post("/recognize", response_model=FaceRecognizeResponse, dependencies=[Depends(require_admin_or_lecturer)])
async def recognize_face(file: UploadFile = File(...), session_id: str | None = Form(None), db: Session = Depends(get_db), service: FaceService = Depends(get_face_service), current_user: UserModel = Depends(get_current_user)):
    image = await decode_uploaded_face_image(file)
    try:
        result = service.analyse(image)
        query = normalize_embedding(_one(result).embedding)
    except FaceProcessingError as exc: raise HTTPException(422, str(exc)) from exc
    session = db.get(SessionModel, session_id) if session_id else None
    if session_id and not session: raise HTTPException(422, "Buổi học không hợp lệ.")
    candidates = get_recognition_candidates(db, session.class_id if session else None)
    if not candidates.student_ids:
        if session:
            _reset_stability(current_user.id, session.id)
        return FaceRecognizeResponse(recognized=False, recognition_state="unknown", processing_time_ms=result.processing_time_ms, message="Không có sinh viên TRAINED phù hợp trong phạm vi điểm danh.", attendance_state="unknown")
    scores = candidates.embeddings @ query
    best_index = int(np.argmax(scores))
    score = float(scores[best_index])
    second = float(np.partition(scores, -2)[-2]) if scores.size > 1 else None
    if settings.recognition_threshold is None:
        if session:
            _reset_stability(current_user.id, session.id)
        return FaceRecognizeResponse(recognized=False, recognition_state="unverified", similarity_score=score, processing_time_ms=result.processing_time_ms, message="Chưa có ngưỡng cosine đã kiểm định; không xác nhận danh tính hoặc điểm danh.")
    if score < settings.recognition_threshold or (second is not None and score - second < settings.recognition_min_margin):
        if session:
            _reset_stability(current_user.id, session.id)
        return FaceRecognizeResponse(recognized=False, recognition_state="unknown", similarity_score=score, processing_time_ms=result.processing_time_ms, message="Kết quả không đạt ngưỡng thử nghiệm hoặc không đủ phân biệt với ứng viên khác.", attendance_state="unknown")
    student_id = candidates.student_ids[best_index]
    if not session: return FaceRecognizeResponse(recognized=True, recognition_state="experimental", student_id=student_id, student_code=candidates.student_codes[best_index], full_name=candidates.full_names[best_index], similarity_score=score, processing_time_ms=result.processing_time_ms, message="Kết quả thử nghiệm; cần gắn với buổi học để kiểm tra ổn định và ghi nhận.")
    stable = _next_stable_frame(current_user.id, session.id, student_id)
    common = dict(recognized=True, recognition_state="experimental", student_id=student_id, student_code=candidates.student_codes[best_index], full_name=candidates.full_names[best_index], similarity_score=score, processing_time_ms=result.processing_time_ms, stable_frames=stable, required_stable_frames=settings.recognition_stable_frames)
    if stable < settings.recognition_stable_frames: return FaceRecognizeResponse(**common, message="Đã nhận diện thử nghiệm, đang chờ ổn định qua nhiều frame.", attendance_state="stabilizing")
    if db.query(AttendanceModel).filter_by(student_id=student_id, session_id=session.id).first(): return FaceRecognizeResponse(**common, message="Sinh viên đã được điểm danh trong buổi học này.", attendance_state="already_attended")
    db.add(AttendanceModel(id=str(uuid4()), student_id=student_id, session_id=session.id, attendance_time=datetime.now().time().replace(microsecond=0), status="Có mặt", method="Nhận diện khuôn mặt")); db.commit()
    return FaceRecognizeResponse(**common, message="Đã điểm danh sau các frame ổn định (chế độ thử nghiệm).", attendance_state="recorded")

def _match_box(face) -> FaceBoundingBox:
    return FaceBoundingBox(x1=face.bbox[0], y1=face.bbox[1], x2=face.bbox[2], y2=face.bbox[3])


def _unknown_match(face, message: str, score: float | None = None) -> FaceRecognitionMatch:
    return FaceRecognitionMatch(
        bounding_box=_match_box(face), recognized=False, recognition_state="unknown",
        similarity_score=score, message=message, attendance_state="unknown",
    )


@router.post("/recognize/many", response_model=FaceRecognizeManyResponse, dependencies=[Depends(require_admin_or_lecturer)])
async def recognize_many_faces(
    file: UploadFile = File(...),
    session_id: str = Form(...),
    db: Session = Depends(get_db),
    service: FaceService = Depends(get_face_service),
    current_user: UserModel = Depends(get_current_user),
):
    """Recognize every valid face in one frame and persist each stable attendee.

    A person is counted at most once per frame. Stability is held per student,
    allowing several people to become stable during the same continuous scan.
    """
    image = await decode_uploaded_face_image(file)
    try:
        analysis = service.analyse(image)
    except FaceProcessingError as exc:
        raise HTTPException(422, str(exc)) from exc
    session = db.get(SessionModel, session_id)
    if not session:
        raise HTTPException(422, "Buổi học không hợp lệ.")
    if not analysis.faces:
        return FaceRecognizeManyResponse(face_count=0, faces=[], processing_time_ms=analysis.processing_time_ms, message="Chưa phát hiện khuôn mặt trong khung hình.")

    candidates = get_recognition_candidates(db, session.class_id)
    if not candidates.student_ids:
        _reset_stability(current_user.id, session.id)
        faces = [_unknown_match(face, "Không có sinh viên TRAINED phù hợp trong phạm vi điểm danh.") for face in analysis.faces]
        return FaceRecognizeManyResponse(face_count=len(faces), faces=faces, processing_time_ms=analysis.processing_time_ms, message="Không có mẫu khuôn mặt sẵn sàng để đối chiếu.")

    matches: list[FaceRecognitionMatch | None] = [None] * len(analysis.faces)
    qualified: dict[str, tuple[int, float, int]] = {}
    for index, face in enumerate(analysis.faces):
        try:
            validate_face_quality(face)
            query = normalize_embedding(face.embedding)
        except FaceProcessingError as exc:
            matches[index] = _unknown_match(face, str(exc))
            continue
        scores = candidates.embeddings @ query
        best_index = int(np.argmax(scores))
        score = float(scores[best_index])
        second = float(np.partition(scores, -2)[-2]) if scores.size > 1 else None
        if settings.recognition_threshold is None:
            matches[index] = FaceRecognitionMatch(
                bounding_box=_match_box(face), recognized=False, recognition_state="unverified", similarity_score=score,
                message="Chưa có ngưỡng cosine đã kiểm định; không xác nhận danh tính hoặc điểm danh.", attendance_state="not_requested",
            )
            continue
        if score < settings.recognition_threshold or (second is not None and score - second < settings.recognition_min_margin):
            matches[index] = _unknown_match(face, "Kết quả không đạt ngưỡng thử nghiệm hoặc không đủ phân biệt với ứng viên khác.", score)
            continue
        student_id = candidates.student_ids[best_index]
        previous = qualified.get(student_id)
        if previous is None or score > previous[1]:
            if previous is not None:
                matches[previous[0]] = _unknown_match(analysis.faces[previous[0]], "Khuôn mặt trùng với kết quả tốt hơn trong cùng khung hình.", previous[1])
            qualified[student_id] = (index, score, best_index)
        else:
            matches[index] = _unknown_match(face, "Khuôn mặt trùng với kết quả tốt hơn trong cùng khung hình.", score)

    has_new_attendance = False
    for student_id, (index, score, candidate_index) in qualified.items():
        stable = _next_stable_frame(current_user.id, session.id, student_id)
        common = dict(
            bounding_box=_match_box(analysis.faces[index]), recognized=True, recognition_state="experimental",
            student_id=student_id, student_code=candidates.student_codes[candidate_index], full_name=candidates.full_names[candidate_index],
            similarity_score=score, stable_frames=stable, required_stable_frames=settings.recognition_stable_frames,
        )
        if stable < settings.recognition_stable_frames:
            matches[index] = FaceRecognitionMatch(**common, message="Đã nhận diện thử nghiệm, đang chờ ổn định qua nhiều frame.", attendance_state="stabilizing")
        elif db.query(AttendanceModel).filter_by(student_id=student_id, session_id=session.id).first():
            matches[index] = FaceRecognitionMatch(**common, message="Sinh viên đã được điểm danh trong buổi học này.", attendance_state="already_attended")
        else:
            db.add(AttendanceModel(id=str(uuid4()), student_id=student_id, session_id=session.id, attendance_time=datetime.now().time().replace(microsecond=0), status="Có mặt", method="Nhận diện khuôn mặt"))
            has_new_attendance = True
            matches[index] = FaceRecognitionMatch(**common, message="Đã điểm danh sau các frame ổn định (chế độ thử nghiệm).", attendance_state="recorded")
    if has_new_attendance:
        db.commit()
    resolved = [match for match in matches if match is not None]
    return FaceRecognizeManyResponse(
        face_count=len(resolved), faces=resolved, processing_time_ms=analysis.processing_time_ms,
        message="Đã quét tất cả khuôn mặt trong khung hình.",
    )


@router.delete("/{student_id}", response_model=FaceDeleteResponse, dependencies=[Depends(require_admin_or_lecturer)])
def revoke_face(student_id: str, db: Session = Depends(get_db)):
    student = db.get(StudentModel, student_id)
    if not student: raise HTTPException(404, "Không tìm thấy sinh viên.")
    registrations = db.query(FaceRegistrationModel).filter_by(student_id=student_id).all()
    paths = [image.file_path for registration in registrations for image in face_repository.list_registration_images(db, registration.id)]
    face_repository.revoke_active_face_templates(db, student_id)
    for registration in registrations:
        db.execute(delete(FaceEmbeddingSampleModel).where(FaceEmbeddingSampleModel.registration_id == registration.id)); db.execute(delete(FaceImageModel).where(FaceImageModel.registration_id == registration.id)); db.delete(registration)
    student.face_registered, student.face_status = False, "NOT_REGISTERED"; db.commit(); invalidate_recognition_candidates()
    for relative in paths:
        try: image_path(relative).unlink(missing_ok=True)
        except OSError: pass
    return FaceDeleteResponse(status="revoked", student_id=student_id, message="Đã xóa ảnh, embedding mẫu và thu hồi dữ liệu khuôn mặt đang dùng.")
