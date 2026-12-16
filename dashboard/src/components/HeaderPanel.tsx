import { X } from 'lucide-react'
import { type KeyboardEvent, type ReactNode, useEffect, useRef } from 'react'
import { cn } from '@/lib/utils'
import { Button } from './ui/button'

/** The panel that drops below the header, with its close button. It stays inside the window and scrolls by itself.
 *  A dialog takes the keyboard as it opens, closes with Escape and gives the keyboard back to its button. */
export function HeaderPanel({ role, label, closeLabel, onClose, className, children }: {
  role: 'dialog' | 'status' | 'alert'
  label?: string
  closeLabel: string
  onClose: () => void
  className?: string
  children: ReactNode
}) {
  const panel = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (role !== 'dialog') return
    const button = document.activeElement
    panel.current?.focus()
    return () => { if (button instanceof HTMLElement) button.focus() }
  }, [role])
  const closeWithEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose() }

  return (
    <div ref={panel} role={role} aria-label={label} tabIndex={role === 'dialog' ? -1 : undefined} onKeyDown={closeWithEscape}
      className={cn('outline-none absolute right-4 top-full z-20 mt-2 flex max-h-[calc(100dvh-8.5rem)] gap-2 overflow-y-auto overscroll-contain rounded-xl border bg-card p-4 text-sm shadow-lg', className)}>
      <div className="flex min-w-0 flex-1 flex-col gap-3">{children}</div>
      <Button variant="ghost" size="icon" className="sticky top-0 -mr-2 -mt-2 shrink-0 bg-card" aria-label={closeLabel} onClick={onClose}>
        <X />
      </Button>
    </div>
  )
}
