import { attendanceApi, ApiAttendance } from './attendance'
import { classesApi, coursesApi, sessionsApi, ApiClass, ApiCourse, ApiSession } from './catalog'
import { studentsApi, ApiStudent } from './students'

export type LiveData = { students: ApiStudent[]; classes: ApiClass[]; courses: ApiCourse[]; sessions: ApiSession[]; attendance: ApiAttendance[] }
export async function loadLiveData(): Promise<LiveData> {
  const [students, classes, courses, sessions, attendance] = await Promise.all([studentsApi.list(), classesApi.list(), coursesApi.list(), sessionsApi.list(), attendanceApi.list()])
  return { students, classes, courses, sessions, attendance }
}

export type AttendanceFilter = { classId: string; courseId: string; sessionId: string; from: string; to: string }
export const emptyFilter: AttendanceFilter = { classId: '', courseId: '', sessionId: '', from: '', to: '' }

export function filterAttendance(records: ApiAttendance[], filter: AttendanceFilter) {
  return records.filter((item) => (!filter.classId || item.class_id === filter.classId) && (!filter.courseId || item.course_id === filter.courseId) && (!filter.sessionId || item.session_id === filter.sessionId) && (!filter.from || item.date >= filter.from) && (!filter.to || item.date <= filter.to))
}

/** Sessions that match the class/course part of a filter, newest first. */
export function sessionsFor(sessions: ApiSession[], filter: Pick<AttendanceFilter, 'classId' | 'courseId'>) {
  return sessions.filter((item) => (!filter.classId || item.class_id === filter.classId) && (!filter.courseId || item.course_id === filter.courseId))
}
