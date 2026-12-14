import { X } from 'lucide-react'
import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'
import { Button } from './ui/button'

/** The panel that drops below a header button, with its close button. */
export function HeaderPanel({ role, label, closeLabel, onClose, className, children }: {
  role: 'dialog' | 'status' | 'alert'
  label?: string
  closeLabel: string
  onClose: () => void
  className?: string
  children: ReactNode
}) {
  return (
    <div role={role} aria-label={label}
      className={cn('absolute right-0 top-full z-20 mt-2 flex gap-2 rounded-xl border bg-card p-4 text-sm shadow-lg', className)}>
      <div className="flex min-w-0 flex-1 flex-col gap-3">{children}</div>
      <Button variant="ghost" size="icon" className="-mr-2 -mt-2 shrink-0" aria-label={closeLabel} onClick={onClose}>
        <X />
      </Button>
    </div>
  )
}
