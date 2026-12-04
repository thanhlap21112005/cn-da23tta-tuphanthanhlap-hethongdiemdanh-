import { CalendarDays, CalendarPlus, Camera, CheckCircle2, MonitorOff, Pause, Play, ScanFace, ShieldAlert, Square, UsersRound, Video } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { FaceOverlay, FrameSize } from '../components/attendance/FaceOverlay'
import { ActionNotice, Notice } from '../components/common/Notice'
import { StatusBadge } from '../components/common/StatusBadge'
import { ApiError } from '../services/api'
import { ApiClass, ApiCourse, ApiSession, classesApi, coursesApi, sessionsApi } from '../services/catalog'
import { FaceRecognitionMatch, faceApi } from '../services/face'
import { todayIso } from '../utils/date'

type CameraState = 'idle' | 'starting' | 'running' | 'paused' | 'ended' | 'error'
type CameraDevice = { deviceId: string; label: string }
const SCAN_INTERVAL_MS = 900
// Larger frames keep distant faces big enough to identify; 1280 px is a good
// balance between recognition quality and CPU time per frame.
const SCAN_MAX_DIMENSION = 1280
const SCAN_JPEG_QUALITY = 0.9

/** Attendance can only be recorded for a session that is running today. */
function isLive(session: ApiSession, today = todayIso()) { return session.status === 'Đang diễn ra' && session.date === today }

const labels: Record<CameraState, string> = {
  idle: 'Chưa bật camera', starting: 'Đang xin quyền camera', running: 'Đang tự quét',
  paused: 'Đã tạm dừng', ended: 'Đã kết thúc', error: 'Không thể dùng camera',
}

function cameraError(error: unknown) {
  if (error instanceof DOMException && error.name === 'NotAllowedError') return 'Bạn đã từ chối quyền dùng camera. Hãy cấp quyền rồi thử lại.'
  if (error instanceof DOMException && error.name === 'NotFoundError') return 'Không tìm thấy camera trên thiết bị này.'
  return 'Không thể khởi tạo camera. Chỉ dùng localhost hoặc HTTPS và kiểm tra lại quyền truy cập.'
}

function captureFrame(video: HTMLVideoElement, canvas: HTMLCanvasElement): Promise<{ blob: Blob; size: FrameSize }> {
  const sourceWidth = video.videoWidth
  const sourceHeight = video.videoHeight
  if (!sourceWidth || !sourceHeight) return Promise.reject(new Error('Camera chưa sẵn sàng.'))
  const scale = Math.min(1, SCAN_MAX_DIMENSION / Math.max(sourceWidth, sourceHeight))
  canvas.width = Math.round(sourceWidth * scale)
  canvas.height = Math.round(sourceHeight * scale)
  const context = canvas.getContext('2d')
  if (!context) return Promise.reject(new Error('Không thể đọc khung hình camera.'))
  context.drawImage(video, 0, 0, canvas.width, canvas.height)
  const size = { width: canvas.width, height: canvas.height }
  return new Promise((resolve, reject) => canvas.toBlob((blob) => blob ? resolve({ blob, size }) : reject(new Error('Không thể tạo ảnh quét.')), 'image/jpeg', SCAN_JPEG_QUALITY))
}

export function AttendancePage() {
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const scanTimerRef = useRef<number | null>(null)
  const scanningRef = useRef(false)
  const requestInFlightRef = useRef(false)
  const recordedStudentIdsRef = useRef(new Set<string>())
  const [state, setState] = useState<CameraState>('idle')
  const [devices, setDevices] = useState<CameraDevice[]>([])
  const [deviceId, setDeviceId] = useState('')
  const [sessions, setSessions] = useState<ApiSession[]>([])
  const [classes, setClasses] = useState<ApiClass[]>([])
  const [courses, setCourses] = useState<ApiCourse[]>([])
  const [sessionId, setSessionId] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)
  const [results, setResults] = useState<FaceRecognitionMatch[]>([])
  const [frameSize, setFrameSize] = useState<FrameSize | null>(null)
  const [recordedFaces, setRecordedFaces] = useState<FaceRecognitionMatch[]>([])
  const [scanMessage, setScanMessage] = useState('Nhấn Bắt đầu để cấp quyền camera và tự quét liên tục.')
  const liveSessions = useMemo(() => sessions.filter((item) => isLive(item)), [sessions])
  const session = useMemo(() => liveSessions.find((item) => item.id === sessionId), [sessionId, liveSessions])
  const classItem = useMemo(() => classes.find((item) => item.id === session?.class_id), [classes, session])
  const course = useMemo(() => courses.find((item) => item.id === session?.course_id), [courses, session])

  const loadSessions = useCallback(async () => {
    try {
      const [sessionData, classData, courseData] = await Promise.all([sessionsApi.list(), classesApi.list(), coursesApi.list()])
      setSessions(sessionData); setClasses(classData); setCourses(courseData)
      const live = sessionData.filter((item) => isLive(item))
      setSessionId((current) => live.some((item) => item.id === current) ? current : (live[0]?.id ?? ''))
    } catch (error) {
      setNotice({ type: 'error', message: error instanceof ApiError ? error.message : 'Không thể tải buổi học từ database.' })
    }
  }, [])

  const stopScanning = useCallback(() => {
    scanningRef.current = false
    if (scanTimerRef.current !== null) window.clearInterval(scanTimerRef.current)
    scanTimerRef.current = null
  }, [])
  const releaseCamera = useCallback(() => {
    stopScanning(); streamRef.current?.getTracks().forEach((track) => track.stop()); streamRef.current = null
    if (videoRef.current) videoRef.current.srcObject = null
  }, [stopScanning])
  const listDevices = useCallback(async () => {
    const cameras = (await navigator.mediaDevices.enumerateDevices()).filter((item) => item.kind === 'videoinput').map((item, index) => ({ deviceId: item.deviceId, label: item.label || `Camera ${index + 1}` }))
    setDevices(cameras); setDeviceId((current) => current || cameras[0]?.deviceId || '')
  }, [])

  const scanOnce = useCallback(async () => {
    if (!scanningRef.current || requestInFlightRef.current || !videoRef.current || !canvasRef.current) return
    requestInFlightRef.current = true
    try {
      const frame = await captureFrame(videoRef.current, canvasRef.current)
      if (!scanningRef.current) return
      if (!session) { setScanMessage('Hãy chọn buổi học trước khi nhận diện.'); return }
      const next = await faceApi.recognizeMany(frame.blob, session.id)
      if (!scanningRef.current) return
      setResults(next.faces); setFrameSize(frame.size); setScanMessage(next.message)
      const newlyRecorded = next.faces.filter((face) => face.attendance_state === 'recorded' && face.student_id && !recordedStudentIdsRef.current.has(face.student_id))
      if (newlyRecorded.length) {
        newlyRecorded.forEach((face) => recordedStudentIdsRef.current.add(face.student_id!))
        setRecordedFaces((current) => [...current, ...newlyRecorded])
        setNotice({ type: 'success', message: `Đã ghi nhận ${newlyRecorded.length} sinh viên: ${newlyRecorded.map((face) => face.full_name).join(', ')}.` })
      }
    } catch (error) {
      if (!scanningRef.current) return
      const text = error instanceof ApiError ? error.message : 'Không thể xử lý khung hình hiện tại.'
      setResults([]); setScanMessage(text)
      // The session was closed/cancelled elsewhere or the login expired: retrying
      // every frame cannot succeed, so pause scanning and tell the user why.
      if (error instanceof ApiError && (error.status === 409 || error.status === 401)) {
        scanningRef.current = false
        if (scanTimerRef.current !== null) window.clearInterval(scanTimerRef.current)
        scanTimerRef.current = null
        setState('paused'); setNotice({ type: 'error', message: text })
        if (error.status === 409) void loadSessions()
      }
    } finally { requestInFlightRef.current = false }
  }, [session, loadSessions])

  const startScanning = useCallback(() => {
    stopScanning(); scanningRef.current = true; void scanOnce()
    scanTimerRef.current = window.setInterval(() => void scanOnce(), SCAN_INTERVAL_MS)
  }, [scanOnce, stopScanning])
  const start = useCallback(async (nextDeviceId = deviceId) => {
    if (!window.isSecureContext) { setState('error'); setNotice({ type: 'error', message: 'Camera chỉ hoạt động trên localhost hoặc HTTPS.' }); return }
    setState('starting'); setNotice(null); setResults([]); setRecordedFaces([]); recordedStudentIdsRef.current.clear(); setScanMessage('Đang mở camera…'); releaseCamera()
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { deviceId: nextDeviceId ? { exact: nextDeviceId } : undefined, width: { ideal: 1920 }, height: { ideal: 1080 } }, audio: false })
      streamRef.current = stream
      if (videoRef.current) { videoRef.current.srcObject = stream; await videoRef.current.play() }
      await listDevices(); setState('running'); startScanning()
      setNotice({ type: 'success', message: 'Camera đang quét liên tục toàn bộ khung hình; mỗi khuôn mặt được theo dõi ổn định riêng.' })
    } catch (error) { setState('error'); setNotice({ type: 'error', message: cameraError(error) }); releaseCamera() }
  }, [deviceId, listDevices, releaseCamera, startScanning])

  function pause() { stopScanning(); setState('paused'); setResults([]); setScanMessage('Đã tạm dừng tự quét; camera vẫn đang mở.') }
  function end() { releaseCamera(); setState('ended'); setResults([]); setScanMessage('Đã dừng camera và giải phóng tài nguyên.') }
  function changeDevice(value: string) { setDeviceId(value); if (state === 'running' || state === 'paused') void start(value) }
  useEffect(() => { void loadSessions() }, [loadSessions])
  useEffect(() => () => releaseCamera(), [releaseCamera])
  const recognizedCount = results.filter((face) => face.recognized).length

  return <div className="attendance-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Điểm danh bằng camera</h2><p>Camera chỉ bật sau thao tác của bạn. Mỗi frame được quét liên tục để nhận diện đồng thời nhiều khuôn mặt.</p></div><StatusBadge tone={state === 'running' ? 'green' : state === 'paused' ? 'amber' : 'gray'}>{labels[state]}</StatusBadge></section>
    <section className="attendance-safety-note"><ShieldAlert size={20} /><div><strong>Nhận diện tự động đang ở chế độ thử nghiệm</strong><span>Chỉ các danh tính đạt ngưỡng cấu hình và ổn định qua nhiều frame mới được backend ghi nhận. Chưa có kiểm định FAR/FRR hoặc chống giả mạo.</span></div></section>
    <section className="attendance-controls">
      <div className="attendance-field"><label><CalendarDays size={16} />Buổi học</label><select disabled={!liveSessions.length || state === 'running' || state === 'paused'} value={sessionId} onChange={(event) => setSessionId(event.target.value)}>{liveSessions.length ? liveSessions.map((item) => <option key={item.id} value={item.id}>{item.date} · {item.start_time.slice(0, 5)}–{item.end_time.slice(0, 5)} · {classes.find((entry) => entry.id === item.class_id)?.code ?? item.class_id}</option>) : <option value="">Chưa có buổi học đang diễn ra hôm nay</option>}</select>{!liveSessions.length && <Link className="attendance-session-link" to="/sessions"><CalendarPlus size={14} />Tạo hoặc bắt đầu buổi học</Link>}</div>
      <div className="attendance-field"><label><UsersRound size={16} />Lớp học</label><output>{classItem ? `${classItem.code} — ${classItem.name}` : 'Chưa chọn'}</output></div>
      <div className="attendance-field"><label><Video size={16} />Môn học</label><output>{course ? `${course.code} — ${course.name}` : 'Chưa chọn'}</output></div>
      <div className="attendance-field"><label><Camera size={16} />Thiết bị</label><select disabled={state === 'starting'} value={deviceId} onChange={(event) => changeDevice(event.target.value)}><option value="">Camera mặc định</option>{devices.map((item) => <option key={item.deviceId} value={item.deviceId}>{item.label}</option>)}</select></div>
    </section>
    <div className="attendance-workspace">
      <section className="attendance-camera-card"><div className="attendance-card-header"><div><span>Camera Preview</span><small>Quét toàn bộ khung hình mỗi 0,9 giây, nhận diện đồng thời nhiều người. Khung xanh: đã điểm danh · vàng: đang xác nhận · xám: chưa nhận diện.</small></div><Camera size={20} /></div><div className={`attendance-camera attendance-camera--live ${state === 'running' ? 'is-running' : ''}`}><video ref={videoRef} muted playsInline aria-label="Camera preview" />{!streamRef.current && <div className="attendance-camera__copy"><MonitorOff size={28} /><strong>Camera đang chờ</strong><small>Không tự động yêu cầu quyền truy cập camera.</small></div>}<div className="attendance-camera__guide" /><div className="attendance-camera__scan" />{state === 'running' && <FaceOverlay video={videoRef.current} faces={results} frame={frameSize} />}</div><canvas className="camera-capture-canvas" ref={canvasRef} /><div className="attendance-actions"><button className="button button--primary" type="button" disabled={!session || !classItem || !course || state === 'starting' || state === 'running'} onClick={() => void start()}><Play size={17} />Bắt đầu</button><button className="button button--secondary" type="button" disabled={state !== 'running'} onClick={pause}><Pause size={17} />Tạm dừng</button><button className="button button--danger" type="button" disabled={state === 'idle' || state === 'ended'} onClick={end}><Square size={16} />Kết thúc</button></div></section>
      <section className="recognition-card"><div className="attendance-card-header"><div><span>Nhận diện trong frame</span><small>{results.length ? `${recognizedCount}/${results.length} khuôn mặt đang khớp mẫu` : 'Chưa có kết quả quét mới.'}</small></div><ScanFace size={20} /></div>{results.length ? <div className="recognition-list">{results.map((face, index) => <article className={`recognition-list__item ${face.recognized ? 'is-recognized' : ''}`} key={`${face.student_id ?? 'unknown'}-${index}`}><div className="recognized-avatar">{face.attendance_state === 'recorded' ? <CheckCircle2 size={21} /> : <ScanFace size={21} />}</div><div><strong>{face.recognized ? face.full_name : face.recognition_state === 'unverified' ? 'Mẫu chưa kiểm định' : 'Chưa tìm thấy mẫu phù hợp'}</strong><span>{face.recognized ? face.student_code : face.message}</span><small>{face.similarity_score === null || face.similarity_score === undefined ? '—' : `Tương đồng ${face.similarity_score.toFixed(4)}`} · {face.attendance_state === 'stabilizing' ? `Ổn định ${face.stable_frames}/${face.required_stable_frames}` : face.attendance_state === 'recorded' ? 'Đã lưu điểm danh' : face.attendance_state === 'already_attended' ? 'Đã điểm danh' : 'Chưa xác nhận'}</small></div></article>)}</div> : <div className="recognition-empty"><ScanFace size={30} /><strong>{state === 'running' ? 'Đang chờ kết quả quét' : 'Chưa quét khuôn mặt'}</strong><span>{scanMessage}</span></div>}</section>
    </div>
    <section className="attendance-table-card"><div className="attendance-table-heading"><div><h3>Đã điểm danh trong lần quét này</h3><p>{course?.name ?? 'Chưa chọn môn'} · {classItem?.code ?? 'Chưa chọn lớp'} · {session?.date ?? '—'}</p></div><span>{recordedFaces.length} đã lưu DB</span></div>{recordedFaces.length ? <div className="attendance-record-list">{recordedFaces.map((face) => <div key={face.student_id}><CheckCircle2 size={18} /><strong>{face.full_name}</strong><span>{face.student_code}</span></div>)}</div> : <div className="attendance-table-empty"><ShieldAlert size={27} /><strong>Chưa có bản ghi điểm danh tự động</strong><span>Hệ thống tiếp tục quét và sẽ ghi nhận từng sinh viên khi đủ số frame ổn định.</span></div>}</section>
  </div>
}
