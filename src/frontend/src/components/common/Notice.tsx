import { CircleCheck, CircleX } from 'lucide-react'

export type Notice = { type: 'success' | 'error'; message: string }

export function ActionNotice({ notice }: { notice: Notice | null }) {
  if (!notice) return null
  const Icon = notice.type === 'success' ? CircleCheck : CircleX
  return <div className={`action-notice action-notice--${notice.type}`}><Icon size={18} />{notice.message}</div>
}
