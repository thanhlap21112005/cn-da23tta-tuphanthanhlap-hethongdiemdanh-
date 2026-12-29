import { ClipboardPlus, History, Pencil, RefreshCw, Search, ShieldAlert, Trash2 } from 'lucide-react'
import { FormEvent, useEffect, useMemo, useState } from 'react'
import { AttendanceFilters } from '../components/attendance/AttendanceFilters'
import { ConfirmDialog } from '../components/common/ConfirmDialog'
import { EmptyState } from '../components/common/EmptyState'
import { Modal } from '../components/common/Modal'
import { ActionNotice, Notice } from '../components/common/Notice'
import { StatusBadge } from '../components/common/StatusBadge'
import { useAuth } from '../contexts/AuthContext'
import { ApiError } from '../services/api'
import { ApiAttendance, AttendanceStatus, attendanceApi } from '../services/attendance'
import { AttendanceFilter, LiveData, emptyFilter, filterAttendance, loadLiveData } from '../services/reports'

const tones: Record<AttendanceStatus, 'green' | 'amber' | 'red'> = { 'Có mặt': 'green', 'Đi trễ': 'amber', 'Vắng': 'red' }
const STATUSES: AttendanceStatus[] = ['Có mặt', 'Đi trễ', 'Vắng']

function nowTime() { return new Date().toTimeString().slice(0, 5) }
function withSeconds(value: string) { return value.length === 5 ? `${value}:00` : value }
function message(error: unknown, fallback: string) { return error instanceof ApiError ? error.message : fallback }

type ManualDraft = { sessionId: string; studentId: string; status: AttendanceStatus; time: string }
type CorrectionDraft = { record: ApiAttendance; status: AttendanceStatus; time: string; reason: string }

export function AttendanceHistoryPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'Admin'
  const [data, setData] = useState<LiveData | null>(null)
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState<AttendanceStatus | ''>('')
  const [filter, setFilter] = useState<AttendanceFilter>(emptyFilter)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)
  const [manual, setManual] = useState<ManualDraft | null>(null)
  const [correction, setCorrection] = useState<CorrectionDraft | null>(null)
  const [deleting, setDeleting] = useState<ApiAttendance | null>(null)
  const [deleteReason, setDeleteReason] = useState('')
  const [dialogError, setDialogError] = useState('')

  async function load() {
    setLoading(true)
    try { setData(await loadLiveData()); setError('') }
    catch (value) { setError(message(value, 'Không thể tải lịch sử.')) }
    finally { setLoading(false) }
  }
  useEffect(() => { void load() }, [])

  const lookups = useMemo(() => ({
    students: new Map((data?.students ?? []).map((item) => [item.id, item])),
    classes: new Map((data?.classes ?? []).map((item) => [item.id, item])),
    courses: new Map((data?.courses ?? []).map((item) => [item.id, item])),
  }), [data])
  const rows = useMemo(() => {
    if (!data) return []
    const text = query.toLocaleLowerCase('vi')
    return filterAttendance(data.attendance, filter)
      .map((item) => ({ ...item, student: lookups.students.get(item.student_id), classItem: lookups.classes.get(item.class_id), course: lookups.courses.get(item.course_id) }))
      .filter((item) => (!text || `${item.student?.student_code ?? ''} ${item.student?.full_name ?? ''}`.toLocaleLowerCase('vi').includes(text)) && (!status || item.status === status))
  }, [data, filter, query, status, lookups])

  // Manual entry: only active sessions, and only students of that class without a record yet.
  const manualSessions = useMemo(() => (data?.sessions ?? []).filter((item) => item.status !== 'Đã hủy'), [data])
  const manualSession = manualSessions.find((item) => item.id === manual?.sessionId)
  const manualStudents = useMemo(() => {
    if (!data || !manualSession) return []
    const recorded = new Set(data.attendance.filter((item) => item.session_id === manualSession.id).map((item) => item.student_id))
    return data.students.filter((item) => item.class_id === manualSession.class_id && !recorded.has(item.id))
  }, [data, manualSession])

  function openManual() {
    const session = manualSessions.find((item) => item.id === filter.sessionId) ?? manualSessions[0]
    if (!session) { setNotice({ type: 'error', message: 'Chưa có buổi học để ghi nhận. Hãy tạo buổi học trước.' }); return }
    setDialogError('')
    setManual({ sessionId: session.id, studentId: '', status: 'Có mặt', time: nowTime() })
  }

  async function saveManual(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!manual || !manualSession) return
    setSaving(true)
    try {
      const created = await attendanceApi.create({
        session_id: manualSession.id, student_id: manual.studentId, class_id: manualSession.class_id, course_id: manualSession.course_id, date: manualSession.date,
        attendance_time: manual.status === 'Vắng' ? null : withSeconds(manual.time), status: manual.status, method: 'Ghi nhận thủ công',
      })
      setData((current) => current && { ...current, attendance: [created, ...current.attendance] })
      setNotice({ type: 'success', message: `Đã ghi nhận ${lookups.students.get(created.student_id)?.full_name ?? 'sinh viên'}: ${created.status}.` })
      setManual(null)
    } catch (value) { setDialogError(message(value, 'Không thể ghi nhận điểm danh.')) }
    finally { setSaving(false) }
  }

  async function saveCorrection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!correction) return
    setSaving(true)
    try {
      const updated = await attendanceApi.update(correction.record.id, { status: correction.status, attendance_time: correction.status === 'Vắng' ? null : withSeconds(correction.time), reason: correction.reason.trim() })
      setData((current) => current && { ...current, attendance: current.attendance.map((item) => item.id === updated.id ? updated : item) })
      setNotice({ type: 'success', message: 'Đã sửa bản ghi điểm danh; thay đổi được lưu vào nhật ký thao tác.' })
      setCorrection(null)
    } catch (value) { setDialogError(message(value, 'Không thể sửa điểm danh.')) }
    finally { setSaving(false) }
  }

  async function confirmDelete() {
    if (!deleting) return
    if (deleteReason.trim().length < 3) { setDialogError('Hãy nhập lý do xóa (ít nhất 3 ký tự).'); return }
    setSaving(true)
    try {
      await attendanceApi.remove(deleting.id, deleteReason.trim())
      setData((current) => current && { ...current, attendance: current.attendance.filter((item) => item.id !== deleting.id) })
      setNotice({ type: 'success', message: 'Đã xóa bản ghi điểm danh.' })
      setDeleting(null)
    } catch (value) { setDialogError(message(value, 'Không thể xóa bản ghi.')) }
    finally { setSaving(false) }
  }

  const classCode = (id: string) => lookups.classes.get(id)?.code ?? id
  return <div className="history-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Lịch sử điểm danh</h2><p>Tra cứu theo lớp, môn, buổi học; ghi nhận thủ công khi camera không xác minh được và sửa kết quả sai. Mọi thay đổi được lưu vào nhật ký thao tác.</p></div><div className="page-actions"><button className="button button--secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={17} />Tải lại</button><button className="button button--primary" onClick={openManual} disabled={loading || !data}><ClipboardPlus size={17} />Ghi nhận thủ công</button></div></section>
    <section className="history-filter-card"><div className="history-filter-title"><History size={18} /><strong>Bộ lọc lịch sử</strong><span className="history-count">{rows.length} bản ghi</span></div><div className="history-filters history-filters--wide">
      <label className="history-search"><Search size={17} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm MSSV hoặc họ tên..." /></label>
      <AttendanceFilters data={data} filter={filter} onChange={setFilter} />
      <select aria-label="Lọc theo trạng thái" value={status} onChange={(event) => setStatus(event.target.value as AttendanceStatus | '')}><option value="">Tất cả trạng thái</option>{STATUSES.map((item) => <option key={item}>{item}</option>)}</select>
    </div></section>
    <section className="history-table-card">{error ? <div className="attendance-table-empty"><ShieldAlert size={27} /><strong>Không thể tải dữ liệu</strong><span>{error}</span></div> : <div className="table-scroll">{loading ? <div className="attendance-table-empty">Đang tải dữ liệu...</div> : rows.length ? <table className="management-table history-table"><thead><tr><th>MSSV</th><th>Họ tên</th><th>Lớp</th><th>Môn học</th><th>Ngày học</th><th>Giờ điểm danh</th><th>Trạng thái</th><th>Phương thức</th><th>Thao tác</th></tr></thead><tbody>{rows.map((item) => <tr key={item.id}>
      <td>{item.student?.student_code ?? item.student_id}</td><td className="course-cell">{item.student?.full_name ?? 'Không còn sinh viên'}</td><td>{item.classItem?.code ?? item.class_id}</td><td>{item.course ? `${item.course.code} — ${item.course.name}` : item.course_id}</td><td>{item.date}</td><td>{item.attendance_time ?? '—'}</td><td><StatusBadge tone={tones[item.status]}>{item.status}</StatusBadge></td><td>{item.method}</td>
      <td><div className="row-actions"><button title="Sửa kết quả" onClick={() => { setDialogError(''); setCorrection({ record: item, status: item.status, time: (item.attendance_time ?? nowTime()).slice(0, 5), reason: '' }) }}><Pencil size={16} /></button>{isAdmin && <button title="Xóa bản ghi (Admin)" className="danger" onClick={() => { setDialogError(''); setDeleteReason(''); setDeleting(item) }}><Trash2 size={16} /></button>}</div></td>
    </tr>)}</tbody></table> : <EmptyState message="Không có bản ghi điểm danh phù hợp." />}</div>}</section>

    {manual && <Modal title="Ghi nhận điểm danh thủ công" onClose={() => !saving && setManual(null)}><form className="entity-form" onSubmit={(event) => void saveManual(event)}><div className="form-grid">
      <label>Buổi học<select required value={manual.sessionId} onChange={(event) => setManual({ ...manual, sessionId: event.target.value, studentId: '' })}>{manualSessions.map((item) => <option key={item.id} value={item.id}>{item.date} · {item.start_time.slice(0, 5)} · {classCode(item.class_id)} · {lookups.courses.get(item.course_id)?.code ?? ''}</option>)}</select></label>
      <label>Sinh viên<select required value={manual.studentId} onChange={(event) => setManual({ ...manual, studentId: event.target.value })}><option value="">{manualStudents.length ? 'Chọn sinh viên chưa điểm danh' : 'Mọi sinh viên đã có kết quả'}</option>{manualStudents.map((item) => <option key={item.id} value={item.id}>{item.student_code} — {item.full_name}</option>)}</select></label>
      <label>Trạng thái<select value={manual.status} onChange={(event) => setManual({ ...manual, status: event.target.value as AttendanceStatus })}>{STATUSES.map((item) => <option key={item}>{item}</option>)}</select></label>
      <label>Giờ điểm danh<input type="time" required={manual.status !== 'Vắng'} disabled={manual.status === 'Vắng'} value={manual.time} onChange={(event) => setManual({ ...manual, time: event.target.value })} /></label>
    </div>{dialogError && <p className="confirm-dialog__error" role="alert">{dialogError}</p>}<div className="form-actions"><button className="button button--secondary" type="button" disabled={saving} onClick={() => setManual(null)}>Hủy</button><button className="button button--primary" type="submit" disabled={saving || !manual.studentId}>{saving ? 'Đang lưu…' : 'Ghi nhận'}</button></div></form></Modal>}

    {correction && <Modal title="Sửa kết quả điểm danh" onClose={() => !saving && setCorrection(null)}><form className="entity-form" onSubmit={(event) => void saveCorrection(event)}>
      <p className="form-hint">{lookups.students.get(correction.record.student_id)?.full_name ?? correction.record.student_id} · buổi {correction.record.date} · hiện tại: <strong>{correction.record.status}</strong> ({correction.record.method})</p>
      <div className="form-grid">
        <label>Trạng thái mới<select value={correction.status} onChange={(event) => setCorrection({ ...correction, status: event.target.value as AttendanceStatus })}>{STATUSES.map((item) => <option key={item}>{item}</option>)}</select></label>
        <label>Giờ điểm danh<input type="time" required={correction.status !== 'Vắng'} disabled={correction.status === 'Vắng'} value={correction.time} onChange={(event) => setCorrection({ ...correction, time: event.target.value })} /></label>
        <label className="form-grid__wide">Lý do chỉnh sửa (bắt buộc, lưu vào nhật ký)<input required minLength={3} maxLength={300} value={correction.reason} onChange={(event) => setCorrection({ ...correction, reason: event.target.value })} placeholder="Ví dụ: camera nhận diện sai, sinh viên có phép…" /></label>
      </div>{dialogError && <p className="confirm-dialog__error" role="alert">{dialogError}</p>}<div className="form-actions"><button className="button button--secondary" type="button" disabled={saving} onClick={() => setCorrection(null)}>Hủy</button><button className="button button--primary" type="submit" disabled={saving}>{saving ? 'Đang lưu…' : 'Lưu thay đổi'}</button></div></form></Modal>}

    {deleting && <ConfirmDialog title="Xóa bản ghi điểm danh" message={`Xóa kết quả "${deleting.status}" của ${lookups.students.get(deleting.student_id)?.full_name ?? deleting.student_id} trong buổi ${deleting.date}? Thao tác được lưu vào nhật ký.`} error={dialogError} confirmLabel={saving ? 'Đang xóa…' : 'Xóa bản ghi'} onConfirm={() => void confirmDelete()} onClose={() => !saving && setDeleting(null)}>
      <label className="confirm-dialog__field">Lý do xóa<input value={deleteReason} onChange={(event) => setDeleteReason(event.target.value)} placeholder="Bắt buộc" /></label>
    </ConfirmDialog>}
  </div>
}
