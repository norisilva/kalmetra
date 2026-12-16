import { Volume2 } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { care, CareRefused, type CarePreferences as Preferences } from '@/lib/care'
import { useI18n } from '@/lib/i18n'
import { HeaderPanel } from './HeaderPanel'
import { Button } from './ui/button'

type Status = { state: 'loading' } | { state: 'editing' } | { state: 'saving' } | { state: 'saved' }
  | { state: 'refused'; message: string } | { state: 'unavailable' }
type Loaded = { preferences: Preferences; alerts: string[] }

/** Whether the alerts play, with sound, how loud, and which of them. */
export function CarePreferences() {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [status, setStatus] = useState<Status>({ state: 'loading' })

  const show = async () => {
    setOpen(true)
    setStatus({ state: 'loading' })
    try {
      const [preferences, alerts] = await Promise.all([care.preferences(), care.alertNames()])
      setLoaded({ preferences, alerts })
      setStatus({ state: 'editing' })
    } catch {
      setStatus({ state: 'unavailable' })
    }
  }

  const change = (changed: Partial<Preferences>) => {
    setLoaded((current) => (current === null ? current : { ...current, preferences: { ...current.preferences, ...changed } }))
    setStatus({ state: 'editing' })
  }

  const save = async (event: FormEvent) => {
    event.preventDefault()
    if (loaded === null || status.state === 'saving') return
    setStatus({ state: 'saving' })
    try {
      await care.save(loaded.preferences)
      setStatus((current) => (current.state === 'saving' ? { state: 'saved' } : current))
    } catch (failure) {
      setStatus(failure instanceof CareRefused ? { state: 'refused', message: failure.message } : { state: 'unavailable' })
    }
  }

  return (
    <div className="relative">
      <Button variant="ghost" size="sm" aria-label={t('care.prefs.open')} onClick={open ? () => setOpen(false) : show}>
        <Volume2 />
        <span className="hidden md:inline">{t('care.prefs.open')}</span>
      </Button>
      {open && (
        <HeaderPanel role="dialog" label={t('care.prefs.open')} closeLabel={t('care.prefs.close')}
          onClose={() => setOpen(false)} className="w-[min(30rem,92vw)]">
          {status.state === 'unavailable' && <p role="status">{t('care.prefs.unavailable')}</p>}
          {loaded !== null && <Form {...loaded} status={status} onChange={change} onSave={save} />}
        </HeaderPanel>
      )}
    </div>
  )
}

function Form({ preferences, alerts, status, onChange, onSave }: Loaded & {
  status: Status
  onChange: (changed: Partial<Preferences>) => void
  onSave: (event: FormEvent) => void
}) {
  const { t } = useI18n()
  const toggle = (alert: string, plays: boolean) =>
    onChange({ muted: plays ? preferences.muted.filter((name) => name !== alert) : [...preferences.muted, alert] })

  return (
    <form className="flex flex-col gap-3" onSubmit={onSave}>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={preferences.enabled} onChange={(event) => onChange({ enabled: event.target.checked })} />
        {t('care.prefs.enabled')}
      </label>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={preferences.sound} onChange={(event) => onChange({ sound: event.target.checked })} />
        {t('care.prefs.sound')}
      </label>
      <label className="flex flex-col gap-1">
        {t('care.prefs.volume', { volume: preferences.volume })}
        <input type="range" min={0} max={100} step={1} value={preferences.volume}
          onChange={(event) => onChange({ volume: event.target.valueAsNumber })} />
      </label>
      <fieldset className="flex flex-col gap-1">
        <legend className="mb-1 font-medium">{t('care.prefs.alerts')}</legend>
        {alerts.map((alert) => (
          <label key={alert} className="flex items-center gap-2">
            <input type="checkbox" checked={!preferences.muted.includes(alert)}
              onChange={(event) => toggle(alert, event.target.checked)} />
            {t(`care.alert.${alert}`, { count: '' }).trim()}
          </label>
        ))}
      </fieldset>
      <div className="flex items-center gap-3">
        <Button type="submit" size="sm" disabled={status.state === 'saving'}>{t('care.prefs.save')}</Button>
        {status.state === 'saved' && <p role="status">{t('care.prefs.saved')}</p>}
        {status.state === 'refused' && <p role="alert">{status.message}</p>}
      </div>
    </form>
  )
}
