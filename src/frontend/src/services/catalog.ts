import { apiRequest, jsonRequest } from './api'

export type ClassStatus = 'Đang hoạt động' | 'Tạm dừng'
export type ApiClass = { id: string; code: string; name: string; faculty: string; cohort: string; status: ClassStatus }
export type CourseStatus = 'Đang hoạt động' | 'Tạm ngưng'
export type ApiCourse = { id: string; code: string; name: string; credits: number; lecturer: string; status: CourseStatus }
export type SessionStatus = 'Đang diễn ra' | 'Đã kết thúc' | 'Đã hủy'
export type ApiSession = { id: string; class_id: string; course_id: string; date: string; start_time: string; end_time: string; status: SessionStatus }
export type SessionCloseResult = { session: ApiSession; absent_count: number }
export const classesApi = { list: () => apiRequest<ApiClass[]>('/api/classes'), create: (value: Omit<ApiClass, 'id'>) => jsonRequest<ApiClass>('/api/classes', 'POST', value), update: (id: string, value: Omit<ApiClass, 'id'>) => jsonRequest<ApiClass>(`/api/classes/${encodeURIComponent(id)}`, 'PUT', value), remove: (id: string) => jsonRequest<void>(`/api/classes/${encodeURIComponent(id)}`, 'DELETE') }
export const coursesApi = { list: () => apiRequest<ApiCourse[]>('/api/courses'), create: (value: Omit<ApiCourse, 'id'>) => jsonRequest<ApiCourse>('/api/courses', 'POST', value), update: (id: string, value: Omit<ApiCourse, 'id'>) => jsonRequest<ApiCourse>(`/api/courses/${encodeURIComponent(id)}`, 'PUT', value), remove: (id: string) => jsonRequest<void>(`/api/courses/${encodeURIComponent(id)}`, 'DELETE') }
export const sessionsApi = { list: () => apiRequest<ApiSession[]>('/api/sessions'), create: (value: Omit<ApiSession, 'id'>) => jsonRequest<ApiSession>('/api/sessions', 'POST', value), update: (id: string, value: Omit<ApiSession, 'id'>) => jsonRequest<ApiSession>(`/api/sessions/${encodeURIComponent(id)}`, 'PUT', value), remove: (id: string) => jsonRequest<void>(`/api/sessions/${encodeURIComponent(id)}`, 'DELETE'), close: (id: string) => jsonRequest<SessionCloseResult>(`/api/sessions/${encodeURIComponent(id)}/close`, 'POST') }
