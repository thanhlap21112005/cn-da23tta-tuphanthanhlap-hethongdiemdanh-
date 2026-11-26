import { Plus, RefreshCw, Search, ShieldAlert } from 'lucide-react'
import { FormEvent, useEffect, useMemo, useState } from 'react'
import { ActionNotice, Notice } from '../components/common/Notice'
import { EmptyState } from '../components/common/EmptyState'
import { Modal } from '../components/common/Modal'
import { StatusBadge } from '../components/common/StatusBadge'
import { ApiError } from '../services/api'
import { ApiClass, classesApi } from '../services/catalog'

const tones: Record<ApiClass['status'], 'green' | 'amber'> = { 'Đang hoạt động': 'green', 'Tạm dừng': 'amber' }
const emptyClass = (): Omit<ApiClass, 'id'> => ({ code: '', name: '', faculty: '', cohort: '', status: 'Đang hoạt động' })

export function ClassesPage() {
  const [items, setItems] = useState<ApiClass[]>([])
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [draft, setDraft] = useState<Omit<ApiClass, 'id'>>(emptyClass)
  const filtered = useMemo(() => items.filter((item) => `${item.code} ${item.name}`.toLocaleLowerCase('vi').includes(query.toLocaleLowerCase('vi'))), [items, query])

  async function load() {
    setLoading(true)
    try { setItems(await classesApi.list()); setError('') }
    catch (value) { setError(value instanceof ApiError ? value.message : 'Không thể tải lớp học.') }
    finally { setLoading(false) }
  }

  useEffect(() => { void load() }, [])

  async function createClass(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    try {
      const created = await classesApi.create(draft)
      setItems((current) => [created, ...current])
      setFormOpen(false)
      setNotice({ type: 'success', message: 'Đã thêm lớp học.' })
    } catch (value) {
      setNotice({ type: 'error', message: value instanceof ApiError ? value.message : 'Không thể thêm lớp học.' })
    } finally { setSaving(false) }
  }

  return <div className="management-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Quản lý lớp học</h2><p>Dữ liệu được lưu trong hệ thống qua API đã xác thực.</p></div><div className="page-actions"><button className="button button--secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={17} />Tải lại</button><button className="button button--primary" onClick={() => { setDraft(emptyClass()); setFormOpen(true) }}><Plus size={18} />Thêm lớp</button></div></section>
    <section className="management-readonly-note"><ShieldAlert size={18} />Quản trị viên và giảng viên có thể thêm lớp học. Mã lớp phải là duy nhất.</section>
    <section className="management-card"><div className="toolbar"><label className="search-control"><Search size={18} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm mã hoặc tên lớp..." /></label></div>{loading ? <div className="attendance-table-empty">Đang tải dữ liệu...</div> : error ? <div className="attendance-table-empty"><strong>Không thể tải dữ liệu</strong><span>{error}</span></div> : <div className="table-scroll">{filtered.length ? <table className="management-table"><thead><tr><th>STT</th><th>Mã lớp</th><th>Tên lớp</th><th>Khoa</th><th>Khóa</th><th>Trạng thái</th></tr></thead><tbody>{filtered.map((item, index) => <tr key={item.id}><td>{index + 1}</td><td>{item.code}</td><td className="course-cell">{item.name}</td><td>{item.faculty}</td><td>{item.cohort}</td><td><StatusBadge tone={tones[item.status]}>{item.status}</StatusBadge></td></tr>)}</tbody></table> : <EmptyState message="Không có lớp học trong hệ thống." />}</div>}</section>
    {formOpen && <Modal title="Thêm lớp học" onClose={() => !saving && setFormOpen(false)}><form className="entity-form" onSubmit={(event) => void createClass(event)}><div className="form-grid"><label>Mã lớp<input required minLength={2} maxLength={30} value={draft.code} onChange={(event) => setDraft({ ...draft, code: event.target.value })} /></label><label>Tên lớp<input required minLength={2} maxLength={150} value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} /></label><label>Khoa<input required minLength={2} maxLength={150} value={draft.faculty} onChange={(event) => setDraft({ ...draft, faculty: event.target.value })} /></label><label>Khóa<input required minLength={2} maxLength={40} value={draft.cohort} onChange={(event) => setDraft({ ...draft, cohort: event.target.value })} /></label><label>Trạng thái<select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value as ApiClass['status'] })}><option>Đang hoạt động</option><option>Tạm dừng</option></select></label></div><div className="form-actions"><button className="button button--secondary" type="button" disabled={saving} onClick={() => setFormOpen(false)}>Hủy</button><button className="button button--primary" type="submit" disabled={saving}>{saving ? 'Đang lưu…' : 'Thêm lớp'}</button></div></form></Modal>}
  </div>
}
