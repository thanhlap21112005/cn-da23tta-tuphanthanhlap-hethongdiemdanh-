import { initialCourses } from './courses.mock'
import { initialStudents } from './students.mock'

export type AttendanceStatus = 'Có mặt' | 'Đi trễ' | 'Vắng'
export type AttendanceSession = { id: string; classCode: string; courseId: string; date: string; startTime: string }
export type AttendanceRecord = { id: string; sessionId: string; studentId: string; time: string; status: AttendanceStatus; method: 'Nhận diện khuôn mặt' | 'Ghi nhận thủ công' }
export type AttendanceHistoryItem = AttendanceRecord & { classCode: string; courseId: string; courseCode: string; courseName: string; date: string; startTime: string; studentCode: string; fullName: string }

export const attendanceSessions: AttendanceSession[] = [
  { id: 'session-01', classCode: 'DA23TTA', courseId: 'course-01', date: '2026-10-09', startTime: '08:00' },
  { id: 'session-02', classCode: 'DA23TTB', courseId: 'course-02', date: '2026-09-15', startTime: '13:00' },
  { id: 'session-03', classCode: 'DA23TTC', courseId: 'course-03', date: '2026-09-21', startTime: '08:00' },
  { id: 'session-04', classCode: 'DA23TTD', courseId: 'course-04', date: '2026-09-25', startTime: '09:30' },
  { id: 'session-05', classCode: 'DA23TTA', courseId: 'course-06', date: '2026-10-02', startTime: '13:00' },
]

export const attendanceRecords: AttendanceRecord[] = [
  { id: 'record-01', sessionId: 'session-01', studentId: 'sv-01', time: '08:01:16', status: 'Có mặt', method: 'Nhận diện khuôn mặt' },
  { id: 'record-02', sessionId: 'session-01', studentId: 'sv-02', time: '08:13:42', status: 'Đi trễ', method: 'Nhận diện khuôn mặt' },
  { id: 'record-03', sessionId: 'session-01', studentId: 'sv-09', time: '--:--:--', status: 'Vắng', method: 'Ghi nhận thủ công' },
  { id: 'record-04', sessionId: 'session-02', studentId: 'sv-03', time: '13:02:08', status: 'Có mặt', method: 'Nhận diện khuôn mặt' },
  { id: 'record-05', sessionId: 'session-02', studentId: 'sv-04', time: '13:04:31', status: 'Có mặt', method: 'Nhận diện khuôn mặt' },
  { id: 'record-06', sessionId: 'session-02', studentId: 'sv-10', time: '--:--:--', status: 'Vắng', method: 'Ghi nhận thủ công' },
  { id: 'record-07', sessionId: 'session-03', studentId: 'sv-05', time: '08:14:07', status: 'Đi trễ', method: 'Nhận diện khuôn mặt' },
  { id: 'record-08', sessionId: 'session-03', studentId: 'sv-06', time: '08:00:52', status: 'Có mặt', method: 'Nhận diện khuôn mặt' },
  { id: 'record-09', sessionId: 'session-04', studentId: 'sv-07', time: '09:32:17', status: 'Có mặt', method: 'Nhận diện khuôn mặt' },
  { id: 'record-10', sessionId: 'session-04', studentId: 'sv-08', time: '--:--:--', status: 'Vắng', method: 'Ghi nhận thủ công' },
  { id: 'record-11', sessionId: 'session-05', studentId: 'sv-01', time: '13:03:04', status: 'Có mặt', method: 'Nhận diện khuôn mặt' },
  { id: 'record-12', sessionId: 'session-05', studentId: 'sv-02', time: '13:05:20', status: 'Có mặt', method: 'Nhận diện khuôn mặt' },
  { id: 'record-13', sessionId: 'session-05', studentId: 'sv-09', time: '13:12:36', status: 'Đi trễ', method: 'Nhận diện khuôn mặt' },
]

export type AttendanceFilters = { query?: string; classCode?: string; courseId?: string; fromDate?: string; toDate?: string; status?: AttendanceStatus | '' }

export function getAttendanceHistory(): AttendanceHistoryItem[] {
  return attendanceRecords.map((record) => {
    const session = attendanceSessions.find((item) => item.id === record.sessionId)!
    const student = initialStudents.find((item) => item.id === record.studentId)!
    const course = initialCourses.find((item) => item.id === session.courseId)!
    return { ...record, classCode: session.classCode, courseId: course.id, courseCode: course.code, courseName: course.name, date: session.date, startTime: session.startTime, studentCode: student.studentCode, fullName: student.fullName }
  })
}

export function filterAttendanceHistory(items: AttendanceHistoryItem[], filters: AttendanceFilters): AttendanceHistoryItem[] {
  const query = filters.query?.trim().toLocaleLowerCase('vi') ?? ''
  return items.filter((item) => (!query || item.studentCode.toLowerCase().includes(query) || item.fullName.toLocaleLowerCase('vi').includes(query)) && (!filters.classCode || item.classCode === filters.classCode) && (!filters.courseId || item.courseId === filters.courseId) && (!filters.status || item.status === filters.status) && (!filters.fromDate || item.date >= filters.fromDate) && (!filters.toDate || item.date <= filters.toDate))
}

export type AttendanceSummary = { sessionCount: number; total: number; present: number; late: number; absent: number; participationRate: number }

export function summarizeAttendance(items: AttendanceHistoryItem[]): AttendanceSummary {
  const present = items.filter((item) => item.status === 'Có mặt').length
  const late = items.filter((item) => item.status === 'Đi trễ').length
  const absent = items.filter((item) => item.status === 'Vắng').length
  return { sessionCount: new Set(items.map((item) => item.sessionId)).size, total: items.length, present, late, absent, participationRate: items.length ? Math.round(((present + late) / items.length) * 1000) / 10 : 0 }
}

export function groupAttendance(items: AttendanceHistoryItem[], field: 'classCode' | 'courseName') {
  return Object.entries(items.reduce<Record<string, AttendanceHistoryItem[]>>((groups, item) => { (groups[item[field]] ??= []).push(item); return groups }, {})).map(([label, records]) => ({ label, ...summarizeAttendance(records) }))
}
