import cv2
import numpy as np

from backend.app.main import app
from backend.app.api.routes import face as face_routes
from backend.app.services import face as face_service


def _png_bytes(variant: int = 0) -> bytes:
    image = np.random.default_rng(variant).integers(96, 160, (220, 220, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode('.png', image)
    assert ok
    return encoded.tobytes()


class FakeFaceService:
    def __init__(self, face_count: int = 1, embedding=None):
        self.face_count = face_count
        self.embedding = np.ones(512, dtype=np.float32) if embedding is None else embedding
    def analyse(self, _image):
        face = face_service.DetectedFace(bbox=[10.0, 10.0, 190.0, 190.0], detection_score=.99, embedding=self.embedding)
        return face_service.FaceAnalysisResult(faces=[face] * self.face_count, processing_time_ms=12.5)


class MultiFaceService:
    def __init__(self, embeddings): self.embeddings = embeddings
    def analyse(self, _image):
        faces = [face_service.DetectedFace(bbox=[10.0 + index * 100, 10.0, 90.0 + index * 100, 190.0], detection_score=.99, embedding=embedding) for index, embedding in enumerate(self.embeddings)]
        return face_service.FaceAnalysisResult(faces=faces, processing_time_ms=12.5)


def _use_fake(service): app.dependency_overrides[face_service.get_face_service] = lambda: service
def _file(variant: int = 0): return {'file': (f'face-{variant}.png', _png_bytes(variant), 'image/png')}


def _collect(client, student_id: str = 'student-01'):
    started = client.post(f'/api/face/registrations/{student_id}/start', data={'consent': 'true', 'target_count': '20'})
    assert started.status_code == 200
    for variant in range(20):
        captured = client.post(f'/api/face/registrations/{student_id}/capture', files=_file(variant))
        assert captured.status_code == 200
    assert captured.json()['status'] == 'COLLECTED'


def test_face_endpoints_require_authentication():
    from fastapi.testclient import TestClient
    with TestClient(app) as anonymous:
        assert anonymous.post('/api/face/detect', files=_file()).status_code == 401


def test_registration_requires_consent_and_rejects_invalid_capture(client):
    _use_fake(FakeFaceService(face_count=2))
    try:
        assert client.post('/api/face/registrations/student-01/start', data={'consent': 'false', 'target_count': '20'}).status_code == 422
        assert client.post('/api/face/registrations/student-01/start', data={'consent': 'true', 'target_count': '20'}).status_code == 200
        multiple = client.post('/api/face/registrations/student-01/capture', files=_file())
        assert multiple.status_code == 422
        assert 'một khuôn mặt' in multiple.json()['detail']
    finally: app.dependency_overrides.clear()


def test_new_student_initial_registration_accepts_its_first_capture(client):
    import uuid

    _use_fake(FakeFaceService())
    try:
        suffix = uuid.uuid4().hex[:10]
        student = client.post('/api/students', json={'student_code': f'CAPTURE-{suffix}', 'full_name': 'Sinh viên Thu thập', 'class_id': 'class-01', 'email': f'{suffix}@mock.local', 'status': 'Đang học', 'consent': True})
        assert student.status_code == 201
        student_id = student.json()['id']
        assert client.post(f'/api/face/registrations/{student_id}/start', data={'consent': 'true', 'target_count': '20'}).status_code == 200
        captured = client.post(f'/api/face/registrations/{student_id}/capture', files=_file())
        assert captured.status_code == 200
        assert captured.json()['collected_count'] == 1
    finally: app.dependency_overrides.clear()


def test_collect_train_recognize_and_revoke(client):
    _use_fake(FakeFaceService())
    try:
        _collect(client)
        trained = client.post('/api/face/registrations/student-01/train')
        assert trained.status_code == 200
        assert trained.json()['status'] == 'TRAINED'
        assert trained.json()['embedding_count'] == 20
        student = client.get('/api/students/student-01').json()
        assert student['face_status'] == 'TRAINED'
        assert student['face_registered'] is True

        responses = [client.post('/api/face/recognize', data={'session_id': 'session-01'}, files=_file(44)) for _ in range(3)]
        assert [response.status_code for response in responses] == [200, 200, 200]
        assert responses[-1].json()['attendance_state'] == 'recorded'
        repeated = client.post('/api/face/recognize', data={'session_id': 'session-01'}, files=_file(45))
        assert repeated.json()['attendance_state'] == 'already_attended'
        assert len(client.get('/api/attendance', params={'student_id': 'student-01'}).json()) == 1

        revoked = client.delete('/api/face/student-01')
        assert revoked.status_code == 200
        assert client.get('/api/students/student-01').json()['face_status'] == 'NOT_REGISTERED'
    finally: app.dependency_overrides.clear()


def test_training_failure_does_not_mark_student_trained(client):
    _use_fake(FakeFaceService(face_count=0))
    try:
        started = client.post('/api/face/registrations/student-01/start', data={'consent': 'true', 'target_count': '20'})
        assert started.status_code == 200
        # The backend keeps the state machine intact: invalid images never make
        # the collection eligible for training.
        assert client.post('/api/face/registrations/student-01/capture', files=_file()).status_code == 422
        assert client.post('/api/face/registrations/student-01/train').status_code == 409
        assert client.get('/api/students/student-01').json()['face_status'] == 'NOT_REGISTERED'
    finally: app.dependency_overrides.clear()


def test_recognition_requires_consecutive_matching_frames(client):
    face_routes._stability.clear()
    _use_fake(FakeFaceService())
    try:
        _collect(client)
        assert client.post('/api/face/registrations/student-01/train').status_code == 200
        first = client.post('/api/face/recognize', data={'session_id': 'session-01'}, files=_file(1))
        assert first.json()['attendance_state'] == 'stabilizing'

        # A rejected frame breaks the sequence, so an old match cannot be
        # combined with a later match to create attendance.
        _use_fake(FakeFaceService(embedding=-np.ones(512, dtype=np.float32)))
        rejected = client.post('/api/face/recognize', data={'session_id': 'session-01'}, files=_file(2))
        assert rejected.json()['recognized'] is False

        _use_fake(FakeFaceService())
        after_rejection = client.post('/api/face/recognize', data={'session_id': 'session-01'}, files=_file(3))
        assert after_rejection.json()['stable_frames'] == 1
        assert after_rejection.json()['attendance_state'] == 'stabilizing'
    finally: app.dependency_overrides.clear()


def test_recognize_many_tracks_each_student_and_records_them_once(client):
    face_routes._stability.clear()
    positive, negative = np.ones(512, dtype=np.float32), -np.ones(512, dtype=np.float32)
    try:
        _use_fake(FakeFaceService(embedding=positive))
        _collect(client)
        assert client.post('/api/face/registrations/student-01/train').status_code == 200

        second = client.post('/api/students', json={
            'student_code': 'MULTI-02', 'full_name': 'Sinh viên Hai', 'class_id': 'class-01',
            'email': 'multi-02@mock.local', 'status': 'Đang học', 'consent': True,
        })
        assert second.status_code == 201
        second_id = second.json()['id']
        _use_fake(FakeFaceService(embedding=negative))
        _collect(client, second_id)
        assert client.post(f'/api/face/registrations/{second_id}/train').status_code == 200

        _use_fake(MultiFaceService([positive, negative]))
        responses = [client.post('/api/face/recognize/many', data={'session_id': 'session-01'}, files=_file(index)) for index in range(3)]
        assert [response.status_code for response in responses] == [200, 200, 200]
        body = responses[-1].json()
        assert body['face_count'] == 2
        assert {item['student_id'] for item in body['faces'] if item['recognized']} == {'student-01', second_id}
        assert {item['attendance_state'] for item in body['faces']} == {'recorded'}
        attendance = client.get('/api/attendance').json()
        assert {item['student_id'] for item in attendance if item['session_id'] == 'session-01'} == {'student-01', second_id}
    finally: app.dependency_overrides.clear()


def test_face_rejects_bad_upload(client):
    _use_fake(FakeFaceService())
    try:
        response = client.post('/api/face/detect', files={'file': ('fake.jpg', b'not-an-image', 'image/jpeg')})
        assert response.status_code == 415
    finally: app.dependency_overrides.clear()
