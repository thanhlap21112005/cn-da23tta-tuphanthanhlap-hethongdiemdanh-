import { Navigate, Route, Routes } from 'react-router-dom'
import { PagePlaceholder } from '../components/common/PagePlaceholder'
import { AppLayout } from '../layouts/AppLayout'
import { DashboardPage } from '../pages/DashboardPage'
import { LoginPage } from '../pages/LoginPage'
import { ProtectedRoute } from './ProtectedRoute'
import { StudentsPage } from '../pages/StudentsPage'
import { ClassesPage } from '../pages/ClassesPage'
import { CoursesPage } from '../pages/CoursesPage'
import { FaceRegistrationPage } from '../pages/FaceRegistrationPage'
import { AttendancePage } from '../pages/AttendancePage'
import { AttendanceHistoryPage } from '../pages/AttendanceHistoryPage'
import { ReportsPage } from '../pages/ReportsPage'
import { SettingsPage } from '../pages/SettingsPage'

const pageDescriptions: Record<string, string> = {
  '/dashboard': 'Tổng hợp tình hình điểm danh, lớp học và hoạt động gần đây.',
  '/students': 'Quản lý thông tin sinh viên và trạng thái đăng ký khuôn mặt.',
  '/classes': 'Quản lý danh sách lớp học, khóa học và số lượng sinh viên.',
  '/courses': 'Quản lý môn học, số tín chỉ và phân công giảng viên.',
  '/face-registration': 'Đăng ký khuôn mặt từ camera cho sinh viên đã chọn.',
  '/attendance': 'Khu vực điểm danh với dữ liệu nhận diện mô phỏng.',
  '/attendance-history': 'Tra cứu các bản ghi điểm danh theo thời gian và trạng thái.',
  '/reports': 'Tổng hợp tỷ lệ chuyên cần và các báo cáo điểm danh.',
  '/settings': 'Cấu hình tài khoản và các tuỳ chọn điểm danh ở mức giao diện.',
}

function PlaceholderRoute({ path, title }: { path: string; title: string }) {
  return <PagePlaceholder title={title} description={pageDescriptions[path]} />
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/students" element={<StudentsPage />} />
        <Route path="/classes" element={<ClassesPage />} />
        <Route path="/courses" element={<CoursesPage />} />
        <Route path="/face-registration" element={<FaceRegistrationPage />} />
        <Route path="/attendance" element={<AttendancePage />} />
        <Route path="/attendance-history" element={<AttendanceHistoryPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}
