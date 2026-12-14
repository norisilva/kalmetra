import { describe, expect, it } from 'vitest'
import { parseRoute, sessionHref } from './route'

describe('routes', () => {
  it('opens the session list by default', () => {
    expect(parseRoute('')).toEqual({ page: 'sessions' })
    expect(parseRoute('#/')).toEqual({ page: 'sessions' })
    expect(parseRoute('#/nowhere')).toEqual({ page: 'sessions' })
  })

  it('opens the list when the address is malformed', () => {
    expect(parseRoute('#/sessions/%')).toEqual({ page: 'sessions' })
  })

  it('opens one session by its id', () => {
    const id = 'f1_25.bc669339a25c924e.1797181509250'
    expect(parseRoute(sessionHref(id))).toEqual({ page: 'session', id })
  })
})
