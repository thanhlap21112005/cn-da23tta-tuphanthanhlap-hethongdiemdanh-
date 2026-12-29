"""Versioned collection, embedding processing, and attendance recognition APIs.

Every endpoint that runs InsightFace is a plain ``def``: FastAPI executes it in
its threadpool, so CPU-bound face analysis never blocks the event loop and other
pages keep responding while the camera is scanning.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import hashlib
import threading
import time
from uuid import uuid4

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.security import get_current_user, require_admin_or_lecturer
from ...database import get_db
from ...models import AttendanceModel, FaceEmbeddingSampleModel, FaceImageModel, FaceRegistrationModel, SessionModel, StudentModel, UserModel
from ...repositories import faces as face_repository
from ...schemas.models import FaceBoundingBox, FaceCaptureResponse, FaceDeleteResponse, FaceDetectResponse, FaceDetection, FaceRecognitionMatch, FaceRecognizeManyResponse, FaceRecognizeResponse, FaceRegistrationResponse, FaceStatusResponse
from ...services.face import EMBEDDING_DIMENSION, MODEL_NAME, FaceAnalysisResult, FaceProcessingError, FaceService, get_face_service, normalize_embedding, validate_face_quality, validate_recognition_quality
from ...services.face_collection import capture_quality, image_path, persist_image, pose_instruction
from ...services.face_image import read_uploaded_face_image
from ...services.face_training import extract_embeddings, representative_embedding
from ...services import audit
from ...services.face_matching import AMBIGUOUS, BELOW_THRESHOLD, assign_identities
from ...services.face_tracking import face_tracker
from ...services.recognition_candidates import get_recognition_candidates, invalidate_recognition_candidates

router = APIRouter(prefix="/face", tags=["Face"], dependencies=[Depends(get_current_user)])

LIVE_SESSION_STATUS = "Đang diễn ra"
FACE_METHOD = "Nhận diện khuôn mặt"

# (user_id, session_id, student_id) -> (consecutive frames, last seen monotonic time)
_stability: dict[tuple[str, str, str], tuple[int, float]] = {}
_stability_lock = threading.Lock()
# Registrations being trained by this process.  A PROCESSING registration that
# is not in this set was interrupted (e.g. the server stopped) and may be retried.
_training_active: set[str] = set()
_training_lock = threading.Lock()


def _reset_stability(user_id: str, session_id: str) -> None:
    """Forget a sequence when a frame cannot be verified as the same face."""
    with _stability_lock:
        for key in [key for key in _stability if key[:2] == (user_id, session_id)]:
            _stability.pop(key, None)


def _next_stable_frame(user_id: str, session_id: str, student_id: str) -> int:
    """Count recent matching frames independently for every detected student."""
    key = (user_id, session_id, student_id)
    window = settings.recognition_stability_window_seconds
    with _stability_lock:
        now = time.monotonic()
        # Drop sequences nobody has continued recently so the map cannot grow forever.
        for stale in [item for item, (_, seen) in _stability.items() if now - seen > window]:
            del _stability[stale]
        previous = _stability.get(key)
        stable = previous[0] + 1 if previous else 1
        _stability[key] = (stable, now)
        return stable


def _require_live_session(db: Session, session_id: str) -> SessionModel:
    """Attendance may only be created for a session that is running today."""
    session = db.get(SessionModel, session_id)
    if not session:
        raise HTTPException(422, "Buổi học không hợp lệ.")
    if session.status != LIVE_SESSION_STATUS:
        raise HTTPException(409, f"Buổi học đang ở trạng thái '{session.status}'. Chỉ điểm danh khi buổi học Đang diễn ra.")
    if session.date != date.today():
        raise HTTPException(409, "Chỉ điểm danh cho buổi học diễn ra trong hôm nay.")
    return session


def _attendance_status(session: SessionModel, now: datetime) -> str:
    started_at = datetime.combine(session.date, session.start_time)
    return "Đi trễ" if now > started_at + timedelta(minutes=settings.attendance_late_after_minutes) else "Có mặt"


def _record_attendance(db: Session, student_id: str, session: SessionModel) -> str | None:
    """Store one attendance row; return its status, or None if one already exists.

    The unique constraint is the final arbiter: a concurrent scan from another
    tab or lecturer that wins the race is reported as already attended.
    """
    session_id = session.id
    exists = db.scalar(select(AttendanceModel.id).where(AttendanceModel.student_id == student_id, AttendanceModel.session_id == session_id))
    if exists:
        return None
    now = datetime.now()
    status = _attendance_status(session, now)
    db.add(AttendanceModel(id=str(uuid4()), student_id=student_id, session_id=session_id, attendance_time=now.time().replace(microsecond=0), status=status, method=FACE_METHOD))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None
    return status


def _recorded_message(status: str) -> str:
    return f"Đã điểm danh ({status}) sau các frame ổn định (chế độ thử nghiệm)."


def _as_detection_response(result: FaceAnalysisResult) -> FaceDetectResponse:
    return FaceDetectResponse(face_count=len(result.faces), faces=[FaceDetection(bounding_box=FaceBoundingBox(x1=f.bbox[0], y1=f.bbox[1], x2=f.bbox[2], y2=f.bbox[3]), detection_score=f.detection_score, embedding_dimension=EMBEDDING_DIMENSION) for f in result.faces], processing_time_ms=result.processing_time_ms)


def _one(result: FaceAnalysisResult, validator=validate_face_quality):
    if not result.faces: raise HTTPException(422, "Ảnh không có khuôn mặt.")
    if len(result.faces) != 1: raise HTTPException(422, "Ảnh phải có đúng một khuôn mặt.")
    try: validator(result.faces[0])
    except FaceProcessingError as exc: raise HTTPException(422, str(exc)) from exc
    return result.faces[0]


def _response(reg: FaceRegistrationModel, student: StudentModel, brightness: float | None = None, sharpness: float | None = None, yaw: float | None = None):
    data = dict(id=reg.id, student_id=student.id, student_code=student.student_code, status=reg.status, version=reg.version, target_count=reg.target_count, collected_count=reg.collected_count, valid_count=reg.valid_count, embedding_count=reg.embedding_count, embedding_dimension=reg.embedding_dimension, processing_time_ms=reg.processing_time_ms, failure_reason=reg.failure_reason, next_instruction=pose_instruction(reg.collected_count) if reg.status == "NOT_REGISTERED" else None)
    return FaceCaptureResponse(**data, brightness=brightness, sharpness=sharpness, yaw=yaw) if brightness is not None and sharpness is not None else FaceRegistrationResponse(**data)


@router.get("/status", response_model=FaceStatusResponse)
def get_face_status():
    return FaceStatusResponse(integration="insightface", insightface_integrated=True, image_processing_enabled=True, embedding_storage_enabled=True, model_name=MODEL_NAME, execution_provider="CPUExecutionProvider", embedding_dimension=EMBEDDING_DIMENSION, biometric_endpoints_enabled=True, recognition_mode="experimental" if settings.recognition_threshold is not None else "disabled", message="Phải hoàn tất Thu thập → Học trước khi nhận diện. Chưa có chống giả mạo và ngưỡng chưa kiểm định, chỉ dùng thử nghiệm có giám sát.")


@router.post("/detect", response_model=FaceDetectResponse, dependencies=[Depends(require_admin_or_lecturer)])
def detect_face(file: UploadFile = File(...), service: FaceService = Depends(get_face_service)):
    image = read_uploaded_face_image(file)
    try: return _as_detection_response(service.analyse(image))
    except FaceProcessingError as exc: raise HTTPException(422, str(exc)) from exc


@router.get("/registrations/{student_id}", response_model=FaceRegistrationResponse, dependencies=[Depends(require_admin_or_lecturer)])
def registration_status(student_id: str, db: Session = Depends(get_db)):
    student = db.get(StudentModel, student_id)
    if not student: raise HTTPException(404, "Không tìm thấy sinh viên.")
    registration = face_repository.get_latest_registration(db, student_id)
    if registration: return _response(registration, student)
    return FaceRegistrationResponse(id="", student_id=student.id, student_code=student.student_code, status=student.face_status, version=student.face_registration_version, target_count=settings.face_collection_target, collected_count=0, valid_count=0, embedding_count=0)


@router.post("/registrations/{student_id}/start", response_model=FaceRegistrationResponse, dependencies=[Depends(require_admin_or_lecturer)])
def start_registration(student_id: str, consent: bool = Form(...), target_count: int = Form(settings.face_collection_target), db: Session = Depends(get_db), current_user: UserModel = Depends(require_admin_or_lecturer)):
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
    if latest and latest.status in {"COLLECTED", "PROCESSING"}:
        raise HTTPException(409, "Sinh viên đang có phiên đăng ký chưa hoàn tất. Hãy bấm xử lý khuôn mặt hoặc xóa dữ liệu khuôn mặt để làm lại.")
    # New photos always invalidate the old active representative to prevent
    # recognition with an embedding belonging to a different version.
    face_repository.revoke_active_face_templates(db, student.id)
    version = student.face_registration_version + 1
    registration = FaceRegistrationModel(id=str(uuid4()), student_id=student.id, version=version, status="NOT_REGISTERED", target_count=target_count, consent_at=datetime.utcnow())
    student.face_registration_version, student.face_registered, student.face_status = version, False, "NOT_REGISTERED"
    db.add(registration)
    audit.record(db, current_user, "Bắt đầu đăng ký khuôn mặt", "Khuôn mặt", student.id, f"{student.student_code}: phiên bản {version}, {target_count} ảnh; đã xác nhận đồng ý.")
    db.commit(); invalidate_recognition_candidates()
    return _response(registration, student)


@router.post("/registrations/{student_id}/capture", response_model=FaceCaptureResponse, dependencies=[Depends(require_admin_or_lecturer)])
def capture_registration_image(student_id: str, file: UploadFile = File(...), db: Session = Depends(get_db), service: FaceService = Depends(get_face_service)):
    student, registration = db.get(StudentModel, student_id), face_repository.get_latest_registration(db, student_id)
    if not student or not registration: raise HTTPException(409, "Hãy bắt đầu phiên đăng ký khuôn mặt trước.")
    if registration.status != "NOT_REGISTERED": raise HTTPException(409, "Phiên này đã đủ ảnh hoặc đang được xử lý; không thể thêm ảnh.")
    image = read_uploaded_face_image(file)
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
    except OSError as exc: raise HTTPException(500, "Không thể lưu ảnh khuôn mặt trên máy chủ.") from exc
    db.add(FaceImageModel(id=str(uuid4()), registration_id=registration.id, student_id=student.id, file_path=relative, sha256=digest, brightness=brightness, sharpness=sharpness, yaw=yaw))
    registration.collected_count += 1
    if registration.collected_count >= registration.target_count: registration.status, student.face_status = "COLLECTED", "COLLECTED"
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Ảnh quá giống ảnh đã thu thập; hãy đổi góc mặt rồi chụp lại.") from exc
    return _response(registration, student, brightness, sharpness, yaw)


@router.post("/registrations/{student_id}/train", response_model=FaceRegistrationResponse, dependencies=[Depends(require_admin_or_lecturer)])
def train_registration(student_id: str, db: Session = Depends(get_db), service: FaceService = Depends(get_face_service), current_user: UserModel = Depends(require_admin_or_lecturer)):
    student, registration = db.get(StudentModel, student_id), face_repository.get_latest_registration(db, student_id)
    if not student or not registration: raise HTTPException(409, "Chưa có dữ liệu khuôn mặt để học.")
    registration_id = registration.id
    with _training_lock:
        if registration_id in _training_active:
            raise HTTPException(409, "Dữ liệu khuôn mặt của sinh viên này đang được xử lý; hãy chờ hoàn tất.")
        # PROCESSING without an active job here means an earlier run was
        # interrupted (server stopped), so it is safe to process it again.
        if registration.status not in {"COLLECTED", "FAILED", "PROCESSING"}:
            raise HTTPException(409, "Chỉ có thể học khi đã thu thập đủ ảnh hoặc học lại từ trạng thái FAILED.")
        _training_active.add(registration_id)
    try:
        images = face_repository.list_registration_images(db, registration_id)
        if len(images) < registration.target_count: raise HTTPException(409, "Chưa thu thập đủ số ảnh đã cấu hình.")
        registration.status, registration.failure_reason, student.face_status = "PROCESSING", None, "PROCESSING"; db.commit()
        try:
            embeddings, valid_count, elapsed = extract_embeddings([item.file_path for item in images], service)
            registration.valid_count, registration.embedding_count, registration.processing_time_ms = valid_count, len(embeddings), elapsed
            registration.embedding_dimension = EMBEDDING_DIMENSION if embeddings else None
            if len(embeddings) < settings.face_training_min_samples: raise FaceProcessingError(f"Chỉ có {len(embeddings)} embedding nhất quán; cần ít nhất {settings.face_training_min_samples}.")
            face_repository.delete_registration_embeddings(db, registration_id)
            for index, embedding in embeddings: db.add(FaceEmbeddingSampleModel(id=str(uuid4()), registration_id=registration_id, student_id=student.id, image_id=images[index].id, embedding=embedding.astype(float).tolist(), model_name=MODEL_NAME))
            representative = representative_embedding([embedding for _, embedding in embeddings])
            # Exactly one active template per student.
            face_repository.revoke_active_face_templates(db, student.id)
            face_repository.create_face_template(db, student_id=student.id, embedding=representative.astype(float).tolist(), model_name=MODEL_NAME)
            registration.status, student.face_status, student.face_registered = "TRAINED", "TRAINED", True
            audit.record(db, current_user, "Xử lý dữ liệu khuôn mặt", "Khuôn mặt", student.id, f"{student.student_code}: phiên bản {registration.version}, {len(embeddings)}/{len(images)} mẫu hợp lệ.")
            db.commit(); invalidate_recognition_candidates()
        except Exception as exc:
            db.rollback()
            registration, student = face_repository.get_registration(db, registration_id), db.get(StudentModel, student_id)
            if registration is None or student is None:
                raise HTTPException(404, "Sinh viên hoặc phiên đăng ký đã bị xóa trong lúc xử lý.") from exc
            registration.status, student.face_status, student.face_registered = "FAILED", "FAILED", False
            registration.failure_reason = str(exc)[:500] if isinstance(exc, FaceProcessingError) else "Không thể xử lý dữ liệu khuôn mặt."
            db.commit()
        return _response(registration, student)
    finally:
        with _training_lock:
            _training_active.discard(registration_id)


@router.post("/recognize", response_model=FaceRecognizeResponse, dependencies=[Depends(require_admin_or_lecturer)])
def recognize_face(file: UploadFile = File(...), session_id: str | None = Form(None), db: Session = Depends(get_db), service: FaceService = Depends(get_face_service), current_user: UserModel = Depends(get_current_user)):
    session = _require_live_session(db, session_id) if session_id else None
    image = read_uploaded_face_image(file)
    try:
        result = service.analyse(image)
        query = normalize_embedding(_one(result, validate_recognition_quality).embedding)
    except FaceProcessingError as exc: raise HTTPException(422, str(exc)) from exc
    candidates = get_recognition_candidates(db, session.class_id if session else None)
    if not candidates.student_ids:
        if session:
            _reset_stability(current_user.id, session.id)
        return FaceRecognizeResponse(recognized=False, recognition_state="unknown", processing_time_ms=result.processing_time_ms, message="Không có sinh viên TRAINED phù hợp trong phạm vi điểm danh.", attendance_state="unknown")
    scores = candidates.score(query)[0]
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
    recorded = _record_attendance(db, student_id, session)
    if recorded is None: return FaceRecognizeResponse(**common, message="Sinh viên đã được điểm danh trong buổi học này.", attendance_state="already_attended")
    return FaceRecognizeResponse(**common, message=_recorded_message(recorded), attendance_state="recorded")


def _match_box(face) -> FaceBoundingBox:
    return FaceBoundingBox(x1=face.bbox[0], y1=face.bbox[1], x2=face.bbox[2], y2=face.bbox[3])


def _unknown_match(face, message: str, score: float | None = None) -> FaceRecognitionMatch:
    return FaceRecognitionMatch(
        bounding_box=_match_box(face), recognized=False, recognition_state="unknown",
        similarity_score=score, message=message, attendance_state="unknown",
    )


@router.post("/recognize/many", response_model=FaceRecognizeManyResponse, dependencies=[Depends(require_admin_or_lecturer)])
def recognize_many_faces(
    file: UploadFile = File(...),
    session_id: str = Form(...),
    db: Session = Depends(get_db),
    service: FaceService = Depends(get_face_service),
    current_user: UserModel = Depends(get_current_user),
):
    """Recognize every face in one frame and persist each stable attendee.

    1. Faces that are too small, unclear or turned away are reported, not guessed.
    2. Each remaining face is linked to a track across frames; the track's
       averaged embedding is scored against every TRAINED student of the class.
    3. Students are assigned one-to-one within the frame (best scores first,
       with a margin against the next available student).
    4. A track must name the same student for several consecutive frames before
       attendance is written.
    """
    session = _require_live_session(db, session_id)
    image = read_uploaded_face_image(file)
    try:
        analysis = service.analyse(image)
    except FaceProcessingError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not analysis.faces:
        return FaceRecognizeManyResponse(face_count=0, faces=[], processing_time_ms=analysis.processing_time_ms, message="Chưa phát hiện khuôn mặt trong khung hình.")

    scan_key = (current_user.id, session.id)
    candidates = get_recognition_candidates(db, session.class_id)
    if not candidates.student_ids:
        _reset_stability(current_user.id, session.id)
        face_tracker.clear(scan_key)
        faces = [_unknown_match(face, "Không có sinh viên TRAINED phù hợp trong phạm vi điểm danh.") for face in analysis.faces]
        return FaceRecognizeManyResponse(face_count=len(faces), faces=faces, processing_time_ms=analysis.processing_time_ms, message="Không có mẫu khuôn mặt sẵn sàng để đối chiếu.")

    matches: list[FaceRecognitionMatch | None] = [None] * len(analysis.faces)
    usable: list[tuple[int, object, np.ndarray]] = []
    for index, face in enumerate(analysis.faces):
        try:
            validate_recognition_quality(face)
            usable.append((index, face, normalize_embedding(face.embedding)))
        except FaceProcessingError as exc:
            matches[index] = _unknown_match(face, str(exc))

    if usable:
        tracks = face_tracker.observe(scan_key, [(face.bbox, embedding) for _, face, embedding in usable])
        scores = candidates.score(np.stack([track.aggregate() for track in tracks]))
        if settings.recognition_threshold is None:
            for (index, face, _), track, row in zip(usable, tracks, scores):
                face_tracker.commit(track, None)
                matches[index] = FaceRecognitionMatch(
                    bounding_box=_match_box(face), recognized=False, recognition_state="unverified", similarity_score=float(row.max()),
                    message="Chưa có ngưỡng cosine đã kiểm định; không xác nhận danh tính hoặc điểm danh.", attendance_state="not_requested",
                )
        else:
            decisions = assign_identities(scores, settings.recognition_threshold, settings.recognition_min_margin)
            for (index, face, _), track, decision in zip(usable, tracks, decisions):
                if not decision.matched:
                    face_tracker.commit(track, None)
                    reason = decision.reason
                    if reason == BELOW_THRESHOLD:
                        reason = "Chưa tìm thấy sinh viên phù hợp (không đạt ngưỡng)."
                    elif reason == AMBIGUOUS:
                        reason = "Kết quả không đủ phân biệt với sinh viên khác; hãy nhìn thẳng vào camera."
                    matches[index] = _unknown_match(face, reason, decision.score)
                    continue
                candidate = decision.candidate_index
                student_id = candidates.student_ids[candidate]
                stable = face_tracker.commit(track, student_id)
                common = dict(
                    bounding_box=_match_box(face), recognized=True, recognition_state="experimental",
                    student_id=student_id, student_code=candidates.student_codes[candidate], full_name=candidates.full_names[candidate],
                    similarity_score=decision.score, stable_frames=min(stable, settings.recognition_stable_frames), required_stable_frames=settings.recognition_stable_frames,
                )
                if stable < settings.recognition_stable_frames:
                    matches[index] = FaceRecognitionMatch(**common, message="Đã nhận diện thử nghiệm, đang chờ ổn định qua nhiều frame.", attendance_state="stabilizing")
                    continue
                recorded = _record_attendance(db, student_id, session)
                if recorded is None:
                    matches[index] = FaceRecognitionMatch(**common, message="Sinh viên đã được điểm danh trong buổi học này.", attendance_state="already_attended")
                else:
                    matches[index] = FaceRecognitionMatch(**common, message=_recorded_message(recorded), attendance_state="recorded")
    resolved = [match for match in matches if match is not None]
    recognized = sum(1 for match in resolved if match.recognized)
    return FaceRecognizeManyResponse(
        face_count=len(resolved), faces=resolved, processing_time_ms=analysis.processing_time_ms,
        message=f"Phát hiện {len(resolved)} khuôn mặt, nhận diện {recognized}.",
    )


@router.delete("/{student_id}", response_model=FaceDeleteResponse, dependencies=[Depends(require_admin_or_lecturer)])
def revoke_face(student_id: str, db: Session = Depends(get_db), current_user: UserModel = Depends(require_admin_or_lecturer)):
    student = db.get(StudentModel, student_id)
    if not student: raise HTTPException(404, "Không tìm thấy sinh viên.")
    registrations = db.query(FaceRegistrationModel).filter_by(student_id=student_id).all()
    with _training_lock:
        if any(registration.id in _training_active for registration in registrations):
            raise HTTPException(409, "Dữ liệu khuôn mặt đang được xử lý; hãy chờ hoàn tất rồi xóa.")
    paths = [image.file_path for registration in registrations for image in face_repository.list_registration_images(db, registration.id)]
    face_repository.revoke_active_face_templates(db, student_id)
    for registration in registrations:
        db.execute(delete(FaceEmbeddingSampleModel).where(FaceEmbeddingSampleModel.registration_id == registration.id)); db.execute(delete(FaceImageModel).where(FaceImageModel.registration_id == registration.id)); db.delete(registration)
    student.face_registered, student.face_status = False, "NOT_REGISTERED"
    audit.record(db, current_user, "Thu hồi dữ liệu khuôn mặt", "Khuôn mặt", student.id, f"{student.student_code}: xóa {len(paths)} ảnh, mẫu embedding và mẫu đại diện.")
    db.commit(); invalidate_recognition_candidates()
    for relative in paths:
        try: image_path(relative).unlink(missing_ok=True)
        except (OSError, FaceProcessingError): pass
    return FaceDeleteResponse(status="revoked", student_id=student_id, message="Đã xóa ảnh, embedding mẫu và thu hồi dữ liệu khuôn mặt đang dùng.")
