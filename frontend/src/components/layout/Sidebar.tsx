import { ChevronLeft, LogOut, ScanFace } from 'lucide-react'
import { NavLink, useNavigate } from 'react-router-dom'
import { navigationItems } from '../../config/navigation'
import { useAuth } from '../../contexts/AuthContext'
import { initials } from '../../utils/initials'

type SidebarProps = {
  collapsed: boolean
  mobileOpen: boolean
  onToggle: () => void
  onCloseMobile: () => void
}

export function Sidebar({
  collapsed,
  mobileOpen,
  onToggle,
  onCloseMobile,
}: SidebarProps) {
  const navigate = useNavigate()
  const { logout, user } = useAuth()

  function handleLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <>
      <button
        className={`sidebar-backdrop ${mobileOpen ? 'is-visible' : ''}`}
        type="button"
        aria-label="Đóng menu"
        onClick={onCloseMobile}
      />
      <aside
        className={`sidebar ${collapsed ? 'is-collapsed' : ''} ${
          mobileOpen ? 'is-mobile-open' : ''
        }`}
      >
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <ScanFace size={22} />
          </div>
          <div className="brand-copy">
            <strong>FaceAttendance</strong>
            <span>Quản lý điểm danh</span>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Điều hướng chính">
          <p className="nav-label">QUẢN LÝ HỆ THỐNG</p>
          {navigationItems.map(({ label, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              className={({ isActive }) =>
                `nav-item ${isActive ? 'is-active' : ''}`
              }
              onClick={onCloseMobile}
              title={collapsed ? label : undefined}
            >
              <Icon size={20} strokeWidth={1.8} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="user-summary">
            <div className="avatar">{initials(user?.username)}</div>
            <div className="user-copy">
              <strong>{user?.displayName ?? user?.username ?? 'Người dùng'}</strong>
              <span>{user?.role ?? '—'}</span>
            </div>
          </div>
          <button
            className="logout-button"
            type="button"
            onClick={handleLogout}
            title="Đăng xuất"
          >
            <LogOut size={19} />
            <span>Đăng xuất</span>
          </button>
        </div>

        <button
          className="sidebar-collapse-button"
          type="button"
          aria-label={collapsed ? 'Mở rộng sidebar' : 'Thu gọn sidebar'}
          onClick={onToggle}
        >
          <ChevronLeft size={18} />
        </button>
      </aside>
    </>
  )
}
