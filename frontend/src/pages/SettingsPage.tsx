import { BrainCircuit, Clock3, KeyRound, Monitor, RefreshCw, ShieldCheck, UserRound } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ActionNotice, Notice } from '../components/common/Notice'
import { useAuth } from '../contexts/AuthContext'
import { ApiError } from '../services/api'
import { FaceStatus, faceApi } from '../services/face'

export function SettingsPage() {
  const { user } = useAuth()
  const [model, setModel] = useState<FaceStatus | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)

  async function load() {
    try { setModel(await faceApi.status()); setError('') }
    catch (value) { setError(value instanceof ApiError ? value.message : 'Không thể tải trạng thái model.') }
  }

  useEffect(() => { void load() }, [])

  return <div className="settings-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Cài đặt</h2><p>Trạng thái được đọc từ backend; không có cấu hình ngưỡng chính thức trên giao diện.</p></div><button className="button button--secondary" onClick={() => void load()}><RefreshCw size={17} />Tải lại</button></section>
    <div className="settings-grid">
      <section className="settings-card"><div className="settings-card__header"><UserRound size={20} /><div><h3>Phiên đăng nhập</h3><p>Bearer token chỉ được giữ trong bộ nhớ của trình duyệt.</p></div></div><div className="settings-list"><div><span>Người dùng</span><strong>{user?.username ?? 'Chưa đăng nhập'}</strong></div><div><span>Vai trò</span><strong>{user?.role ?? '—'}</strong></div></div><div className="settings-disabled-action"><KeyRound size={17} /><span>Token không được ghi vào localStorage hoặc sessionStorage.</span></div></section>
      <section className="settings-card"><div className="settings-card__header"><Monitor size={20} /><div><h3>Trạng thái API</h3><p>{error || 'Kết nối được cấu hình qua VITE_API_BASE_URL.'}</p></div></div><div className="settings-list"><div><span>Face API</span><strong>{model ? 'Đã phản hồi' : 'Chưa có phản hồi'}</strong></div><div><span>Endpoint sinh trắc học</span><strong>{model?.biometric_endpoints_enabled ? 'Yêu cầu đăng nhập' : 'Đang tắt'}</strong></div></div></section>
      <section className="settings-card"><div className="settings-card__header"><BrainCircuit size={20} /><div><h3>InsightFace</h3><p>Thông tin đọc từ `/api/face/status`.</p></div></div><div className="settings-list"><div><span>Model</span><strong>{model?.model_name ?? '—'}</strong></div><div><span>Execution provider</span><strong>{model?.execution_provider ?? '—'}</strong></div><div><span>Embedding</span><strong>{model ? `${model.embedding_dimension} chiều` : '—'}</strong></div></div></section>
      <section className="settings-card settings-card--wide"><div className="settings-card__header"><ShieldCheck size={20} /><div><h3>Ngưỡng và điểm danh</h3><p>Không có ngưỡng nhận diện chính thức trong hệ thống hiện tại.</p></div></div><div className="settings-warning">{model?.recognition_mode === 'experimental' ? 'Backend đang ở chế độ thử nghiệm; chưa dùng cho điểm danh thật.' : 'Recognition trả điểm tương đồng thô, chưa xác minh danh tính hoặc ghi điểm danh.'}</div><div className="settings-disabled-action"><Clock3 size={17} /><span>Thiết lập đi trễ, liveness và nghiệp vụ buổi học chưa có API vận hành.</span></div></section>
    </div>
  </div>
}
