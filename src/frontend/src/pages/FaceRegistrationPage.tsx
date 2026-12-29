import { Camera, CheckCircle2, Pause, Play, ScanFace, ShieldAlert, Trash2, UserRound } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ConfirmDialog } from '../components/common/ConfirmDialog'
import { ActionNotice, Notice } from '../components/common/Notice'
import { ApiError } from '../services/api'
import { FaceRegistration, faceApi, faceWorkflowStatusLabel } from '../services/face'
import { ApiStudent, studentsApi } from '../services/students'

const AUTO_CAPTURE_INTERVAL_MS = 700

function cameraError(error: unknown) {
  if (error instanceof DOMException && error.name === 'NotAllowedError') return 'Bạn chưa cấp quyền dùng camera.'
  if (error instanceof DOMException && error.name === 'NotFoundError') return 'Không tìm thấy camera trên thiết bị này.'
  return 'Không thể mở camera. Hãy dùng localhost hoặc HTTPS.'
}

function frame(video: HTMLVideoElement, canvas: HTMLCanvasElement): Promise<Blob> {
  if (!video.videoWidth || !video.videoHeight) return Promise.reject(new Error('Camera chưa sẵn sàng.'))
  const scale = Math.min(1, 640 / Math.max(video.videoWidth, video.videoHeight))
  canvas.width = Math.round(video.videoWidth * scale)
  canvas.height = Math.round(video.videoHeight * scale)
  const ctx = canvas.getContext('2d')
  if (!ctx) return Promise.reject(new Error('Không thể đọc khung hình.'))
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
  return new Promise((resolve, reject) => canvas.toBlob((blob) => blob ? resolve(blob) : reject(new Error('Không thể tạo ảnh.')), 'image/jpeg', .82))
}

export function FaceRegistrationPage() {
  const [params] = useSearchParams()
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const captureTimerRef = useRef<number | null>(null)
  const captureInFlightRef = useRef(false)
  const cameraActiveRef = useRef(false)
  const autoCapturingRef = useRef(false)
  const [students, setStudents] = useState<ApiStudent[]>([])
  const [studentId, setStudentId] = useState('')
  const [registration, setRegistration] = useState<FaceRegistration | null>(null)
  const [consent, setConsent] = useState(false)
  const [targetCount, setTargetCount] = useState(25)
  const [cameraOpen, setCameraOpen] = useState(false)
  const [autoCapturing, setAutoCapturing] = useState(false)
  const [captureMessage, setCaptureMessage] = useState('Bắt đầu phiên để tự nhận diện và chụp khuôn mặt.')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [revokeOpen, setRevokeOpen] = useState(false)
  const [revokeError, setRevokeError] = useState('')
  const selected = useMemo(() => students.find((item) => item.id === studentId), [students, studentId])

  const stopAutoCapture = useCallback(() => {
    autoCapturingRef.current = false
    captureInFlightRef.current = false
    if (captureTimerRef.current !== null) window.clearInterval(captureTimerRef.current)
    captureTimerRef.current = null
    setAutoCapturing(false)
  }, [])

  const closeCamera = useCallback(() => {
    stopAutoCapture()
    cameraActiveRef.current = false
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
    if (videoRef.current) videoRef.current.srcObject = null
    setCameraOpen(false)
  }, [stopAutoCapture])

  const loadRegistration = useCallback(async (id: string) => {
    if (!id) {
      setRegistration(null)
      return
    }
    try {
      setRegistration(await faceApi.registration(id))
    } catch (error) {
      setNotice({ type: 'error', message: error instanceof ApiError ? error.message : 'Không thể tải trạng thái đăng ký.' })
    }
  }, [])

  const captureAutomatically = useCallback(async (id: string) => {
    if (!autoCapturingRef.current || captureInFlightRef.current || !cameraActiveRef.current || !videoRef.current || !canvasRef.current) return
    captureInFlightRef.current = true
    try {
      setCaptureMessage('Đang nhận diện và kiểm tra chất lượng khung hình…')
      const value = await faceApi.capture(id, await frame(videoRef.current, canvasRef.current))
      if (!autoCapturingRef.current || !cameraActiveRef.current) return
      setRegistration(value)
      if (value.status === 'COLLECTED') {
        setCaptureMessage(`Đã tự thu thập đủ ${value.collected_count}/${value.target_count} ảnh hợp lệ.`)
        setNotice({ type: 'success', message: 'Đã tự thu thập đủ ảnh hợp lệ. Có thể bắt đầu xử lý khuôn mặt.' })
        closeCamera()
        return
      }
      setCaptureMessage(`Đã tự lưu ảnh ${value.collected_count}/${value.target_count}. ${value.next_instruction ?? 'Giữ khuôn mặt trong khung hình.'}`)
    } catch (error) {
      if (!autoCapturingRef.current || !cameraActiveRef.current) return
      const message = error instanceof ApiError ? error.message : 'Không thể xử lý khung hình hiện tại.'
      setCaptureMessage(`${message} Hệ thống sẽ tự thử lại.`)
    } finally {
      captureInFlightRef.current = false
    }
  }, [closeCamera])

  const startAutoCapture = useCallback((id: string) => {
    stopAutoCapture()
    autoCapturingRef.current = true
    setAutoCapturing(true)
    void captureAutomatically(id)
    captureTimerRef.current = window.setInterval(() => void captureAutomatically(id), AUTO_CAPTURE_INTERVAL_MS)
  }, [captureAutomatically, stopAutoCapture])

  useEffect(() => {
    void studentsApi.list().then((items) => {
      setStudents(items)
      const requested = params.get('student')
      const id = requested && items.some((item) => item.id === requested) ? requested : items[0]?.id ?? ''
      setStudentId(id)
      void loadRegistration(id)
    }).catch((error) => setNotice({ type: 'error', message: error instanceof ApiError ? error.message : 'Không thể tải danh sách sinh viên.' }))
    return () => closeCamera()
  }, [closeCamera, loadRegistration, params])

  const startCollection = useCallback(async () => {
    if (!selected || !consent || !window.isSecureContext) {
      if (!window.isSecureContext) setNotice({ type: 'error', message: 'Camera chỉ hoạt động trên localhost hoặc HTTPS.' })
      return
    }
    setBusy(true)
    setNotice(null)
    setCaptureMessage('Đang xin quyền camera…')
    try {
      // Start from this click so browsers may grant access without a second action.
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false })
      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        await videoRef.current.play()
      }
      cameraActiveRef.current = true
      setCameraOpen(true)
      const value = await faceApi.startRegistration(selected.id, targetCount)
      setRegistration(value)
      setCaptureMessage('Camera đang tự nhận diện. Giữ đúng một khuôn mặt trong khung hình.')
      startAutoCapture(selected.id)
    } catch (error) {
      closeCamera()
      setNotice({ type: 'error', message: error instanceof ApiError ? error.message : cameraError(error) })
    } finally {
      setBusy(false)
    }
  }, [closeCamera, consent, selected, startAutoCapture, targetCount])

  async function train() {
    if (!selected) return
    setBusy(true)
    try {
      const value = await faceApi.train(selected.id)
      setRegistration(value)
      setStudents((items) => items.map((item) => item.id === selected.id ? { ...item, face_registered: value.status === 'TRAINED', face_status: value.status, face_registration_version: value.version } : item))
      setNotice({ type: value.status === 'TRAINED' ? 'success' : 'error', message: value.status === 'TRAINED' ? 'Đã xử lý dữ liệu khuôn mặt thành công; sinh viên sẵn sàng nhận diện.' : value.failure_reason ?? 'Xử lý khuôn mặt thất bại.' })
    } catch (error) {
      setNotice({ type: 'error', message: error instanceof ApiError ? error.message : 'Không thể xử lý khuôn mặt.' })
      // A timeout does not mean the backend stopped; show its real state.
      await refreshSelected(selected.id)
    } finally {
      setBusy(false)
    }
  }

  async function refreshSelected(id: string) {
    try {
      const value = await faceApi.registration(id)
      setRegistration(value)
      setStudents((items) => items.map((item) => item.id === id ? { ...item, face_registered: value.status === 'TRAINED', face_status: value.status, face_registration_version: value.version } : item))
    } catch { /* the notice already explains the failure */ }
  }

  async function revoke() {
    if (!selected) return
    setBusy(true)
    try {
      closeCamera()
      await faceApi.revoke(selected.id)
      await refreshSelected(selected.id)
      setRevokeOpen(false); setRevokeError('')
      setCaptureMessage('Đã xóa dữ liệu khuôn mặt. Có thể bắt đầu thu thập lại.')
      setNotice({ type: 'success', message: 'Đã xóa ảnh, mẫu và dữ liệu khuôn mặt của sinh viên.' })
    } catch (error) {
      setRevokeError(error instanceof ApiError ? error.message : 'Không thể xóa dữ liệu khuôn mặt.')
    } finally {
      setBusy(false)
    }
  }

  const registrationRunning = registration?.status === 'NOT_REGISTERED' && autoCapturing
  return <div className="face-registration-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Đăng ký và học khuôn mặt</h2><p>Ba bước bắt buộc: thu thập ảnh → xử lý dữ liệu khuôn mặt → mới sẵn sàng điểm danh.</p></div></section>
    <section className="attendance-safety-note"><ShieldAlert size={20} /><div><strong>Giới hạn an toàn</strong><span>Chưa có liveness/chống ảnh in hoặc video phát lại. Chỉ dùng thử nghiệm có giám sát và khi đã có sự đồng ý hợp lệ.</span></div></section>
    <div className="face-registration-grid">
      <section className="face-panel student-selection-panel">
        <div className="face-panel__header"><div><span className="face-panel__eyebrow">Bước 1</span><h3>Thu thập khuôn mặt</h3></div><UserRound size={20} /></div>
        <label className="face-select-label">Chọn sinh viên<select value={studentId} disabled={cameraOpen || busy} onChange={(event) => { setStudentId(event.target.value); void loadRegistration(event.target.value) }}>{students.map((item) => <option key={item.id} value={item.id}>{item.student_code} — {item.full_name}</option>)}</select></label>
        {selected && <div className="student-profile-card"><div className="student-avatar">{selected.full_name.slice(0, 1)}</div><div className="student-profile-card__title"><div><strong>{selected.full_name}</strong><span>{selected.student_code}</span></div></div><dl><div><dt>Trạng thái khuôn mặt</dt><dd>{faceWorkflowStatusLabel[registration?.status ?? selected.face_status]}</dd></div><div><dt>Phiên bản</dt><dd>v{registration?.version ?? selected.face_registration_version}</dd></div><div><dt>Tiến trình</dt><dd>{registration ? `${registration.collected_count}/${registration.target_count}` : '0/25'}</dd></div></dl></div>}
        <label className="face-consent"><input type="checkbox" checked={consent} disabled={cameraOpen || busy} onChange={(event) => setConsent(event.target.checked)} /> Tôi xác nhận đã có sự đồng ý hợp lệ của sinh viên.</label>
        <label className="face-select-label">Số ảnh (20–30)<select value={targetCount} disabled={cameraOpen || busy} onChange={(event) => setTargetCount(Number(event.target.value))}>{[20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30].map((count) => <option key={count}>{count}</option>)}</select></label>
        <div className="camera-actions"><button className="button button--primary" disabled={!consent || busy || cameraOpen || registration?.status === 'COLLECTED' || registration?.status === 'PROCESSING'} onClick={() => void startCollection()}><Play size={16} />{busy ? 'Đang mở…' : 'Bắt đầu tự thu thập'}</button></div>
      </section>
      <section className="face-panel camera-panel">
        <div className="face-panel__header"><div><span className="face-panel__eyebrow">Camera trực tiếp</span><h3>{registration?.next_instruction ?? 'Bắt đầu phiên để nhận hướng dẫn'}</h3></div><Camera size={20} /></div>
        <div className="camera-stage"><video className="registration-camera-video" ref={videoRef} muted playsInline />{cameraOpen && <div className="camera-face-guide" />}{cameraOpen && <div className={`camera-detection-badge ${registrationRunning ? 'camera-detection-badge--detected' : 'camera-detection-badge--waiting'}`}><CheckCircle2 size={16} /><span>{captureMessage}</span></div>}{!cameraOpen && <div className="camera-placeholder-copy"><Camera size={24} /><strong>Camera đang tắt</strong><span>Bắt đầu tự thu thập để mở camera và tự chụp.</span></div>}</div>
        <canvas className="camera-capture-canvas" ref={canvasRef} />
        <div className="camera-actions">{cameraOpen && <button className="button button--secondary" onClick={closeCamera}><Pause size={16} />Tạm dừng</button>}</div>
        <div className="registration-state"><CheckCircle2 size={17} />{registration?.status === 'COLLECTED' ? 'Đã thu thập đủ ảnh hợp lệ.' : registration?.status === 'TRAINED' ? 'Sẵn sàng nhận diện.' : captureMessage}</div>
      </section>
    </div>
    <section className="face-panel recognition-info"><div className="recognition-info__heading"><ScanFace size={20} /><div><h3>Bước 2: Xử lý dữ liệu khuôn mặt</h3><p>Tạo đặc trưng cho từng ảnh, loại ảnh lỗi, lưu mẫu và vector đại diện đã chuẩn hóa.</p></div></div><div className="ai-stat-list"><div><span>Ảnh hợp lệ</span><strong>{registration?.valid_count ?? 0}</strong></div><div><span>Mẫu dữ liệu</span><strong>{registration?.embedding_count ?? 0}</strong></div><div><span>Thời gian</span><strong>{registration?.processing_time_ms ? `${registration.processing_time_ms} ms` : '—'}</strong></div></div><button className="button button--primary" disabled={busy || cameraOpen || !registration || !['COLLECTED', 'FAILED', 'PROCESSING'].includes(registration.status)} onClick={() => void train()}><ScanFace size={16} />{busy ? 'Đang xử lý…' : registration?.status === 'FAILED' || registration?.status === 'PROCESSING' ? 'Xử lý lại' : 'Bắt đầu xử lý khuôn mặt'}</button><button className="button button--danger" disabled={busy || !selected || (!registration?.id && selected.face_status === 'NOT_REGISTERED')} onClick={() => { setRevokeError(''); setRevokeOpen(true) }}><Trash2 size={16} />Xóa dữ liệu khuôn mặt</button></section>
    {revokeOpen && selected && <ConfirmDialog title="Xóa dữ liệu khuôn mặt" message={`Xóa toàn bộ ảnh, mẫu và dữ liệu nhận diện của ${selected.full_name}? Sinh viên sẽ phải đăng ký khuôn mặt lại từ đầu.`} error={revokeError} confirmLabel={busy ? 'Đang xóa…' : 'Xóa dữ liệu'} onConfirm={() => void revoke()} onClose={() => !busy && setRevokeOpen(false)} />}
  </div>
}
