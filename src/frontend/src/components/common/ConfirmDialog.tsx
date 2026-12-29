import { AlertTriangle } from 'lucide-react'
import type { ReactNode } from 'react'
import { Modal } from './Modal'

type ConfirmDialogProps = {
  title: string
  message: string
  confirmLabel?: string
  error?: string
  onConfirm: () => void
  onClose: () => void
  children?: ReactNode
}

export function ConfirmDialog({
  title,
  message,
  confirmLabel = 'Xóa',
  error,
  onConfirm,
  onClose,
  children,
}: ConfirmDialogProps) {
  return (
    <Modal title={title} onClose={onClose}>
      <div className="confirm-dialog">
        <div className="confirm-icon"><AlertTriangle size={23} /></div>
        <p>{message}</p>
        {children}
        {error && <p className="confirm-dialog__error" role="alert">{error}</p>}
        <div className="form-actions">
          <button className="button button--secondary" type="button" onClick={onClose}>Hủy</button>
          <button className="button button--danger" type="button" onClick={onConfirm}>{confirmLabel}</button>
        </div>
      </div>
    </Modal>
  )
}
