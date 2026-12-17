import { type CareState, useLiveAlerts, useReading } from '@/lib/care'
import { useI18n } from '@/lib/i18n'
import { symbolOf } from './careSymbols'

/** A car alongside takes the half of the screen it is on. */
const PLACES: Record<string, string> = { left: 'self-start w-1/2', right: 'self-end w-1/2', both: 'self-stretch' }

/** The alerts that hold now, for a second screen. No colour on its own, nothing moves, nothing asks for a click. */
export function CareAlerts() {
  const { t } = useI18n()
  const { connected, board } = useLiveAlerts()
  const { large_text: large, read_out: readOut } = useReading(connected)
  const state: CareState = !connected ? 'lost' : (board?.state ?? 'absent')
  const alerts = connected ? (board?.alerts ?? []) : []

  return (
    <section aria-labelledby="care-alerts-title" className="flex flex-col gap-4">
      <h1 id="care-alerts-title" className="text-2xl font-semibold">{t('care.screen.title')}</h1>
      <p role="status" className="text-lg">{t(`care.screen.state.${state}`)}</p>
      <ul aria-live={readOut ? 'polite' : 'off'} aria-relevant="additions" className="flex flex-col gap-3">
        {alerts.map((alert) => {
          const Symbol = symbolOf(alert.alert, alert.side)
          const beside = alert.alert === 'car_alongside'
          // A car that stays only beeps again: with its id for a key, each beep would be read out.
          const key = beside ? `${alert.alert} ${alert.side}` : alert.id
          return (
            <li key={key} data-alert={alert.alert} data-side={beside ? alert.side : undefined}
              className={`flex items-center gap-4 rounded-xl border-2 border-foreground bg-card p-4 font-semibold text-card-foreground ${large ? 'text-5xl' : 'text-3xl'} ${beside ? PLACES[alert.side] : ''}`}>
              <Symbol aria-hidden className={`shrink-0 ${large ? 'size-16' : 'size-10'}`} />
              <div className="flex min-w-0 flex-1 flex-wrap items-baseline justify-between gap-x-4">
                <span>{t(`care.alert.${alert.alert}`, { count: alert.params.count ?? '' })}</span>
                {(beside || alert.side !== 'both') && <span className={large ? 'text-4xl' : 'text-2xl'}>{t(`care.screen.side.${alert.side}`)}</span>}
              </div>
            </li>
          )
        })}
      </ul>
      {state === 'playing' && alerts.length === 0 && <p className="text-lg">{t('care.screen.none')}</p>}
    </section>
  )
}
