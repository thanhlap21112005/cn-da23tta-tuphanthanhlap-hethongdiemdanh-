import type { LucideIcon } from 'lucide-react'
import {
  BookOpen,
  CalendarCheck2,
  CalendarClock,
  ChartColumnBig,
  ClipboardList,
  ContactRound,
  LayoutDashboard,
  Settings,
  UsersRound,
} from 'lucide-react'

export type NavigationItem = {
  label: string
  path: string
  icon: LucideIcon
}

export const navigationItems: NavigationItem[] = [
  { label: 'Tổng quan', path: '/dashboard', icon: LayoutDashboard },
  { label: 'Sinh viên', path: '/students', icon: UsersRound },
  { label: 'Lớp học', path: '/classes', icon: ContactRound },
  { label: 'Môn học', path: '/courses', icon: BookOpen },
  { label: 'Buổi học', path: '/sessions', icon: CalendarClock },
  { label: 'Điểm danh', path: '/attendance', icon: CalendarCheck2 },
  { label: 'Lịch sử điểm danh', path: '/attendance-history', icon: ClipboardList },
  { label: 'Báo cáo', path: '/reports', icon: ChartColumnBig },
  { label: 'Cài đặt', path: '/settings', icon: Settings },
]

export const pageTitles: Record<string, string> = {
  ...Object.fromEntries(navigationItems.map((item) => [item.path, item.label])),
  // Reached from the student list rather than the sidebar.
  '/face-registration': 'Đăng ký khuôn mặt',
}
