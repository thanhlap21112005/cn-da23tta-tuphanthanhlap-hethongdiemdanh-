export type DashboardStat = {
  id: string
  label: string
  value: number
  helper: string
  tone: 'blue' | 'violet' | 'amber' | 'cyan' | 'green' | 'orange' | 'red'
}

export type AttendanceMetric = {
  label: string
  value: number
  color: 'green' | 'amber' | 'red'
}

export type RecentAttendanceSession = {
  id: string
  course: string
  className: string
  date: string
  studentCount: number
  present: number
  late: number
  absent: number
  status: 'Hoàn thành' | 'Đang diễn ra'
}

export const dashboardStats: DashboardStat[] = [
  { id: 'students', label: 'Tổng sinh viên', value: 120, helper: 'Đang theo học', tone: 'blue' },
  { id: 'classes', label: 'Tổng lớp học', value: 8, helper: 'Học kỳ I · 2026–2027', tone: 'violet' },
  { id: 'courses', label: 'Môn học', value: 12, helper: 'Đang giảng dạy', tone: 'amber' },
  { id: 'sessions', label: 'Buổi điểm danh hôm nay', value: 5, helper: '03/10/2026', tone: 'cyan' },
  { id: 'present', label: 'Có mặt', value: 98, helper: 'Trong ngày hôm nay', tone: 'green' },
  { id: 'late', label: 'Đi trễ', value: 15, helper: 'Cần theo dõi', tone: 'orange' },
  { id: 'absent', label: 'Vắng', value: 7, helper: 'Trong ngày hôm nay', tone: 'red' },
]

export const attendanceMetrics: AttendanceMetric[] = [
  { label: 'Có mặt', value: 98, color: 'green' },
  { label: 'Đi trễ', value: 15, color: 'amber' },
  { label: 'Vắng', value: 7, color: 'red' },
]

export const recentAttendanceSessions: RecentAttendanceSession[] = [
  {
    id: 'session-001',
    course: 'Lập trình Web',
    className: 'DA23TTA',
    date: '03/10/2026',
    studentCount: 40,
    present: 35,
    late: 3,
    absent: 2,
    status: 'Hoàn thành',
  },
  {
    id: 'session-002',
    course: 'Cơ sở dữ liệu',
    className: 'DA23TTB',
    date: '03/10/2026',
    studentCount: 38,
    present: 34,
    late: 2,
    absent: 2,
    status: 'Hoàn thành',
  },
  {
    id: 'session-003',
    course: 'Lập trình hướng đối tượng',
    className: 'DA23TTC',
    date: '03/10/2026',
    studentCount: 42,
    present: 39,
    late: 1,
    absent: 2,
    status: 'Đang diễn ra',
  },
]
