import { apiRequest } from './api'

export type FaceStatus = { integration: 'insightface'; insightface_integrated: boolean; image_processing_enabled: boolean; embedding_storage_enabled: boolean; model_name: string; execution_provider: string; embedding_dimension: number; biometric_endpoints_enabled: boolean; recognition_mode: 'disabled' | 'experimental'; message: string }
export type FaceDetection = { bounding_box: { x1: number; y1: number; x2: number; y2: number }; detection_score: number; embedding_dimension: 512 }
export type FaceDetectResponse = { face_count: number; faces: FaceDetection[]; processing_time_ms: number }
export type FaceWorkflowStatus = 'NOT_REGISTERED' | 'COLLECTED' | 'PROCESSING' | 'TRAINED' | 'FAILED'
export const faceWorkflowStatusLabel: Record<FaceWorkflowStatus, string> = {
  NOT_REGISTERED: 'Chưa đăng ký',
  COLLECTED: 'Đã thu thập ảnh',
  PROCESSING: 'Đang xử lý dữ liệu',
  TRAINED: 'Sẵn sàng nhận diện',
  FAILED: 'Xử lý thất bại',
}
export type FaceRegistration = { id: string; student_id: string; student_code: string; status: FaceWorkflowStatus; version: number; target_count: number; collected_count: number; valid_count: number; embedding_count: number; embedding_dimension?: number | null; processing_time_ms?: number | null; failure_reason?: string | null; next_instruction?: string | null }
export type FaceCaptureResponse = FaceRegistration & { brightness: number; sharpness: number; yaw?: number | null }
export type FaceRecognizeResponse = { recognized: boolean; recognition_state: 'unverified' | 'experimental' | 'unknown'; student_id?: string | null; student_code?: string | null; full_name?: string | null; similarity_score?: number | null; processing_time_ms: number; message: string; attendance_state: 'not_requested' | 'stabilizing' | 'recorded' | 'already_attended' | 'unknown'; stable_frames: number; required_stable_frames: number }
export type FaceRecognitionMatch = Omit<FaceRecognizeResponse, 'processing_time_ms'> & { bounding_box: { x1: number; y1: number; x2: number; y2: number } }
export type FaceRecognizeManyResponse = { face_count: number; faces: FaceRecognitionMatch[]; processing_time_ms: number; message: string }

// Face analysis can wait for the model to finish loading on a fresh backend,
// and training analyses every collected image, so both need longer timeouts.
const FACE_TIMEOUT_MS = 60_000
const TRAIN_TIMEOUT_MS = 300_000

function imageForm(file: Blob, name = 'camera-frame.jpg') { const form = new FormData(); form.append('file', file, name); return form }

export const faceApi = {
  status: () => apiRequest<FaceStatus>('/api/face/status'),
  detect: (file: Blob) => apiRequest<FaceDetectResponse>('/api/face/detect', { method: 'POST', body: imageForm(file), timeoutMs: FACE_TIMEOUT_MS }),
  registration: (studentId: string) => apiRequest<FaceRegistration>(`/api/face/registrations/${encodeURIComponent(studentId)}`),
  startRegistration: (studentId: string, targetCount: number) => { const form = new FormData(); form.append('consent', 'true'); form.append('target_count', String(targetCount)); return apiRequest<FaceRegistration>(`/api/face/registrations/${encodeURIComponent(studentId)}/start`, { method: 'POST', body: form }) },
  capture: (studentId: string, file: Blob) => apiRequest<FaceCaptureResponse>(`/api/face/registrations/${encodeURIComponent(studentId)}/capture`, { method: 'POST', body: imageForm(file, 'registration-frame.jpg'), timeoutMs: FACE_TIMEOUT_MS }),
  train: (studentId: string) => apiRequest<FaceRegistration>(`/api/face/registrations/${encodeURIComponent(studentId)}/train`, { method: 'POST', timeoutMs: TRAIN_TIMEOUT_MS }),
  recognize: (file: Blob, sessionId: string) => { const form = imageForm(file); form.append('session_id', sessionId); return apiRequest<FaceRecognizeResponse>('/api/face/recognize', { method: 'POST', body: form, timeoutMs: FACE_TIMEOUT_MS }) },
  recognizeMany: (file: Blob, sessionId: string) => { const form = imageForm(file); form.append('session_id', sessionId); return apiRequest<FaceRecognizeManyResponse>('/api/face/recognize/many', { method: 'POST', body: form, timeoutMs: FACE_TIMEOUT_MS }) },
  revoke: (studentId: string) => apiRequest<void>(`/api/face/${encodeURIComponent(studentId)}`, { method: 'DELETE' }),
}
