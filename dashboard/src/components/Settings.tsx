import { KalmetraApiError, type KalmetraGame, type KalmetraSettings } from 'kalmetra-sdk'
import { Settings as SettingsIcon, X } from 'lucide-react'
import { type FormEvent, useId, useState } from 'react'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { Button } from './ui/button'

type Status = { state: 'loading' } | { state: 'editing' } | { state: 'saving' } | { state: 'saved' }
  | { state: 'refused'; message: string } | { state: 'unavailable' }
type Loaded = { settings: KalmetraSettings; game: KalmetraGame }

/** Kalmetra's settings: alone or alongside another program, and whether it sets the game up itself. */
export function Settings() {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [status, setStatus] = useState<Status>({ state: 'loading' })

  const show = async () => {
    setOpen(true)
    setStatus({ state: 'loading' })
    try {
      const [settings, game] = await Promise.all([api.settings(), api.recordedGame()])
      setLoaded({ settings, game })
      setStatus({ state: 'editing' })
    } catch {
      setStatus({ state: 'unavailable' })
    }
  }

  const save = async (event: FormEvent) => {
    event.preventDefault()
    if (loaded === null || status.state === 'saving') return
    setStatus({ state: 'saving' })
    try {
      const settings = await api.changeSettings(loaded.settings)
      setLoaded({ ...loaded, settings })
      setStatus({ state: 'saved' })
    } catch (failure) {
      setStatus(failure instanceof KalmetraApiError ? { state: 'refused', message: failure.message } : { state: 'unavailable' })
    }
  }

  const change = (changed: Partial<KalmetraSettings>) => {
    setLoaded((current) => (current === null ? current : { ...current, settings: { ...current.settings, ...changed } }))
    setStatus((current) => (current.state === 'saving' ? current : { state: 'editing' }))
  }

  return (
    <div className="relative">
      <Button variant="ghost" size="sm" aria-label={t('dashboard.settings.open')} onClick={open ? () => setOpen(false) : show}>
        <SettingsIcon />
        <span className="hidden md:inline">{t('dashboard.settings.open')}</span>
      </Button>
      {open && (
        <div role="dialog" aria-label={t('dashboard.settings.open')}
          className="absolute right-0 top-full z-20 mt-2 flex w-[min(30rem,92vw)] gap-2 rounded-xl border bg-card p-4 text-sm shadow-lg">
          <div className="flex min-w-0 flex-1 flex-col gap-3">
            {status.state === 'unavailable' && <p role="status">{t('dashboard.settings.unavailable')}</p>}
            {loaded !== null && <Form {...loaded} status={status} onChange={change} onSave={save} />}
          </div>
          <Button variant="ghost" size="icon" className="-mr-2 -mt-2 shrink-0" aria-label={t('dashboard.settings.close')}
            onClick={() => setOpen(false)}>
            <X />
          </Button>
        </div>
      )}
    </div>
  )
}

function Form({ settings, game, status, onChange, onSave }: Loaded & {
  status: Status
  onChange: (changed: Partial<KalmetraSettings>) => void
  onSave: (event: FormEvent) => void
}) {
  const { t } = useI18n()
  const gameNote = useId()
  const together = settings.forward_port !== null
  // The other program keeps the game's usual port, so nothing changes on its side; Kalmetra takes the next one.
  const joinAnotherProgram = () => onChange({ telemetry_port: game.default_port + 1, forward_port: game.default_port })
  const goAlone = () => onChange({ telemetry_port: settings.forward_port ?? settings.telemetry_port, forward_port: null })

  return (
    <form className="flex flex-col gap-3" onSubmit={onSave}>
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 font-medium">{t('dashboard.settings.receive')}</legend>
        <label className="flex items-start gap-2">
          <input type="radio" name="receive" checked={!together} onChange={goAlone} className="mt-1" />
          {t('dashboard.settings.alone')}
        </label>
        <label className="flex items-start gap-2">
          <input type="radio" name="receive" checked={together} onChange={joinAnotherProgram} className="mt-1" />
          {t('dashboard.settings.together')}
        </label>
      </fieldset>
      <Port label={t('dashboard.settings.telemetry_port')} value={settings.telemetry_port}
        onChange={(port) => onChange({ telemetry_port: port })} />
      {together && (
        <>
          <Port label={t('dashboard.settings.forward_port')} value={settings.forward_port ?? game.default_port}
            onChange={(port) => onChange({ forward_port: port })} />
          <p className="text-muted-foreground">{t('dashboard.settings.together_note')}</p>
        </>
      )}
      {game.can_configure && (
        <div className="flex flex-col gap-1">
          <label className="flex items-start gap-2">
            <input type="checkbox" checked={settings.configure_game} className="mt-1" aria-describedby={gameNote}
              onChange={(event) => onChange({ configure_game: event.target.checked })} />
            {t(`${game.id}.settings.configure_game`)}
          </label>
          <p id={gameNote} className="pl-6 text-muted-foreground">{t('dashboard.settings.configure_game_note')}</p>
        </div>
      )}
      {!(game.can_configure && settings.configure_game) && (
        <p className="rounded-md bg-muted p-2">{t(`${game.id}.settings.manual`, { port: settings.telemetry_port })}</p>
      )}
      <div className="flex items-center gap-3">
        <Button type="submit" size="sm" disabled={status.state === 'saving'}>{t('dashboard.settings.save')}</Button>
        {status.state === 'saved' && <p role="status">{t('dashboard.settings.saved')}</p>}
        {status.state === 'refused' && <p role="alert">{status.message}</p>}
      </div>
    </form>
  )
}

function Port({ label, value, onChange }: { label: string; value: number; onChange: (port: number) => void }) {
  return (
    <label className="flex flex-col gap-1">
      {label}
      <input type="number" min={1} max={65535} step={1} required value={value}
        onChange={(event) => onChange(event.target.valueAsNumber)}
        className="h-9 w-32 rounded-md border bg-background px-2" />
    </label>
  )
}
