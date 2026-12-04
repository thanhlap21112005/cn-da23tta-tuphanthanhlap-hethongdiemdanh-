"""Group recognition: one-to-one assignment, fused scoring, tracking and quality gates."""

import numpy as np

from backend.app.main import app
from backend.app.services import face as face_service
from backend.app.services.face_matching import AMBIGUOUS, TAKEN, assign_identities
from backend.app.services.face_tracking import face_tracker
from backend.app.services.recognition_candidates import RecognitionCandidates
from backend.tests.test_face_api import FakeFaceService, _collect, _file, _live_session, _use_fake


def _unit(seed: int) -> np.ndarray:
    vector = np.random.default_rng(seed).normal(size=512).astype(np.float32)
    return vector / np.linalg.norm(vector)


class GroupService:
    """Returns one face per embedding, side by side, each 100 px wide."""

    def __init__(self, embeddings, landmarks=None, size: float = 100.0):
        self.embeddings, self.landmarks, self.size = embeddings, landmarks, size

    def analyse(self, _image):
        faces = [face_service.DetectedFace(bbox=[10.0 + i * 130, 20.0, 10.0 + i * 130 + self.size, 20.0 + self.size], detection_score=.99, embedding=e, landmarks=self.landmarks)
                 for i, e in enumerate(self.embeddings)]
        return face_service.FaceAnalysisResult(faces=faces, processing_time_ms=20.0)


def _student(client, code: str) -> str:
    response = client.post('/api/students', json={'student_code': code, 'full_name': f'Sinh viên {code}', 'class_id': 'class-01', 'email': f'{code.lower()}@mock.local', 'status': 'Đang học', 'consent': True})
    assert response.status_code == 201
    return response.json()['id']


def _enroll(client, student_id: str, embedding: np.ndarray) -> None:
    _use_fake(FakeFaceService(embedding=embedding))
    _collect(client, student_id)
    assert client.post(f'/api/face/registrations/{student_id}/train').json()['status'] == 'TRAINED'


def test_assignment_is_one_to_one_and_rejects_ambiguity():
    scores = np.array([[0.95, 0.40], [0.90, 0.86]])
    decisions = assign_identities(scores, threshold=0.8, margin=0.03)
    assert decisions[0].candidate_index == 0
    # Face 1 resembles student 0 most, but student 0 is clearly face 0.
    assert decisions[1].candidate_index == 1

    ambiguous = assign_identities(np.array([[0.85, 0.84]]), threshold=0.8, margin=0.03)[0]
    assert not ambiguous.matched and ambiguous.reason == AMBIGUOUS

    taken = assign_identities(np.array([[0.95], [0.90]]), threshold=0.8, margin=0.03)[1]
    assert not taken.matched and taken.reason == TAKEN


def test_fused_score_uses_the_nearest_enrollment_poses():
    frontal, left, right = _unit(1), _unit(2), _unit(3)
    rng = np.random.default_rng(0)
    # Enrollment captures several images of each pose, like the real 20-30 image session.
    samples = []
    for pose in (frontal, left, right):
        for _ in range(4):
            noisy = pose + rng.normal(scale=0.02, size=512).astype(np.float32)
            samples.append(noisy / np.linalg.norm(noisy))
    centroid = np.mean(samples, axis=0)
    centroid /= np.linalg.norm(centroid)
    candidates = RecognitionCandidates.from_vectors(['a'], [centroid], {'a': samples})
    score = float(candidates.score(left)[0, 0])
    # The centroid alone gives ~0.58 for a "left" pose; its own nearest samples score ~1.
    assert float(left @ centroid) < 0.65
    assert score > 0.9
    # Without samples the protocol falls back to the centroid.
    assert np.isclose(RecognitionCandidates.from_vectors(['a'], [centroid]).score(left)[0, 0], left @ centroid)


def test_five_students_are_recognized_and_recorded_in_the_same_frames(client):
    face_tracker.clear()
    embeddings = [_unit(100 + i) for i in range(5)]
    try:
        ids = ['student-01', 'student-02'] + [_student(client, f'GROUP-{i}') for i in range(3)]
        for student_id, embedding in zip(ids, embeddings):
            _enroll(client, student_id, embedding)
        session_id = _live_session(client)
        # Present the faces in a different order than enrollment.
        order = [3, 0, 4, 1, 2]
        _use_fake(GroupService([embeddings[i] for i in order]))
        states = []
        for frame in range(3):
            body = client.post('/api/face/recognize/many', data={'session_id': session_id}, files=_file(frame)).json()
            states.append([item['attendance_state'] for item in body['faces']])
        assert states[0] == ['stabilizing'] * 5
        assert states[-1] == ['recorded'] * 5
        assert [item['student_id'] for item in body['faces']] == [ids[i] for i in order]
        recorded = {item['student_id'] for item in client.get('/api/attendance').json() if item['session_id'] == session_id}
        assert recorded == set(ids)
    finally:
        app.dependency_overrides.clear()


def test_an_ambiguous_face_flipping_between_lookalikes_is_never_recorded(client):
    """One face whose per-frame best match alternates between two similar students.

    Every single frame clears the threshold and margin on its own, so frame-by-
    frame counting would eventually record someone.  The track averages the
    frames and requires the same identity consecutively, so nobody is recorded.
    """
    face_tracker.clear()
    first = _unit(7)
    orthogonal = _unit(8) - float(_unit(8) @ first) * first
    orthogonal /= np.linalg.norm(orthogonal)
    lookalike = (0.7 * first + np.sqrt(1 - 0.49) * orthogonal).astype(np.float32)  # cosine 0.7
    try:
        other = _student(client, 'FLIP-02')
        _enroll(client, 'student-01', first)
        _enroll(client, other, lookalike)
        session_id = _live_session(client)
        for frame in range(8):
            _use_fake(GroupService([first if frame % 2 == 0 else lookalike]))
            body = client.post('/api/face/recognize/many', data={'session_id': session_id}, files=_file(frame)).json()
            assert body['faces'][0]['attendance_state'] != 'recorded'
        assert [item for item in client.get('/api/attendance').json() if item['session_id'] == session_id] == []
    finally:
        app.dependency_overrides.clear()


def test_two_people_taking_turns_in_one_spot_are_tracked_separately(client):
    face_tracker.clear()
    first, second = _unit(31), _unit(32)
    try:
        other = _student(client, 'TURN-02')
        _enroll(client, 'student-01', first)
        _enroll(client, other, second)
        session_id = _live_session(client)
        for frame in range(6):
            _use_fake(GroupService([first if frame % 2 == 0 else second]))
            client.post('/api/face/recognize/many', data={'session_id': session_id}, files=_file(frame))
        recorded = {item['student_id'] for item in client.get('/api/attendance').json() if item['session_id'] == session_id}
        assert recorded == {'student-01', other}
    finally:
        app.dependency_overrides.clear()


def test_small_or_turned_faces_are_reported_not_guessed(client):
    face_tracker.clear()
    embedding = _unit(11)
    try:
        _enroll(client, 'student-01', embedding)
        session_id = _live_session(client)
        _use_fake(GroupService([embedding], size=40.0))
        small = client.post('/api/face/recognize/many', data={'session_id': session_id}, files=_file(1)).json()['faces'][0]
        assert not small['recognized'] and 'quá nhỏ' in small['message']

        profile = [[40.0, 50.0], [80.0, 50.0], [100.0, 70.0], [45.0, 90.0], [78.0, 90.0]]  # nose far right of the eyes
        _use_fake(GroupService([embedding], landmarks=profile))
        turned = client.post('/api/face/recognize/many', data={'session_id': session_id}, files=_file(2)).json()['faces'][0]
        assert not turned['recognized'] and 'nghiêng' in turned['message']
    finally:
        app.dependency_overrides.clear()


def test_samples_of_a_superseded_registration_are_not_used(client):
    from backend.app import database
    from backend.app.repositories.faces import active_samples_for_students

    try:
        _enroll(client, 'student-01', _unit(21))
        db = database.SessionLocal()
        try:
            assert len(active_samples_for_students(db, 'buffalo_l', ['student-01'])) == 20
        finally:
            db.close()
        assert client.post('/api/face/registrations/student-01/start', data={'consent': 'true', 'target_count': '20'}).status_code == 200
        db = database.SessionLocal()
        try:
            assert active_samples_for_students(db, 'buffalo_l', ['student-01']) == []
        finally:
            db.close()
    finally:
        app.dependency_overrides.clear()
