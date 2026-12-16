import { Check, Volume2 } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { care, type CareProfile, CareRefused, type CarePreferences as Preferences, profileOf, withProfile } from '@/lib/care'
import { useI18n } from '@/lib/i18n'
import { HeaderPanel } from './HeaderPanel'
import { Button } from './ui/button'

type Status = { state: 'loading' } | { state: 'editing' } | { state: 'saving' } | { state: 'saved' }
  | { state: 'refused'; message: string } | { state: 'unavailable' }
type Loaded = { preferences: Preferences; alerts: string[]; profiles: CareProfile[] }

const REPEATS = [0, 1, 1.5, 2, 3, 5]  // seconds
const BREAKS = [30, 45, 60, 90, 120, 180]  // minutes
const withCurrent = (offered: number[], current: number) => [...new Set([...offered, current])].sort((a, b) => a - b)

/** How the driver wants the alerts: a profile to start from, and each choice on its own. */
export function CarePreferences() {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [status, setStatus] = useState<Status>({ state: 'loading' })

  const show = async () => {
    setOpen(true)
    setStatus({ state: 'loading' })
    try {
      const [preferences, alerts, profiles] = await Promise.all([care.preferences(), care.alertNames(), care.profiles()])
      setLoaded({ preferences, alerts, profiles })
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
    <div>
      <Button variant="ghost" size="sm" aria-label={t('care.prefs.open')} aria-expanded={open} onClick={open ? () => setOpen(false) : show}>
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

function Form({ preferences, alerts, profiles, status, onChange, onSave }: Loaded & {
  status: Status
  onChange: (changed: Partial<Preferences>) => void
  onSave: (event: FormEvent) => void
}) {
  const { t, language } = useI18n()
  const chosen = profileOf(preferences, profiles)
  const number = new Intl.NumberFormat(language)
  const toggle = (alert: string, plays: boolean) =>
    onChange({ muted: plays ? preferences.muted.filter((name) => name !== alert) : [...preferences.muted, alert] })

  return (
    <form className="flex flex-col gap-3" onSubmit={onSave}>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={preferences.enabled} onChange={(event) => onChange({ enabled: event.target.checked })} />
        {t('care.prefs.enabled')}
      </label>
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 font-medium">{t('care.prefs.profile')}</legend>
        {/* Buttons, not radios: there the arrow keys would choose, and replace the choices not saved yet, on the way. */}
        {profiles.map((profile) => (
          <button key={profile.name} type="button" aria-pressed={chosen === profile.name}
            aria-label={t(`care.profile.${profile.name}`)} aria-describedby={`care-profile-${profile.name}`}
            className="flex items-start gap-2 rounded-md border p-2 text-left hover:bg-accent aria-pressed:border-foreground"
            onClick={() => onChange(withProfile(preferences, profile))}>
            <Check aria-hidden className={`mt-0.5 size-4 shrink-0 ${chosen === profile.name ? '' : 'invisible'}`} />
            <span>
              {t(`care.profile.${profile.name}`)}
              <span id={`care-profile-${profile.name}`} className="block text-muted-foreground">
                {t(`care.profile.${profile.name}.about`)}
              </span>
            </span>
          </button>
        ))}
        <p role="status" className="text-sm text-muted-foreground">{chosen === null ? t('care.prefs.profile.own') : ''}</p>
      </fieldset>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={preferences.sound} onChange={(event) => onChange({ sound: event.target.checked })} />
        {t('care.prefs.sound')}
      </label>
      <label className="flex flex-col gap-1">
        {t('care.prefs.volume', { volume: preferences.volume })}
        <input type="range" min={0} max={100} step={1} value={preferences.volume}
          onChange={(event) => onChange({ volume: event.target.valueAsNumber })} />
      </label>
      <label className="flex flex-col gap-1">
        {t('care.prefs.repeat')}
        <select className="h-9 rounded-md border bg-card px-2" value={preferences.car_alongside_repeat}
          onChange={(event) => onChange({ car_alongside_repeat: Number(event.target.value) })}>
          {withCurrent(REPEATS, preferences.car_alongside_repeat).map((seconds) => (
            <option key={seconds} value={seconds}>
              {seconds === 0 ? t('care.prefs.repeat.once') : t('care.prefs.repeat.every', { seconds: number.format(seconds) })}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1">
        {t('care.prefs.break')}
        <select className="h-9 rounded-md border bg-card px-2" value={preferences.break_every}
          onChange={(event) => onChange({ break_every: Number(event.target.value) })}>
          {withCurrent(BREAKS, preferences.break_every).map((minutes) => (
            <option key={minutes} value={minutes}>{t('care.prefs.break.every', { minutes })}</option>
          ))}
        </select>
      </label>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={preferences.large_text} onChange={(event) => onChange({ large_text: event.target.checked })} />
        {t('care.prefs.large_text')}
      </label>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={preferences.read_out} onChange={(event) => onChange({ read_out: event.target.checked })} />
        {t('care.prefs.read_out')}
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
