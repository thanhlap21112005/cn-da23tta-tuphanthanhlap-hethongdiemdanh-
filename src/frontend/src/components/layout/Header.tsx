import { Menu } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import { initials } from '../../utils/initials'

type HeaderProps = {
  title: string
  onOpenSidebar: () => void
}

export function Header({ title, onOpenSidebar }: HeaderProps) {
  const { user } = useAuth()

  return (
    <header className="app-header">
      <div className="header-title-group">
        <button
          className="mobile-menu-button"
          type="button"
          aria-label="Mở menu điều hướng"
          onClick={onOpenSidebar}
        >
          <Menu size={22} />
        </button>
        <div>
          <p className="breadcrumb">Hệ thống / {title}</p>
          <h1>{title}</h1>
        </div>
      </div>

      <div className="header-actions">
        <div className="header-account" title={user?.role}>
          <div className="header-account-copy">
            <strong>{user?.username ?? 'Người dùng'}</strong>
            <span>{user?.role ?? 'Chưa đăng nhập'}</span>
          </div>
          <div className="header-avatar">{initials(user?.username)}</div>
        </div>
      </div>
    </header>
  )
}
