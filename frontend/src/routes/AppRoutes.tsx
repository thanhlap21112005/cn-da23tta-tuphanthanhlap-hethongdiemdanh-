import { Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from '../layouts/AppLayout'
import { DashboardPage } from '../pages/DashboardPage'
import { LoginPage } from '../pages/LoginPage'
import { ProtectedRoute } from './ProtectedRoute'
import { StudentsPage } from '../pages/StudentsPage'
import { ClassesPage } from '../pages/ClassesPage'
import { CoursesPage } from '../pages/CoursesPage'
import { SessionsPage } from '../pages/SessionsPage'
import { FaceRegistrationPage } from '../pages/FaceRegistrationPage'
import { AttendancePage } from '../pages/AttendancePage'
import { AttendanceHistoryPage } from '../pages/AttendanceHistoryPage'
import { ReportsPage } from '../pages/ReportsPage'
import { SettingsPage } from '../pages/SettingsPage'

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
        <Route path="/sessions" element={<SessionsPage />} />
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
