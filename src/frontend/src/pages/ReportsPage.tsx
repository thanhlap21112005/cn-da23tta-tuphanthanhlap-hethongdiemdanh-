import { BarChart3, CalendarRange, Clock3, Download, FileSpreadsheet, RefreshCw, ShieldAlert, UserCheck, UsersRound, UserX } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { AttendanceFilters } from '../components/attendance/AttendanceFilters'
import { EmptyState } from '../components/common/EmptyState'
import { ActionNotice, Notice } from '../components/common/Notice'
import { ApiError } from '../services/api'
import { AttendanceFilter, LiveData, emptyFilter, filterAttendance, loadLiveData } from '../services/reports'

const LOW_RATE = 80

function csvCell(value: string | number) { return `"${String(value).replaceAll('"', '""')}"` }
function rate(present: number, late: number, total: number) { return total ? Math.round(((present + late) / total) * 1000) / 10 : 0 }

function download(name: string, rows: (string | number)[][]) {
  const blob = new Blob([`﻿${rows.map((row) => row.map(csvCell).join(',')).join('\n')}`], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url; anchor.download = name; anchor.click()
  URL.revokeObjectURL(url)
}

export function ReportsPage() {
  const [data, setData] = useState<LiveData | null>(null)
  const [filter, setFilter] = useState<AttendanceFilter>(emptyFilter)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState<Notice | null>(null)

  async function load() {
    setLoading(true)
    try { setData(await loadLiveData()); setError('') }
    catch (value) { setError(value instanceof ApiError ? value.message : 'Không thể tải báo cáo.') }
    finally { setLoading(false) }
  }
  useEffect(() => { void load() }, [])

  const records = useMemo(() => data ? filterAttendance(data.attendance, filter) : [], [data, filter])
  const summary = useMemo(() => {
    const present = records.filter((item) => item.status === 'Có mặt').length
    const late = records.filter((item) => item.status === 'Đi trễ').length
    const absent = records.filter((item) => item.status === 'Vắng').length
    return { sessions: new Set(records.map((item) => item.session_id)).size, total: records.length, present, late, absent, rate: rate(present, late, records.length) }
  }, [records])

  // Attendance per student over the filtered records, lowest rate first.
  const perStudent = useMemo(() => {
    if (!data) return []
    const students = new Map(data.students.map((item) => [item.id, item]))
    const classes = new Map(data.classes.map((item) => [item.id, item.code]))
    const rows = new Map<string, { id: string; code: string; name: string; classCode: string; present: number; late: number; absent: number }>()
    for (const item of records) {
      const student = students.get(item.student_id)
      const row = rows.get(item.student_id) ?? { id: item.student_id, code: student?.student_code ?? item.student_id, name: student?.full_name ?? 'Không còn sinh viên', classCode: classes.get(item.class_id) ?? item.class_id, present: 0, late: 0, absent: 0 }
      if (item.status === 'Có mặt') row.present += 1
      else if (item.status === 'Đi trễ') row.late += 1
      else row.absent += 1
      rows.set(item.student_id, row)
    }
    return [...rows.values()].map((row) => ({ ...row, total: row.present + row.late + row.absent, rate: rate(row.present, row.late, row.present + row.late + row.absent) })).sort((a, b) => a.rate - b.rate || a.code.localeCompare(b.code))
  }, [data, records])

  function exportRecords() {
    if (!data) return
    const students = new Map(data.students.map((item) => [item.id, item]))
    const classes = new Map(data.classes.map((item) => [item.id, item.code]))
    const courses = new Map(data.courses.map((item) => [item.id, `${item.code} — ${item.name}`]))
    download('bao-cao-diem-danh.csv', [['MSSV', 'Họ tên', 'Lớp', 'Môn học', 'Ngày học', 'Giờ điểm danh', 'Trạng thái', 'Phương thức'], ...records.map((item) => [students.get(item.student_id)?.student_code ?? item.student_id, students.get(item.student_id)?.full_name ?? '', classes.get(item.class_id) ?? item.class_id, courses.get(item.course_id) ?? item.course_id, item.date, item.attendance_time ?? '', item.status, item.method])])
    setNotice({ type: 'success', message: `Đã xuất ${records.length} bản ghi theo bộ lọc hiện tại.` })
  }

  function exportStudents() {
    download('chuyen-can-theo-sinh-vien.csv', [['MSSV', 'Họ tên', 'Lớp', 'Có mặt', 'Đi trễ', 'Vắng', 'Tổng lượt', 'Tỷ lệ tham gia (%)'], ...perStudent.map((row) => [row.code, row.name, row.classCode, row.present, row.late, row.absent, row.total, row.rate])])
    setNotice({ type: 'success', message: `Đã xuất chuyên cần của ${perStudent.length} sinh viên.` })
  }

  const cards = [
    { label: 'Buổi có điểm danh', value: summary.sessions, icon: CalendarRange, tone: 'blue' },
    { label: 'Tổng lượt', value: summary.total, icon: FileSpreadsheet, tone: 'violet' },
    { label: 'Có mặt', value: summary.present, icon: UserCheck, tone: 'green' },
    { label: 'Đi trễ', value: summary.late, icon: Clock3, tone: 'amber' },
    { label: 'Vắng', value: summary.absent, icon: UserX, tone: 'red' },
    { label: 'Tỷ lệ tham gia', value: `${summary.rate}%`, icon: BarChart3, tone: 'cyan' },
  ] as const

  return <div className="reports-page">
    <ActionNotice notice={notice} />
    <section className="page-intro"><div><h2>Báo cáo thống kê</h2><p>Thống kê theo lớp, môn, buổi học và khoảng ngày từ bản ghi trong database. Tỷ lệ tham gia = (Có mặt + Đi trễ) / tổng lượt.</p></div><div className="page-actions"><button className="button button--secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={17} />Tải lại</button><button className="button button--secondary" disabled={!perStudent.length} onClick={exportStudents}><UsersRound size={17} />Xuất theo sinh viên</button><button className="button button--primary" disabled={!records.length} onClick={exportRecords}><Download size={17} />Xuất bản ghi</button></div></section>
    <section className="report-filter-bar"><AttendanceFilters data={data} filter={filter} onChange={setFilter} /></section>
    {error ? <section className="management-readonly-note"><ShieldAlert size={18} />{error}</section> : <>
      <section className="report-stat-grid">{cards.map((card) => <article className={`stat-card stat-card--${card.tone}`} key={card.label}><div className="stat-card__icon"><card.icon size={21} /></div><div><p>{card.label}</p><strong>{loading ? '—' : card.value}</strong><span>Theo bộ lọc hiện tại</span></div></article>)}</section>
      <section className="history-table-card"><div className="attendance-table-heading"><div><h3>Chuyên cần theo sinh viên</h3><p>Sắp xếp tỷ lệ thấp lên đầu; dưới {LOW_RATE}% được tô đỏ.</p></div></div><div className="table-scroll">{perStudent.length ? <table className="management-table"><thead><tr><th>MSSV</th><th>Họ tên</th><th>Lớp</th><th>Có mặt</th><th>Đi trễ</th><th>Vắng</th><th>Tổng lượt</th><th>Tỷ lệ tham gia</th></tr></thead><tbody>{perStudent.map((row) => <tr key={row.id}><td>{row.code}</td><td className="course-cell">{row.name}</td><td>{row.classCode}</td><td>{row.present}</td><td>{row.late}</td><td>{row.absent}</td><td>{row.total}</td><td className={`rate-cell ${row.rate < LOW_RATE ? 'rate-cell--low' : ''}`}>{row.rate}%</td></tr>)}</tbody></table> : <EmptyState message="Không có bản ghi điểm danh trong phạm vi đã chọn." />}</div></section>
      <section className="report-export-note"><FileSpreadsheet size={20} /><div><strong>Xuất CSV dữ liệu thật</strong><span>Cả hai tệp CSV áp dụng đúng bộ lọc đang chọn. Lượt Vắng được tạo khi kết thúc buổi học hoặc ghi nhận thủ công.</span></div></section>
    </>}
  </div>
}
