import { CalendarRange } from 'lucide-react'
import { AttendanceFilter, LiveData, sessionsFor } from '../../services/reports'

/** Shared class → course → session → date-range filter for history and reports. */
export function AttendanceFilters({ data, filter, onChange }: { data: LiveData | null; filter: AttendanceFilter; onChange: (filter: AttendanceFilter) => void }) {
  const classCode = new Map((data?.classes ?? []).map((item) => [item.id, item.code]))
  const sessions = sessionsFor(data?.sessions ?? [], filter)
  return <>
    <select aria-label="Lọc theo lớp" value={filter.classId} onChange={(event) => onChange({ ...filter, classId: event.target.value, sessionId: '' })}><option value="">Tất cả lớp</option>{data?.classes.map((item) => <option key={item.id} value={item.id}>{item.code}</option>)}</select>
    <select aria-label="Lọc theo môn" value={filter.courseId} onChange={(event) => onChange({ ...filter, courseId: event.target.value, sessionId: '' })}><option value="">Tất cả môn</option>{data?.courses.map((item) => <option key={item.id} value={item.id}>{item.code} — {item.name}</option>)}</select>
    <select aria-label="Lọc theo buổi học" value={filter.sessionId} onChange={(event) => onChange({ ...filter, sessionId: event.target.value })}><option value="">Tất cả buổi học</option>{sessions.map((item) => <option key={item.id} value={item.id}>{item.date} · {item.start_time.slice(0, 5)} · {classCode.get(item.class_id) ?? item.class_id}</option>)}</select>
    <label className="date-range"><CalendarRange size={16} /><input type="date" aria-label="Từ ngày" value={filter.from} onChange={(event) => onChange({ ...filter, from: event.target.value })} /><span>đến</span><input type="date" aria-label="Đến ngày" value={filter.to} onChange={(event) => onChange({ ...filter, to: event.target.value })} /></label>
  </>
}
