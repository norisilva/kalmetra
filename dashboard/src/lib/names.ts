import type { Car, Session } from 'kalmetra-sdk'
import { gap, lapTime } from './format'
import type { Translate } from './i18n'

export function sessionName(t: Translate, session: Session): string {
  return session.session_type
    ? t.nameOf(`${session.game}.session_type`, session.session_type)
    : t(`dashboard.category.${session.category ?? 'unknown'}`)
}

export function trackName(t: Translate, session: Session): string {
  return session.track ? t.nameOf(`${session.game}.track`, session.track) : '—'
}

export function sessionFacts(t: Translate, session: Session): string[] {
  const extras = Object.entries(session.extras)
    .filter(([name]) => t.has(`${session.game}.extra.${name}`))
    .map(([name, value]) => t(`${session.game}.extra.${name}`, { value: t.nameOf(`${session.game}.${name}`, value) }))
  return [
    ...(session.online === null ? [] : [t(session.online ? 'dashboard.session.online' : 'dashboard.session.offline')]),
    t(session.finished ? 'dashboard.session.finished' : 'dashboard.session.unfinished'),
    ...extras,
    ...(session.part > 1 ? [t('dashboard.session.part', { part: session.part })] : []),
  ]
}

const withPenalty = (car: Car) => (car.total_time_ms ?? 0) + (car.penalty_ms ?? 0)

export function raceTime(t: Translate, car: Car, winner: Car | null): string {
  if (car.total_time_ms === null) return lapTime(null)
  if (winner === null || winner.total_time_ms === null || car === winner) return lapTime(car.total_time_ms)
  const lapsDown = (winner.laps_completed ?? 0) - (car.laps_completed ?? 0)
  if (car.laps_completed !== null && winner.laps_completed !== null && lapsDown > 0) {
    return lapsDown === 1 ? t('dashboard.gap.lap') : t('dashboard.gap.laps', { count: lapsDown })
  }
  return gap(withPenalty(car) - withPenalty(winner))
}

export function bestLapGap(best: number | null, fastest: number | null): string {
  if (!best || !fastest || best === fastest) return lapTime(best)
  return gap(best - fastest)
}

export function driverName(t: Translate, car: Car): string {
  if (car.is_player) return t('dashboard.you')
  return car.driver_name ?? t('dashboard.car', { index: car.car_index })
}
