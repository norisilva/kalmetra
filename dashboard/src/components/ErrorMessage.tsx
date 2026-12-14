import { KalmetraApiError } from 'kalmetra-sdk'
import { useI18n } from '@/lib/i18n'
import { Button } from './ui/button'

export function ErrorMessage({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const { t } = useI18n()
  if (error instanceof KalmetraApiError && error.code === 'session-not-found') {
    return <p role="alert" className="py-10 text-center text-muted-foreground">{t('dashboard.session.not_found')}</p>
  }
  return (
    <div role="alert" className="flex flex-col items-center gap-4 py-10 text-center">
      <p className="text-muted-foreground">{t('dashboard.error')}</p>
      <Button variant="outline" onClick={onRetry}>{t('dashboard.retry')}</Button>
    </div>
  )
}
