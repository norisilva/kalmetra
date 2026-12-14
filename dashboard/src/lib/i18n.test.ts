import { describe, expect, it } from 'vitest'
import { translator } from './i18n'

const t = translator({
  'dashboard.position': 'P{position}',
  'f1_25.track.jeddah': 'Jeddah',
})

describe('translator', () => {
  it('fills the parameters of a message', () => {
    expect(t('dashboard.position', { position: 2 })).toBe('P2')
  })

  it('shows the key of a missing message', () => {
    expect(t('dashboard.missing')).toBe('dashboard.missing')
  })

  it('names a game code, or shows the code when it has no name', () => {
    expect(t.nameOf('f1_25.track', 'jeddah')).toBe('Jeddah')
    expect(t.nameOf('f1_25.track', 'track-99')).toBe('track-99')
  })

  it('keeps a placeholder it has no value for', () => {
    expect(t('dashboard.position')).toBe('P{position}')
  })
})
