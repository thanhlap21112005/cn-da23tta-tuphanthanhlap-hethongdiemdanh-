import { ArrowRight, LoaderCircle, ScanFace } from 'lucide-react'
import { FormEvent, useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'

export function LoginPage() {
  const { isAuthenticated, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(false)

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')

    if (!username.trim() || !password) {
      setError('Vui lòng nhập đầy đủ tên đăng nhập/email và mật khẩu.')
      return
    }

    setIsLoading(true)
    const result = await login(username, password, remember)
    setIsLoading(false)

    if (!result.success) {
      setError(result.message ?? 'Không thể đăng nhập. Vui lòng thử lại.')
      return
    }

    const destination = (location.state as { from?: string } | null)?.from ?? '/dashboard'
    navigate(destination, { replace: true })
  }

  return (
    <div className="login-page">
      <section className="login-showcase">
        <div className="login-brand">
          <div className="brand-mark">
            <ScanFace size={24} />
          </div>
          <strong>QUẢN LÝ ĐIỂM DANH SINH VIÊN</strong>
        </div>
        <div className="login-message">
          <span className="eyebrow">QUẢN LÝ HỌC VỤ THÔNG MINH</span>
          <h1>Quản lý điểm danh chính xác, vận hành hiệu quả.</h1>
          <p>
            Đăng nhập để sử dụng API quản lý; các thao tác ghi yêu cầu vai trò Admin hoặc Giảng viên.
          </p>
        </div>
      </section>

      <section className="login-panel">
        <form className="login-form" onSubmit={handleSubmit}>
          <div>
            <span className="eyebrow">CHÀO MỪNG TRỞ LẠI</span>
            <h2>Đăng nhập</h2>
            <p>Đăng nhập bằng tài khoản được xác thực bởi backend.</p>
          </div>
          <label>
            Email hoặc tên đăng nhập
            <input
              type="text"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              placeholder="Nhập email hoặc tên đăng nhập"
              autoComplete="username"
              aria-invalid={Boolean(error)}
            />
          </label>
          <label>
            Mật khẩu
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Nhập mật khẩu"
              autoComplete="current-password"
              aria-invalid={Boolean(error)}
            />
          </label>
          <label className="remember-me">
            <input
              type="checkbox"
              checked={remember}
              onChange={(event) => setRemember(event.target.checked)}
            />
            <span>Ghi nhớ đăng nhập</span>
          </label>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="primary-button" type="submit" disabled={isLoading}>
            {isLoading ? (
              <><LoaderCircle className="loading-spinner" size={18} /> Đang đăng nhập...</>
            ) : (
              <>Đăng nhập <ArrowRight size={18} /></>
            )}
          </button>
          <p className="demo-credential">Phiên đăng nhập chỉ lưu trong bộ nhớ trình duyệt và sẽ hết khi tải lại trang hoặc đăng xuất.</p>
        </form>
      </section>
    </div>
  )
}
