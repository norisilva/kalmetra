import type { Lap, SessionWithCars } from 'kalmetra-sdk'

const COLUMNS = ['session_id', 'game', 'track', 'session_type', 'car_index', 'driver', 'team_id', 'is_player', 'lap',
  'lap_time_ms', 'sector1_ms', 'sector2_ms', 'sector3_ms', 'valid', 'top_speed_kmh']

type Value = string | number | boolean | null | undefined

// A spreadsheet runs a cell starting with one of these as a formula.
const FORMULA_START = /^[=+\-@\t\r]/

function asText(value: string | null | undefined): string | null | undefined {
  return value && FORMULA_START.test(value) ? `'${value}` : value
}

function field(value: Value): string {
  if (value === null || value === undefined) return ''
  const text = String(value)
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text
}

/** The laps of a session as CSV (RFC 4180): plain values, so spreadsheets and programs read it alike. */
export function lapsCsv(session: SessionWithCars, laps: Lap[]): string {
  const cars = new Map(session.cars.map((car) => [car.car_index, car]))
  const rows: Value[][] = laps.map((lap) => {
    const car = cars.get(lap.car_index)
    const [sector1, sector2, sector3] = lap.sector_times_ms
    return [session.id, session.game, session.track, session.session_type, lap.car_index, asText(car?.driver_name),
      asText(car?.team), car?.is_player ?? false, lap.lap_number, lap.lap_time_ms, sector1, sector2, sector3, lap.valid,
      lap.top_speed_kmh]
  })
  return [COLUMNS, ...rows].map((row) => row.map(field).join(',')).join('\r\n') + '\r\n'
}

export function lapsFileName(session: SessionWithCars): string {
  const parts = ['kalmetra', session.started_at.slice(0, 10), session.track, session.session_type, 'laps']
  return parts.filter(Boolean).join('-').toLowerCase().replace(/[^a-z0-9-]+/g, '-') + '.csv'
}

export function saveFile(name: string, content: string, type: string): void {
  const url = URL.createObjectURL(new Blob([content], { type }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 0)  // after the click has started the download
}
