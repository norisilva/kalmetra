const NO_VALUE = '—'

export function lapTime(milliseconds: number | null): string {
  if (!milliseconds) return NO_VALUE
  const minutes = Math.floor(milliseconds / 60_000)
  const seconds = ((milliseconds % 60_000) / 1000).toFixed(3)
  return minutes ? `${minutes}:${seconds.padStart(6, '0')}` : seconds
}

export function duration(milliseconds: number): string {
  const total = Math.round(milliseconds / 1000)
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const seconds = String(total % 60).padStart(2, '0')
  return hours ? `${hours}:${String(minutes).padStart(2, '0')}:${seconds}` : `${minutes}:${seconds}`
}

export function gap(milliseconds: number): string {
  return `${milliseconds < 0 ? '-' : '+'}${(Math.abs(milliseconds) / 1000).toFixed(3)}`
}

export function dateTime(iso: string, language: string): string {
  return new Intl.DateTimeFormat(language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso))
}

export function orDash(value: number | string | null): string {
  return value === null ? NO_VALUE : String(value)
}
