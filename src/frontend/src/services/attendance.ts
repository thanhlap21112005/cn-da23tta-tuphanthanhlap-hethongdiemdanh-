import { apiRequest, jsonRequest } from './api'

export type AttendanceStatus = 'Có mặt' | 'Đi trễ' | 'Vắng'
export type AttendanceMethod = 'Nhận diện khuôn mặt' | 'Ghi nhận thủ công' | 'Kết thúc buổi học'
export type ApiAttendance = { id: string; session_id: string; student_id: string; class_id: string; course_id: string; date: string; attendance_time: string | null; status: AttendanceStatus; method: AttendanceMethod }
export type AttendancePayload = Omit<ApiAttendance, 'id'>
export type AttendanceCorrection = { status: AttendanceStatus; attendance_time: string | null; reason: string }
export const attendanceApi = {
  list: () => apiRequest<ApiAttendance[]>('/api/attendance'),
  create: (payload: AttendancePayload) => jsonRequest<ApiAttendance>('/api/attendance', 'POST', payload),
  update: (id: string, payload: AttendanceCorrection) => jsonRequest<ApiAttendance>(`/api/attendance/${encodeURIComponent(id)}`, 'PUT', payload),
  remove: (id: string, reason: string) => jsonRequest<void>(`/api/attendance/${encodeURIComponent(id)}?reason=${encodeURIComponent(reason)}`, 'DELETE'),
}

export type AuditLog = { id: string; user_id: string | null; username: string; action: string; entity: string; entity_id: string | null; detail: string | null; created_at: string }
export const auditApi = { list: (limit = 200) => apiRequest<AuditLog[]>(`/api/audit-logs?limit=${limit}`) }
