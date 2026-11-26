import { Plus, RefreshCw, Search, ShieldAlert } from 'lucide-react'
import { FormEvent, useEffect, useMemo, useState } from 'react'
import { ActionNotice, Notice } from '../components/common/Notice'
import { EmptyState } from '../components/common/EmptyState'
import { Modal } from '../components/common/Modal'
import { StatusBadge } from '../components/common/StatusBadge'
import { ApiError } from '../services/api'
import { ApiCourse, coursesApi } from '../services/catalog'

const tones: Record<ApiCourse['status'], 'green' | 'gray'> = { 'Đang hoạt động': 'green', 'Tạm ngưng': 'gray' }
const emptyCourse = (): Omit<ApiCourse, 'id'> => ({ code: '', name: '', credits: 3, lecturer: '', status: 'Đang hoạt động' })

export function CoursesPage() {
  const [items, setItems] = useState<ApiCourse[]>([])
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [draft, setDraft] = useState<Omit<ApiCourse, 'id'>>(emptyCourse)
  const filtered = useMemo(() => items.filter((item) => `${item.code} ${item.name} ${item.lecturer}`.toLocaleLowerCase('vi').includes(query.toLocaleLowerCase('vi'))), [items, query])

  async function load() {
    setLoading(true)
    try { setItems(await coursesApi.list()); setError('') }
    catch (value) { setError(value instanceof ApiError ? value.message : 'Không thể tải môn học.') }
    finally { setLoading(false) }
  }

  useEffect(() => { void load() }, [])

  async function createCourse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    try {
      const created = await coursesApi.create(draft)
      setItems((current) => [created, ...current])
      setFormOpen(false)
      setNotice({ type: 'success', message: 'Đã thêm môn học.' })
    } catch (value) {
      setNotice({ type: 'error', message: value instanceof ApiError ? value.message : 'Không thể thêm môn học.' })
    } finally { setSaving(false) }
  }

  return <div className="management-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Quản lý môn học</h2><p>Dữ liệu được lưu trong hệ thống qua API đã xác thực.</p></div><div className="page-actions"><button className="button button--secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={17} />Tải lại</button><button className="button button--primary" onClick={() => { setDraft(emptyCourse()); setFormOpen(true) }}><Plus size={18} />Thêm môn</button></div></section>
    <section className="management-readonly-note"><ShieldAlert size={18} />Quản trị viên và giảng viên có thể thêm môn học. Mã môn phải là duy nhất.</section>
    <section className="management-card"><div className="toolbar"><label className="search-control"><Search size={18} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm mã, tên môn hoặc giảng viên..." /></label></div>{loading ? <div className="attendance-table-empty">Đang tải dữ liệu...</div> : error ? <div className="attendance-table-empty"><strong>Không thể tải dữ liệu</strong><span>{error}</span></div> : <div className="table-scroll">{filtered.length ? <table className="management-table"><thead><tr><th>STT</th><th>Mã môn</th><th>Tên môn</th><th>Số tín chỉ</th><th>Giảng viên</th><th>Trạng thái</th></tr></thead><tbody>{filtered.map((item, index) => <tr key={item.id}><td>{index + 1}</td><td>{item.code}</td><td className="course-cell">{item.name}</td><td>{item.credits}</td><td>{item.lecturer}</td><td><StatusBadge tone={tones[item.status]}>{item.status}</StatusBadge></td></tr>)}</tbody></table> : <EmptyState message="Không có môn học trong hệ thống." />}</div>}</section>
    {formOpen && <Modal title="Thêm môn học" onClose={() => !saving && setFormOpen(false)}><form className="entity-form" onSubmit={(event) => void createCourse(event)}><div className="form-grid"><label>Mã môn<input required minLength={2} maxLength={30} value={draft.code} onChange={(event) => setDraft({ ...draft, code: event.target.value })} /></label><label>Tên môn<input required minLength={2} maxLength={150} value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} /></label><label>Số tín chỉ<input required type="number" min={1} max={12} value={draft.credits} onChange={(event) => setDraft({ ...draft, credits: Number(event.target.value) })} /></label><label>Giảng viên<input required minLength={2} maxLength={120} value={draft.lecturer} onChange={(event) => setDraft({ ...draft, lecturer: event.target.value })} /></label><label>Trạng thái<select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value as ApiCourse['status'] })}><option>Đang hoạt động</option><option>Tạm ngưng</option></select></label></div><div className="form-actions"><button className="button button--secondary" type="button" disabled={saving} onClick={() => setFormOpen(false)}>Hủy</button><button className="button button--primary" type="submit" disabled={saving}>{saving ? 'Đang lưu…' : 'Thêm môn'}</button></div></form></Modal>}
  </div>
}
