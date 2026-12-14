import type { Update } from 'kalmetra-sdk'
import { CircleArrowUp, X } from 'lucide-react'
import { useState } from 'react'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { Button } from './ui/button'

type Answer = { state: 'checking' } | { state: 'found'; update: Update } | { state: 'failed' }

/** Asks GitHub, through `kalmetra api`, only when pressed. Never installs anything. */
export function UpdateCheck() {
  const { t } = useI18n()
  const [answer, setAnswer] = useState<Answer | null>(null)

  const check = async () => {
    setAnswer({ state: 'checking' })
    try {
      setAnswer({ state: 'found', update: await api.checkUpdate() })
    } catch {
      setAnswer({ state: 'failed' })
    }
  }

  return (
    <div className="relative">
      <Button variant="ghost" size="sm" aria-label={t('dashboard.update.check')} title={t('dashboard.update.privacy')}
        disabled={answer?.state === 'checking'} onClick={check}>
        <CircleArrowUp />
        <span className="hidden md:inline">{t('dashboard.update.check')}</span>
      </Button>
      {answer !== null && answer.state !== 'checking' && (
        <div role="status" className="absolute right-0 top-full z-20 mt-2 flex w-[min(28rem,90vw)] gap-2 rounded-xl border bg-card p-4 text-sm shadow-lg">
          <div className="flex min-w-0 flex-1 flex-col gap-3">
            {answer.state === 'failed' ? <p>{t('dashboard.update.unavailable')}</p> : <Found update={answer.update} />}
          </div>
          <Button variant="ghost" size="icon" className="-mr-2 -mt-2 shrink-0" aria-label={t('dashboard.update.close')}
            onClick={() => setAnswer(null)}>
            <X />
          </Button>
        </div>
      )}
    </div>
  )
}

function Found({ update }: { update: Update }) {
  const { t } = useI18n()
  if (!update.newer) return <p>{t('dashboard.update.newest', { current: update.current_version })}</p>
  const page = update.release_url?.startsWith('https://') ? update.release_url : null
  return (
    <>
      <p className="font-medium">
        {t('dashboard.update.available', { latest: update.latest_version ?? '', current: update.current_version })}
      </p>
      {update.notes && (
        <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded-md bg-muted p-2 font-sans text-muted-foreground">{update.notes}</pre>
      )}
      {page && <a href={page} target="_blank" rel="noreferrer" className="text-primary underline underline-offset-4">{t('dashboard.update.page')}</a>}
      {update.upgrade_command === null ? <p>{t('dashboard.update.installer')}</p> : (
        <>
          <p>{t('dashboard.update.how')}</p>
          <code className="select-all break-all rounded-md bg-muted px-2 py-1 font-mono">{update.upgrade_command}</code>
        </>
      )}
    </>
  )
}
