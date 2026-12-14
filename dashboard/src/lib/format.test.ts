import { describe, expect, it } from 'vitest'
import { dateTime, duration, gap, lapTime } from './format'

describe('gap', () => {
  it('shows the sign of the difference', () => {
    expect(gap(1500)).toBe('+1.500')
    expect(gap(-12345)).toBe('-12.345')
  })
})

describe('lapTime', () => {
  it('shows minutes, seconds and milliseconds', () => {
    expect(lapTime(91234)).toBe('1:31.234')
    expect(lapTime(60000)).toBe('1:00.000')
  })

  it('drops the minutes under a minute', () => {
    expect(lapTime(30105)).toBe('30.105')
  })

  it('shows a dash when there is no time', () => {
    expect(lapTime(null)).toBe('—')
    expect(lapTime(0)).toBe('—')
  })
})

describe('duration', () => {
  it('shows minutes and seconds, with hours only when needed', () => {
    expect(duration(1_338_000)).toBe('22:18')
    expect(duration(3_725_000)).toBe('1:02:05')
  })
})

describe('dateTime', () => {
  it('follows the language', () => {
    const iso = '2026-12-13T17:05:09.250Z'
    expect(dateTime(iso, 'pt-BR')).toBe(new Intl.DateTimeFormat('pt-BR', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso)))
  })
})
