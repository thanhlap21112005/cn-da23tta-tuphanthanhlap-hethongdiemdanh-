import { Pencil, Plus, RefreshCw, Search, ShieldAlert, Trash2 } from 'lucide-react'
import { FormEvent, useEffect, useMemo, useState } from 'react'
import { ConfirmDialog } from '../components/common/ConfirmDialog'
import { EmptyState } from '../components/common/EmptyState'
import { Modal } from '../components/common/Modal'
import { ActionNotice, Notice } from '../components/common/Notice'
import { StatusBadge } from '../components/common/StatusBadge'
import { ApiError } from '../services/api'
import { ApiCourse, coursesApi } from '../services/catalog'

type CourseDraft = Omit<ApiCourse, 'id'>
const tones: Record<ApiCourse['status'], 'green' | 'gray'> = { 'Đang hoạt động': 'green', 'Tạm ngưng': 'gray' }
const emptyCourse = (): CourseDraft => ({ code: '', name: '', credits: 3, lecturer: '', status: 'Đang hoạt động' })

export function CoursesPage() {
  const [items, setItems] = useState<ApiCourse[]>([])
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<ApiCourse | null>(null)
  const [deleting, setDeleting] = useState<ApiCourse | null>(null)
  const [deleteError, setDeleteError] = useState('')
  const [draft, setDraft] = useState<CourseDraft>(emptyCourse)
  const filtered = useMemo(() => items.filter((item) => `${item.code} ${item.name} ${item.lecturer}`.toLocaleLowerCase('vi').includes(query.toLocaleLowerCase('vi'))), [items, query])

  async function load() {
    setLoading(true)
    try { setItems(await coursesApi.list()); setError('') }
    catch (value) { setError(value instanceof ApiError ? value.message : 'Không thể tải môn học.') }
    finally { setLoading(false) }
  }

  useEffect(() => { void load() }, [])

  function openCreate() { setEditing(null); setDraft(emptyCourse()); setFormOpen(true) }
  function openEdit(item: ApiCourse) { setEditing(item); setDraft({ code: item.code, name: item.name, credits: item.credits, lecturer: item.lecturer, status: item.status }); setFormOpen(true) }
  function closeForm() { if (!saving) { setFormOpen(false); setEditing(null) } }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    try {
      if (editing) {
        const updated = await coursesApi.update(editing.id, draft)
        setItems((current) => current.map((item) => item.id === updated.id ? updated : item))
        setNotice({ type: 'success', message: 'Đã cập nhật môn học.' })
      } else {
        const created = await coursesApi.create(draft)
        setItems((current) => [created, ...current])
        setNotice({ type: 'success', message: 'Đã thêm môn học.' })
      }
      setFormOpen(false); setEditing(null)
    } catch (value) {
      setNotice({ type: 'error', message: value instanceof ApiError ? value.message : 'Không thể lưu môn học.' })
    } finally { setSaving(false) }
  }

  async function remove() {
    if (!deleting) return
    setSaving(true)
    try {
      await coursesApi.remove(deleting.id)
      setItems((current) => current.filter((item) => item.id !== deleting.id))
      setNotice({ type: 'success', message: 'Đã xóa môn học.' })
      setDeleting(null); setDeleteError('')
    } catch (value) {
      setDeleteError(value instanceof ApiError ? value.message : 'Không thể xóa môn học.')
    } finally { setSaving(false) }
  }

  return <div className="management-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Quản lý môn học</h2><p>Dữ liệu được lưu trong hệ thống qua API đã xác thực.</p></div><div className="page-actions"><button className="button button--secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={17} />Tải lại</button><button className="button button--primary" onClick={openCreate}><Plus size={18} />Thêm môn</button></div></section>
    <section className="management-readonly-note"><ShieldAlert size={18} />Mã môn phải là duy nhất. Không thể xóa môn đã có buổi học.</section>
    <section className="management-card"><div className="toolbar"><label className="search-control"><Search size={18} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm mã, tên môn hoặc giảng viên..." /></label></div>{loading ? <div className="attendance-table-empty">Đang tải dữ liệu...</div> : error ? <div className="attendance-table-empty"><strong>Không thể tải dữ liệu</strong><span>{error}</span></div> : <div className="table-scroll">{filtered.length ? <table className="management-table"><thead><tr><th>STT</th><th>Mã môn</th><th>Tên môn</th><th>Số tín chỉ</th><th>Giảng viên</th><th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>{filtered.map((item, index) => <tr key={item.id}><td>{index + 1}</td><td>{item.code}</td><td className="course-cell">{item.name}</td><td>{item.credits}</td><td>{item.lecturer}</td><td><StatusBadge tone={tones[item.status]}>{item.status}</StatusBadge></td><td><div className="row-actions"><button title="Sửa môn học" onClick={() => openEdit(item)}><Pencil size={16} /></button><button title="Xóa môn học" className="danger" onClick={() => { setDeleteError(''); setDeleting(item) }}><Trash2 size={16} /></button></div></td></tr>)}</tbody></table> : <EmptyState message="Không có môn học trong hệ thống." />}</div>}</section>
    {formOpen && <Modal title={editing ? 'Cập nhật môn học' : 'Thêm môn học'} onClose={closeForm}><form className="entity-form" onSubmit={(event) => void save(event)}><div className="form-grid"><label>Mã môn<input required minLength={2} maxLength={30} value={draft.code} onChange={(event) => setDraft({ ...draft, code: event.target.value })} /></label><label>Tên môn<input required minLength={2} maxLength={150} value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} /></label><label>Số tín chỉ<input required type="number" min={1} max={12} value={draft.credits} onChange={(event) => setDraft({ ...draft, credits: Number(event.target.value) })} /></label><label>Giảng viên<input required minLength={2} maxLength={120} value={draft.lecturer} onChange={(event) => setDraft({ ...draft, lecturer: event.target.value })} /></label><label>Trạng thái<select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value as ApiCourse['status'] })}><option>Đang hoạt động</option><option>Tạm ngưng</option></select></label></div><div className="form-actions"><button className="button button--secondary" type="button" disabled={saving} onClick={closeForm}>Hủy</button><button className="button button--primary" type="submit" disabled={saving}>{saving ? 'Đang lưu…' : editing ? 'Lưu thay đổi' : 'Thêm môn'}</button></div></form></Modal>}
    {deleting && <ConfirmDialog title="Xóa môn học" message={`Bạn có chắc muốn xóa môn ${deleting.code} — ${deleting.name}?`} error={deleteError} confirmLabel={saving ? 'Đang xóa…' : 'Xóa môn học'} onConfirm={() => void remove()} onClose={() => !saving && setDeleting(null)} />}
  </div>
}
