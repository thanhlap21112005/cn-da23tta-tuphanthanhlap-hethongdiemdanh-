import { Construction } from 'lucide-react'

type PagePlaceholderProps = {
  title: string
  description: string
}

export function PagePlaceholder({ title, description }: PagePlaceholderProps) {
  return (
    <section className="page-placeholder" aria-labelledby="placeholder-title">
      <div className="placeholder-icon">
        <Construction size={26} />
      </div>
      <span className="eyebrow">PHASE 2 · KHUNG GIAO DIỆN</span>
      <h2 id="placeholder-title">{title}</h2>
      <p>{description}</p>
      <div className="placeholder-note">
        Nội dung của trang sẽ được bổ sung bằng mock data ở phase tiếp theo.
      </div>
    </section>
  )
}
