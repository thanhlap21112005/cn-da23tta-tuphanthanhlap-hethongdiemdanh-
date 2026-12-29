import { CalendarPlus, CircleStop, Pencil, Play, RefreshCw, Search, ShieldAlert, Trash2 } from 'lucide-react'
import { FormEvent, useEffect, useMemo, useState } from 'react'
import { ConfirmDialog } from '../components/common/ConfirmDialog'
import { EmptyState } from '../components/common/EmptyState'
import { Modal } from '../components/common/Modal'
import { ActionNotice, Notice } from '../components/common/Notice'
import { StatusBadge } from '../components/common/StatusBadge'
import { ApiError } from '../services/api'
import { ApiClass, ApiCourse, ApiSession, SessionStatus, classesApi, coursesApi, sessionsApi } from '../services/catalog'
import { todayIso } from '../utils/date'

type SessionDraft = Omit<ApiSession, 'id'>
const tones: Record<SessionStatus, 'green' | 'gray' | 'red'> = { 'Đang diễn ra': 'green', 'Đã kết thúc': 'gray', 'Đã hủy': 'red' }

function emptySession(classId = '', courseId = ''): SessionDraft {
  return { class_id: classId, course_id: courseId, date: todayIso(), start_time: '07:00', end_time: '09:00', status: 'Đang diễn ra' }
}

function asDraft(item: ApiSession): SessionDraft {
  return { class_id: item.class_id, course_id: item.course_id, date: item.date, start_time: item.start_time.slice(0, 5), end_time: item.end_time.slice(0, 5), status: item.status }
}

function withSeconds(value: string) { return value.length === 5 ? `${value}:00` : value }

function message(error: unknown, fallback: string) { return error instanceof ApiError ? error.message : fallback }

export function SessionsPage() {
  const [sessions, setSessions] = useState<ApiSession[]>([])
  const [classes, setClasses] = useState<ApiClass[]>([])
  const [courses, setCourses] = useState<ApiCourse[]>([])
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)
  const [draft, setDraft] = useState<SessionDraft>(() => emptySession())
  const [editing, setEditing] = useState<ApiSession | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [deleting, setDeleting] = useState<ApiSession | null>(null)
  const [closing, setClosing] = useState<ApiSession | null>(null)
  const [dialogError, setDialogError] = useState('')
  const classMap = useMemo(() => new Map(classes.map((item) => [item.id, item])), [classes])
  const courseMap = useMemo(() => new Map(courses.map((item) => [item.id, item])), [courses])
  const filtered = useMemo(() => {
    const text = query.toLocaleLowerCase('vi')
    return sessions.filter((item) => !text || `${classMap.get(item.class_id)?.code ?? ''} ${courseMap.get(item.course_id)?.name ?? ''} ${courseMap.get(item.course_id)?.code ?? ''} ${item.date}`.toLocaleLowerCase('vi').includes(text))
  }, [sessions, query, classMap, courseMap])

  async function load() {
    setLoading(true)
    try {
      const [sessionData, classData, courseData] = await Promise.all([sessionsApi.list(), classesApi.list(), coursesApi.list()])
      setSessions(sessionData); setClasses(classData); setCourses(courseData); setError('')
    } catch (value) {
      setError(message(value, 'Không thể tải buổi học.'))
    } finally { setLoading(false) }
  }

  useEffect(() => { void load() }, [])

  function openCreate() {
    if (!classes.length || !courses.length) { setNotice({ type: 'error', message: 'Cần có ít nhất một lớp học và một môn học trước khi tạo buổi học.' }); return }
    setEditing(null); setDraft(emptySession(classes[0].id, courses[0].id)); setFormOpen(true)
  }

  function openEdit(item: ApiSession) { setEditing(item); setDraft(asDraft(item)); setFormOpen(true) }

  function replace(updated: ApiSession) { setSessions((items) => items.map((item) => item.id === updated.id ? updated : item)) }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (draft.start_time >= draft.end_time) { setNotice({ type: 'error', message: 'Giờ bắt đầu phải sớm hơn giờ kết thúc.' }); return }
    setSaving(true)
    const payload = { ...draft, start_time: withSeconds(draft.start_time), end_time: withSeconds(draft.end_time) }
    try {
      if (editing) {
        replace(await sessionsApi.update(editing.id, payload))
        setNotice({ type: 'success', message: 'Đã cập nhật buổi học.' })
      } else {
        const created = await sessionsApi.create(payload)
        setSessions((items) => [created, ...items])
        setNotice({ type: 'success', message: 'Đã tạo buổi học.' })
      }
      setFormOpen(false); setEditing(null)
    } catch (value) {
      setNotice({ type: 'error', message: message(value, 'Không thể lưu buổi học.') })
    } finally { setSaving(false) }
  }

  async function startSession(item: ApiSession) {
    setSaving(true)
    try {
      replace(await sessionsApi.update(item.id, { ...asDraft(item), start_time: item.start_time, end_time: item.end_time, status: 'Đang diễn ra' }))
      setNotice({ type: 'success', message: 'Buổi học đã chuyển sang Đang diễn ra.' })
    } catch (value) {
      setNotice({ type: 'error', message: message(value, 'Không thể bắt đầu buổi học.') })
    } finally { setSaving(false) }
  }

  async function confirmClose() {
    if (!closing) return
    setSaving(true)
    try {
      const result = await sessionsApi.close(closing.id)
      replace(result.session)
      setNotice({ type: 'success', message: `Đã kết thúc buổi học và ghi vắng ${result.absent_count} sinh viên chưa điểm danh.` })
      setClosing(null); setDialogError('')
    } catch (value) {
      setDialogError(message(value, 'Không thể kết thúc buổi học.'))
    } finally { setSaving(false) }
  }

  async function confirmDelete() {
    if (!deleting) return
    setSaving(true)
    try {
      await sessionsApi.remove(deleting.id)
      setSessions((items) => items.filter((item) => item.id !== deleting.id))
      setNotice({ type: 'success', message: 'Đã xóa buổi học.' })
      setDeleting(null); setDialogError('')
    } catch (value) {
      setDialogError(message(value, 'Không thể xóa buổi học.'))
    } finally { setSaving(false) }
  }

  const today = todayIso()
  return <div className="management-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Quản lý buổi học</h2><p>Chỉ buổi học <strong>Đang diễn ra</strong> trong hôm nay mới được điểm danh bằng camera. Kết thúc buổi học sẽ tự ghi <strong>Vắng</strong> cho sinh viên chưa điểm danh.</p></div><div className="page-actions"><button className="button button--secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={17} />Tải lại</button><button className="button button--primary" onClick={openCreate} disabled={loading}><CalendarPlus size={18} />Thêm buổi học</button></div></section>
    <section className="management-readonly-note"><ShieldAlert size={18} />Buổi học đã có bản ghi điểm danh không thể sửa hoặc xóa; hãy dùng nút Kết thúc để đóng buổi.</section>
    <section className="management-card"><div className="toolbar"><label className="search-control"><Search size={18} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm theo lớp, môn hoặc ngày..." /></label></div>{loading ? <div className="attendance-table-empty"><RefreshCw className="loading-spinner" size={27} /><strong>Đang tải dữ liệu...</strong></div> : error ? <div className="attendance-table-empty"><ShieldAlert size={27} /><strong>Không thể tải dữ liệu</strong><span>{error}</span></div> : <div className="table-scroll">{filtered.length ? <table className="management-table"><thead><tr><th>Ngày</th><th>Giờ</th><th>Lớp</th><th>Môn học</th><th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>{filtered.map((item) => {
      const course = courseMap.get(item.course_id)
      return <tr key={item.id}><td>{item.date}{item.date === today && <> <StatusBadge tone="blue">Hôm nay</StatusBadge></>}</td><td>{item.start_time.slice(0, 5)} – {item.end_time.slice(0, 5)}</td><td>{classMap.get(item.class_id)?.code ?? item.class_id}</td><td className="course-cell">{course ? `${course.code} — ${course.name}` : item.course_id}</td><td><StatusBadge tone={tones[item.status]}>{item.status}</StatusBadge></td><td><div className="row-actions">
        <button title="Bắt đầu buổi học" disabled={saving || item.status === 'Đang diễn ra'} onClick={() => void startSession(item)}><Play size={16} /></button>
        <button title="Kết thúc và ghi vắng" disabled={saving || item.status === 'Đã hủy'} onClick={() => { setDialogError(''); setClosing(item) }}><CircleStop size={16} /></button>
        <button title="Sửa buổi học" disabled={saving} onClick={() => openEdit(item)}><Pencil size={16} /></button>
        <button title="Xóa buổi học" className="danger" disabled={saving} onClick={() => { setDialogError(''); setDeleting(item) }}><Trash2 size={16} /></button>
      </div></td></tr>
    })}</tbody></table> : <EmptyState message="Chưa có buổi học phù hợp." />}</div>}</section>
    {formOpen && <Modal title={editing ? 'Cập nhật buổi học' : 'Thêm buổi học'} onClose={() => !saving && setFormOpen(false)}><form className="entity-form" onSubmit={(event) => void save(event)}><div className="form-grid">
      <label>Lớp học<select required value={draft.class_id} onChange={(event) => setDraft({ ...draft, class_id: event.target.value })}>{classes.map((item) => <option key={item.id} value={item.id}>{item.code} — {item.name}</option>)}</select></label>
      <label>Môn học<select required value={draft.course_id} onChange={(event) => setDraft({ ...draft, course_id: event.target.value })}>{courses.map((item) => <option key={item.id} value={item.id}>{item.code} — {item.name}</option>)}</select></label>
      <label>Ngày học<input required type="date" value={draft.date} onChange={(event) => setDraft({ ...draft, date: event.target.value })} /></label>
      <label>Trạng thái<select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value as SessionStatus })}><option>Đang diễn ra</option><option>Đã kết thúc</option><option>Đã hủy</option></select></label>
      <label>Giờ bắt đầu<input required type="time" value={draft.start_time} onChange={(event) => setDraft({ ...draft, start_time: event.target.value })} /></label>
      <label>Giờ kết thúc<input required type="time" value={draft.end_time} onChange={(event) => setDraft({ ...draft, end_time: event.target.value })} /></label>
    </div><div className="form-actions"><button className="button button--secondary" type="button" disabled={saving} onClick={() => setFormOpen(false)}>Hủy</button><button className="button button--primary" type="submit" disabled={saving}>{saving ? 'Đang lưu…' : editing ? 'Lưu thay đổi' : 'Thêm buổi học'}</button></div></form></Modal>}
    {closing && <ConfirmDialog title="Kết thúc buổi học" message={`Kết thúc buổi ${closing.date} của lớp ${classMap.get(closing.class_id)?.code ?? closing.class_id}? Mọi sinh viên đang học chưa điểm danh sẽ được ghi Vắng.`} error={dialogError} confirmLabel={saving ? 'Đang xử lý…' : 'Kết thúc buổi học'} onConfirm={() => void confirmClose()} onClose={() => !saving && setClosing(null)} />}
    {deleting && <ConfirmDialog title="Xóa buổi học" message={`Bạn có chắc muốn xóa buổi ${deleting.date} của lớp ${classMap.get(deleting.class_id)?.code ?? deleting.class_id}?`} error={dialogError} confirmLabel={saving ? 'Đang xóa…' : 'Xóa buổi học'} onConfirm={() => void confirmDelete()} onClose={() => !saving && setDeleting(null)} />}
  </div>
}
