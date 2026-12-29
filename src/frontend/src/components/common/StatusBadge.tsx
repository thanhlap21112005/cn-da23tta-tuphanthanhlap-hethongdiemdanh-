import type { ReactNode } from 'react'

type BadgeTone = 'green' | 'amber' | 'red' | 'blue' | 'gray'

export function StatusBadge({ children, tone = 'gray' }: { children: ReactNode; tone?: BadgeTone }) {
  return <span className={`status-badge status-badge--${tone}`}>{children}</span>
}
