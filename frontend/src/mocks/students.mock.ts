export type StudentStatus = 'Đang học' | 'Tạm nghỉ' | 'Đã nghỉ'
export type FaceStatus = 'Đã đăng ký' | 'Chưa đăng ký'

export type Student = {
  id: string
  studentCode: string
  fullName: string
  dateOfBirth: string
  gender: 'Nam' | 'Nữ' | 'Khác'
  email: string
  phone: string
  classCode: string
  status: StudentStatus
  faceStatus: FaceStatus
  faceRegistered?: boolean
}

export const initialStudents: Student[] = [
  { id: 'sv-01', studentCode: '23T102001', fullName: 'Nguyễn Minh Anh', dateOfBirth: '2005-02-14', gender: 'Nữ', email: 'anh.nm@sv.edu.vn', phone: '0901234567', classCode: 'DA23TTA', status: 'Đang học', faceStatus: 'Đã đăng ký' },
  { id: 'sv-02', studentCode: '23T102002', fullName: 'Trần Quốc Bảo', dateOfBirth: '2005-08-22', gender: 'Nam', email: 'bao.tq@sv.edu.vn', phone: '0902234567', classCode: 'DA23TTA', status: 'Đang học', faceStatus: 'Đã đăng ký' },
  { id: 'sv-03', studentCode: '23T102003', fullName: 'Lê Thu Hà', dateOfBirth: '2005-11-03', gender: 'Nữ', email: 'ha.lt@sv.edu.vn', phone: '0903234567', classCode: 'DA23TTB', status: 'Đang học', faceStatus: 'Chưa đăng ký' },
  { id: 'sv-04', studentCode: '23T102004', fullName: 'Phạm Gia Huy', dateOfBirth: '2005-05-10', gender: 'Nam', email: 'huy.pg@sv.edu.vn', phone: '0904234567', classCode: 'DA23TTB', status: 'Đang học', faceStatus: 'Đã đăng ký' },
  { id: 'sv-05', studentCode: '23T102005', fullName: 'Võ Khánh Linh', dateOfBirth: '2005-07-19', gender: 'Nữ', email: 'linh.vk@sv.edu.vn', phone: '0905234567', classCode: 'DA23TTC', status: 'Tạm nghỉ', faceStatus: 'Chưa đăng ký' },
  { id: 'sv-06', studentCode: '23T102006', fullName: 'Đặng Hoàng Nam', dateOfBirth: '2005-01-26', gender: 'Nam', email: 'nam.dh@sv.edu.vn', phone: '0906234567', classCode: 'DA23TTC', status: 'Đang học', faceStatus: 'Đã đăng ký' },
  { id: 'sv-07', studentCode: '23T102007', fullName: 'Bùi Ngọc Phương', dateOfBirth: '2005-09-08', gender: 'Nữ', email: 'phuong.bn@sv.edu.vn', phone: '0907234567', classCode: 'DA23TTD', status: 'Đang học', faceStatus: 'Đã đăng ký' },
  { id: 'sv-08', studentCode: '23T102008', fullName: 'Hoàng Đức Thịnh', dateOfBirth: '2005-04-12', gender: 'Nam', email: 'thinh.hd@sv.edu.vn', phone: '0908234567', classCode: 'DA23TTD', status: 'Đã nghỉ', faceStatus: 'Chưa đăng ký' },
  { id: 'sv-09', studentCode: '23T102009', fullName: 'Đỗ Mỹ Duyên', dateOfBirth: '2005-12-01', gender: 'Nữ', email: 'duyen.dm@sv.edu.vn', phone: '0909234567', classCode: 'DA23TTA', status: 'Đang học', faceStatus: 'Đã đăng ký' },
  { id: 'sv-10', studentCode: '23T102010', fullName: 'Lý Thành Công', dateOfBirth: '2005-03-17', gender: 'Nam', email: 'cong.lt@sv.edu.vn', phone: '0910234567', classCode: 'DA23TTB', status: 'Đang học', faceStatus: 'Chưa đăng ký' },
]
