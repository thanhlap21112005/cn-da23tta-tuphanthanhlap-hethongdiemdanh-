import { SearchX } from 'lucide-react'

export function EmptyState({ message = 'Không tìm thấy dữ liệu phù hợp.' }: { message?: string }) {
  return (
    <div className="empty-state">
      <SearchX size={27} />
      <p>{message}</p>
      <span>Hãy điều chỉnh từ khóa tìm kiếm hoặc bộ lọc.</span>
    </div>
  )
}
