import { type CareState, useLiveAlerts } from '@/lib/care'
import { useI18n } from '@/lib/i18n'
import { symbolOf } from './careSymbols'

/** The alerts that hold now, for a second screen. No colour on its own, nothing moves, nothing asks for a click. */
export function CareAlerts() {
  const { t } = useI18n()
  const { connected, board } = useLiveAlerts()
  const state: CareState = !connected ? 'lost' : (board?.state ?? 'absent')
  const alerts = connected ? (board?.alerts ?? []) : []

  return (
    <section aria-labelledby="care-alerts-title" className="flex flex-col gap-4">
      <h1 id="care-alerts-title" className="text-2xl font-semibold">{t('care.screen.title')}</h1>
      <p role="status" className="text-lg">{t(`care.screen.state.${state}`)}</p>
      <ul aria-live="polite" aria-relevant="additions" className="flex flex-col gap-3">
        {alerts.map((alert) => {
          const Symbol = symbolOf(alert.alert)
          return (
            <li key={alert.id} data-alert={alert.alert}
              className="flex items-center gap-4 rounded-xl border-2 border-foreground bg-card p-4 text-3xl font-semibold text-card-foreground">
              <Symbol aria-hidden className="size-10 shrink-0" />
              <span>{t(`care.alert.${alert.alert}`, { count: alert.params.count ?? '' })}</span>
              {alert.side !== 'both' && <span className="ml-auto text-2xl">{t(`care.screen.side.${alert.side}`)}</span>}
            </li>
          )
        })}
      </ul>
      {state === 'playing' && alerts.length === 0 && <p className="text-lg">{t('care.screen.none')}</p>}
    </section>
  )
}
