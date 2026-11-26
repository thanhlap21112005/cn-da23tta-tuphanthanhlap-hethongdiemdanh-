import { apiRequest, jsonRequest } from './api'

export type AttendanceStatus = 'Có mặt' | 'Đi trễ' | 'Vắng'
export type ApiAttendance = { id: string; session_id: string; student_id: string; class_id: string; course_id: string; date: string; attendance_time: string | null; status: AttendanceStatus; method: 'Nhận diện khuôn mặt' | 'Ghi nhận thủ công' }
export type AttendancePayload = Omit<ApiAttendance, 'id'>
export const attendanceApi = { list: () => apiRequest<ApiAttendance[]>('/api/attendance'), create: (payload: AttendancePayload) => jsonRequest<ApiAttendance>('/api/attendance', 'POST', payload) }
