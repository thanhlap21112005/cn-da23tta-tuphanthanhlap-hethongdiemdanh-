export type ClassStatus = 'Đang hoạt động' | 'Tạm dừng'

export type ClassRecord = {
  id: string
  code: string
  name: string
  faculty: string
  cohort: string
  studentCount: number
  status: ClassStatus
}

export const initialClasses: ClassRecord[] = [
  { id: 'class-01', code: 'DA23TTA', name: 'Đại học CNTT A', faculty: 'Công nghệ thông tin', cohort: '2023–2027', studentCount: 40, status: 'Đang hoạt động' },
  { id: 'class-02', code: 'DA23TTB', name: 'Đại học CNTT B', faculty: 'Công nghệ thông tin', cohort: '2023–2027', studentCount: 38, status: 'Đang hoạt động' },
  { id: 'class-03', code: 'DA23TTC', name: 'Đại học CNTT C', faculty: 'Công nghệ thông tin', cohort: '2023–2027', studentCount: 42, status: 'Đang hoạt động' },
  { id: 'class-04', code: 'DA23TTD', name: 'Đại học CNTT D', faculty: 'Công nghệ thông tin', cohort: '2023–2027', studentCount: 39, status: 'Tạm dừng' },
]
