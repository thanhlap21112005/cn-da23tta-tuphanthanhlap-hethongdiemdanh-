import { apiRequest, jsonRequest } from './api'

export type StudentStatus = 'Đang học' | 'Tạm nghỉ' | 'Đã nghỉ'
export type FaceWorkflowStatus = 'NOT_REGISTERED' | 'COLLECTED' | 'PROCESSING' | 'TRAINED' | 'FAILED'
export type ApiStudent = { id: string; student_code: string; full_name: string; email: string; class_id: string; phone: string | null; status: StudentStatus; face_registered: boolean; face_status: FaceWorkflowStatus; face_registration_version: number }
export type StudentPayload = Omit<ApiStudent, 'id' | 'face_registered' | 'face_status' | 'face_registration_version'>
export type StudentImportResult = { imported_count: number; students: ApiStudent[] }
export const studentsApi = {
  list: () => apiRequest<ApiStudent[]>('/api/students'),
  create: (payload: StudentPayload, consent: boolean) => jsonRequest<ApiStudent>('/api/students', 'POST', { ...payload, consent }),
  createWithFace: (payload: StudentPayload, file: Blob) => { const form = new FormData(); Object.entries(payload).forEach(([key, value]) => form.append(key, String(value))); form.append('consent', 'true'); form.append('file', file, 'student-face.jpg'); return apiRequest<ApiStudent>('/api/students/with-face', { method: 'POST', body: form }) },
  importCsv: (file: File, consent: boolean) => { const form = new FormData(); form.append('file', file); form.append('consent', String(consent)); return apiRequest<StudentImportResult>('/api/students/import', { method: 'POST', body: form }) },
  update: (id: string, payload: StudentPayload) => jsonRequest<ApiStudent>(`/api/students/${encodeURIComponent(id)}`, 'PUT', payload),
  remove: (id: string) => jsonRequest<void>(`/api/students/${encodeURIComponent(id)}`, 'DELETE'),
}
