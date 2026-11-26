import { attendanceApi, ApiAttendance } from './attendance'
import { classesApi, coursesApi, ApiClass, ApiCourse } from './catalog'
import { studentsApi, ApiStudent } from './students'

export type LiveData = { students: ApiStudent[]; classes: ApiClass[]; courses: ApiCourse[]; attendance: ApiAttendance[] }
export async function loadLiveData(): Promise<LiveData> {
  const [students, classes, courses, attendance] = await Promise.all([studentsApi.list(), classesApi.list(), coursesApi.list(), attendanceApi.list()])
  return { students, classes, courses, attendance }
}
