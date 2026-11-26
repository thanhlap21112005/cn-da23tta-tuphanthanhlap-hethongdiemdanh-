export type CourseStatus = 'Đang hoạt động' | 'Tạm ngưng'

export type Course = {
  id: string
  code: string
  name: string
  credits: number
  lecturer: string
  status: CourseStatus
}

export const initialCourses: Course[] = [
  { id: 'course-01', code: 'IT401', name: 'Lập trình Web', credits: 3, lecturer: 'TS. Nguyễn Văn An', status: 'Đang hoạt động' },
  { id: 'course-02', code: 'IT302', name: 'Cơ sở dữ liệu', credits: 3, lecturer: 'ThS. Trần Thị Bình', status: 'Đang hoạt động' },
  { id: 'course-03', code: 'IT201', name: 'Lập trình hướng đối tượng', credits: 3, lecturer: 'ThS. Lê Văn Cường', status: 'Đang hoạt động' },
  { id: 'course-04', code: 'IT305', name: 'Mạng máy tính', credits: 3, lecturer: 'TS. Phạm Minh Đức', status: 'Đang hoạt động' },
  { id: 'course-05', code: 'IT410', name: 'Trí tuệ nhân tạo', credits: 3, lecturer: 'TS. Nguyễn Văn An', status: 'Tạm ngưng' },
  { id: 'course-06', code: 'IT215', name: 'Cấu trúc dữ liệu và giải thuật', credits: 4, lecturer: 'ThS. Hoàng Thu Giang', status: 'Đang hoạt động' },
]
