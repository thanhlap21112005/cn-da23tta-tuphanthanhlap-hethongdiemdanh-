import { Camera, Download, Pencil, Plus, RefreshCw, Search, ShieldAlert, Trash2, Upload } from 'lucide-react'
import { FormEvent, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ActionNotice, Notice } from '../components/common/Notice'
import { ConfirmDialog } from '../components/common/ConfirmDialog'
import { EmptyState } from '../components/common/EmptyState'
import { Modal } from '../components/common/Modal'
import { StatusBadge } from '../components/common/StatusBadge'
import { ApiClass, classesApi } from '../services/catalog'
import { ApiError } from '../services/api'
import { faceWorkflowStatusLabel } from '../services/face'
import { ApiStudent, StudentPayload, studentsApi } from '../services/students'

const PHONE_MAX_DIGITS = 10

const tones: Record<ApiStudent['status'], 'green' | 'amber' | 'red'> = { 'Đang học': 'green', 'Tạm nghỉ': 'amber', 'Đã nghỉ': 'red' }

function emptyStudent(classId = ''): StudentPayload {
  return { student_code: '', full_name: '', email: '', phone: '', class_id: classId, status: 'Đang học' }
}

export function StudentsPage() {
  const navigate = useNavigate()
  const [students, setStudents] = useState<ApiStudent[]>([])
  const [classes, setClasses] = useState<ApiClass[]>([])
  const [query, setQuery] = useState('')
  const [classId, setClassId] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)
  const [draft, setDraft] = useState<StudentPayload>(() => emptyStudent())
  const [formOpen, setFormOpen] = useState(false)
  const [faceConsent, setFaceConsent] = useState(false)
  const [editing, setEditing] = useState<ApiStudent | null>(null)
  const [deleting, setDeleting] = useState<ApiStudent | null>(null)
  const [deleteError, setDeleteError] = useState('')
  const [importOpen, setImportOpen] = useState(false)
  const [importFile, setImportFile] = useState<File | null>(null)
  const [importConsent, setImportConsent] = useState(false)
  const classNames = useMemo(() => new Map(classes.map((item) => [item.id, item.code])), [classes])
  const filtered = useMemo(() => students.filter((item) => (!query || `${item.student_code} ${item.full_name}`.toLocaleLowerCase('vi').includes(query.toLocaleLowerCase('vi'))) && (!classId || item.class_id === classId)), [students, query, classId])

  async function load() {
    setLoading(true)
    setError('')
    try {
      const [studentData, classData] = await Promise.all([studentsApi.list(), classesApi.list()])
      setStudents(studentData)
      setClasses(classData)
    } catch (value) {
      setError(value instanceof ApiError ? value.message : 'Không thể tải danh sách sinh viên.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void load() }, [])

  function openCreate() {
    if (!classes.length) { setNotice({ type: 'error', message: 'Cần tạo ít nhất một lớp học trước khi thêm sinh viên.' }); return }
    setEditing(null)
    setDraft(emptyStudent(classes[0].id))
    setFaceConsent(false)
    setFormOpen(true)
  }

  function openEdit(student: ApiStudent) {
    setEditing(student)
    setDraft({ student_code: student.student_code, full_name: student.full_name, email: student.email, phone: student.phone ?? '', class_id: student.class_id, status: student.status })
    setFormOpen(true)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!draft.class_id) { setNotice({ type: 'error', message: 'Hãy chọn lớp học cho sinh viên.' }); return }
    if (!editing && !faceConsent) { setNotice({ type: 'error', message: 'Cần xác nhận sự đồng ý để bắt đầu đăng ký khuôn mặt.' }); return }
    setSaving(true)
    // An empty phone field means "no phone"; store null so the table shows "—".
    const payload: StudentPayload = { ...draft, phone: draft.phone?.trim() || null }
    try {
      if (editing) {
        const updated = await studentsApi.update(editing.id, payload)
        setStudents((items) => items.map((item) => item.id === updated.id ? updated : item))
        setNotice({ type: 'success', message: 'Đã cập nhật thông tin sinh viên.' })
      } else {
        const created = await studentsApi.create(payload, faceConsent)
        setStudents((items) => [created, ...items])
        setEditing(null)
        setFormOpen(false)
        navigate(`/face-registration?student=${encodeURIComponent(created.id)}`)
        return
      }
      setEditing(null)
      setFormOpen(false)
    } catch (value) {
      setNotice({ type: 'error', message: value instanceof ApiError ? value.message : 'Không thể lưu sinh viên.' })
    } finally {
      setSaving(false)
    }
  }

  async function removeStudent() {
    if (!deleting) return
    setSaving(true)
    try {
      await studentsApi.remove(deleting.id)
      setStudents((items) => items.filter((item) => item.id !== deleting.id))
      setNotice({ type: 'success', message: 'Đã xóa sinh viên.' })
      setDeleteError('')
      setDeleting(null)
    } catch (value) {
      const message = value instanceof ApiError ? value.message : 'Không thể xóa sinh viên.'
      setDeleteError(message)
    } finally {
      setSaving(false)
    }
  }

  function goToFaceRegistration(student: ApiStudent) {
    navigate(`/face-registration?student=${encodeURIComponent(student.id)}`)
  }

  function downloadImportTemplate() {
    const template = 'student_code,full_name,email,phone,class_code,status\n23T102001,Nguyễn Văn A,nguyenvana@example.com,0901234567,DA23TTA,Đang học\n'
    const url = URL.createObjectURL(new Blob(['\ufeff', template], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'mau-import-sinh-vien.csv'
    link.click()
    URL.revokeObjectURL(url)
  }

  async function importStudents(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!importFile) { setNotice({ type: 'error', message: 'Hãy chọn tệp CSV cần nhập.' }); return }
    if (!importConsent) { setNotice({ type: 'error', message: 'Cần xác nhận đã có sự đồng ý hợp lệ của toàn bộ sinh viên trong tệp.' }); return }
    setSaving(true)
    try {
      const result = await studentsApi.importCsv(importFile, importConsent)
      setStudents((items) => [...result.students, ...items])
      setImportOpen(false)
      setImportFile(null)
      setImportConsent(false)
      setNotice({ type: 'success', message: `Đã nhập ${result.imported_count} sinh viên. Chưa có ảnh hay dữ liệu khuôn mặt nào được tạo.` })
    } catch (value) {
      setNotice({ type: 'error', message: value instanceof ApiError ? value.message : 'Không thể nhập danh sách sinh viên.' })
    } finally {
      setSaving(false)
    }
  }

  return <div className="management-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Quản lý sinh viên</h2><p>Admin và Giảng viên có thể thêm, sửa, xóa sinh viên trực tiếp qua API đã xác thực.</p></div><div className="page-actions"><button className="button button--secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={17} />Tải lại</button><button className="button button--secondary" onClick={() => { setImportFile(null); setImportConsent(false); setImportOpen(true) }} disabled={!classes.length}><Upload size={17} />Nhập CSV</button><button className="button button--primary" onClick={openCreate}><Plus size={18} />Thêm sinh viên</button></div></section>
    <section className="management-readonly-note"><ShieldAlert size={18} />Dữ liệu thay đổi được gửi bằng Bearer token. Đăng ký khuôn mặt cần sự đồng ý và phải đi qua Thu thập → Học → Sẵn sàng nhận diện.</section>
    <section className="management-card"><div className="toolbar"><label className="search-control"><Search size={18} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm theo MSSV hoặc họ tên..." /></label><div className="filter-controls"><select value={classId} onChange={(event) => setClassId(event.target.value)}><option value="">Tất cả lớp</option>{classes.map((item) => <option key={item.id} value={item.id}>{item.code}</option>)}</select></div></div>{loading ? <div className="attendance-table-empty"><RefreshCw className="loading-spinner" size={27} /><strong>Đang tải dữ liệu...</strong></div> : error ? <div className="attendance-table-empty"><ShieldAlert size={27} /><strong>Không thể tải dữ liệu</strong><span>{error}</span></div> : <div className="table-scroll">{filtered.length ? <table className="management-table"><thead><tr><th>STT</th><th>MSSV</th><th>Họ tên</th><th>Lớp</th><th>Email</th><th>Số điện thoại</th><th>Khuôn mặt</th><th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>{filtered.map((item, index) => <tr key={item.id}><td>{index + 1}</td><td>{item.student_code}</td><td className="course-cell">{item.full_name}</td><td>{classNames.get(item.class_id) ?? item.class_id}</td><td>{item.email}</td><td>{item.phone || '—'}</td><td><StatusBadge tone={item.face_status === 'TRAINED' ? 'green' : item.face_status === 'FAILED' ? 'red' : 'amber'}>{faceWorkflowStatusLabel[item.face_status]}</StatusBadge></td><td><StatusBadge tone={tones[item.status]}>{item.status}</StatusBadge></td><td><div className="row-actions"><button title="Sửa sinh viên" onClick={() => openEdit(item)}><Pencil size={16} /></button><button title="Đăng ký khuôn mặt" onClick={() => goToFaceRegistration(item)}><Camera size={16} /></button><button title="Xóa sinh viên" className="danger" onClick={() => { setDeleteError(''); setDeleting(item) }}><Trash2 size={16} /></button></div></td></tr>)}</tbody></table> : <EmptyState message="Không có sinh viên phù hợp trong database." />}</div>}</section>
    {formOpen && <Modal title={editing ? 'Cập nhật sinh viên' : 'Thêm sinh viên'} size="large" onClose={() => { setFormOpen(false); setEditing(null) }}><form className="entity-form" onSubmit={(event) => void save(event)}><div className="form-grid"><label>MSSV<input required minLength={3} maxLength={30} value={draft.student_code} onChange={(event) => setDraft({ ...draft, student_code: event.target.value })} /></label><label>Họ và tên<input required minLength={2} maxLength={120} value={draft.full_name} onChange={(event) => setDraft({ ...draft, full_name: event.target.value })} /></label><label>Email<input required type="email" value={draft.email} onChange={(event) => setDraft({ ...draft, email: event.target.value })} /></label><label>Số điện thoại<input type="tel" inputMode="numeric" maxLength={PHONE_MAX_DIGITS} pattern={`[0-9]{0,${PHONE_MAX_DIGITS}}`} title={`Số điện thoại chỉ gồm chữ số và tối đa ${PHONE_MAX_DIGITS} số.`} placeholder={`Tối đa ${PHONE_MAX_DIGITS} chữ số`} value={draft.phone ?? ''} onChange={(event) => setDraft({ ...draft, phone: event.target.value.replace(/\D/g, '').slice(0, PHONE_MAX_DIGITS) })} /></label><label>Lớp học<select required value={draft.class_id} onChange={(event) => setDraft({ ...draft, class_id: event.target.value })}>{classes.map((item) => <option key={item.id} value={item.id}>{item.code} — {item.name}</option>)}</select></label><label>Trạng thái<select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value as ApiStudent['status'] })}><option>Đang học</option><option>Tạm nghỉ</option><option>Đã nghỉ</option></select></label></div>{!editing && <label className="face-consent"><input required type="checkbox" checked={faceConsent} onChange={(event) => setFaceConsent(event.target.checked)} /> Tôi xác nhận đã có sự đồng ý hợp lệ. Sau khi lưu, hệ thống chuyển ngay sang camera để thu thập khuôn mặt.</label>}<div className="form-actions"><button className="button button--secondary" type="button" onClick={() => { setFormOpen(false); setEditing(null) }}>Hủy</button><button className="button button--primary" disabled={saving || (!editing && !faceConsent)} type="submit">{saving ? 'Đang lưu…' : editing ? 'Lưu thay đổi' : 'Tiếp tục đăng ký khuôn mặt'}</button></div></form></Modal>}
    {importOpen && <Modal title="Nhập danh sách sinh viên" onClose={() => !saving && setImportOpen(false)}><form className="entity-form" onSubmit={(event) => void importStudents(event)}><div className="import-guidance"><p>Chỉ nhận tệp CSV UTF-8 (tối đa 1.000 dòng, 2 MB). Mã lớp trong tệp phải khớp lớp đã tạo trong hệ thống.</p><p>Cột bắt buộc: <code>student_code, full_name, email, class_code</code>. Cột tùy chọn: <code>phone, status</code>.</p><button className="button button--secondary" type="button" onClick={downloadImportTemplate}><Download size={16} />Tải tệp mẫu CSV</button></div><label className="file-field">Tệp danh sách<input required type="file" accept=".csv,text/csv" onChange={(event) => setImportFile(event.target.files?.[0] ?? null)} /><span>{importFile?.name ?? 'Chưa chọn tệp'}</span></label><label className="face-consent"><input required type="checkbox" checked={importConsent} onChange={(event) => setImportConsent(event.target.checked)} /> Tôi xác nhận đã có sự đồng ý hợp lệ để tạo hồ sơ đăng ký khuôn mặt cho tất cả sinh viên trong tệp. Hệ thống không nhập ảnh hoặc embedding khuôn mặt.</label><div className="form-actions"><button className="button button--secondary" type="button" disabled={saving} onClick={() => setImportOpen(false)}>Hủy</button><button className="button button--primary" disabled={saving || !importFile || !importConsent} type="submit">{saving ? 'Đang nhập…' : 'Nhập danh sách'}</button></div></form></Modal>}
    {deleting && <ConfirmDialog title="Xóa sinh viên" message={`Bạn có chắc muốn xóa ${deleting.full_name}? Toàn bộ dữ liệu khuôn mặt và lịch sử điểm danh liên quan cũng sẽ bị xóa vĩnh viễn.`} error={deleteError} confirmLabel={saving ? 'Đang xóa…' : 'Xóa sinh viên'} onConfirm={() => void removeStudent()} onClose={() => !saving && setDeleting(null)} />}
  </div>
}
