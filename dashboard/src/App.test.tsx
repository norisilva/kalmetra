import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { fakeApi, requestedUrls } from './test-api'
import { ENGLISH, PORTUGUESE, RACE } from './test-data'

const API = {
  '/v1/locales': { languages: ['en', 'pt-BR'], default: 'pt-BR' },
  '/v1/locales/en': { language: 'en', messages: ENGLISH },
  '/v1/locales/pt-BR': { language: 'pt-BR', messages: PORTUGUESE },
  '/v1/sessions': { sessions: [RACE], total: 1, limit: 50, offset: 0 },
}

describe('App', () => {
  beforeEach(() => {
    localStorage.clear()
    window.location.hash = ''
  })

  it("starts in the language Kalmetra runs in", async () => {
    fakeApi(API)

    render(<App />)

    expect(await screen.findByRole('heading', { name: 'Sessões' })).toBeInTheDocument()
  })

  it('never checks for a new version on its own', async () => {
    const fetchMock = fakeApi(API)

    render(<App />)
    await screen.findByRole('heading', { name: 'Sessões' })

    expect(screen.getByRole('button', { name: 'Procurar versão nova' })).toBeInTheDocument()
    expect(requestedUrls(fetchMock).map((url) => url.pathname)).not.toContain('/v1/update')
  })

  it('switches language and remembers it', async () => {
    fakeApi(API)
    render(<App />)
    await screen.findByRole('heading', { name: 'Sessões' })

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Idioma' }), 'en')

    expect(await screen.findByRole('heading', { name: 'Sessions' })).toBeInTheDocument()
    expect(localStorage.getItem('kalmetra.language')).toBe('en')
  })

  it('opens a session from its address', async () => {
    fakeApi({ ...API, [`/v1/sessions/${RACE.id}`]: { ...RACE, cars: [] }, [`/v1/sessions/${RACE.id}/laps`]: { laps: [] } })
    window.location.hash = `#/sessions/${encodeURIComponent(RACE.id)}`

    render(<App />)

    expect(await screen.findByRole('heading', { name: 'Jeddah' })).toBeInTheDocument()
  })

  it('moves from one session to another without mixing them', async () => {
    const OTHER = { ...RACE, id: 'f1_25.other.1', track: 'miami' }
    fakeApi({ ...API,
      [`/v1/sessions/${RACE.id}`]: { ...RACE, cars: [] }, [`/v1/sessions/${RACE.id}/laps`]: { laps: [] },
      [`/v1/sessions/${OTHER.id}`]: { ...OTHER, cars: [] }, [`/v1/sessions/${OTHER.id}/laps`]: { laps: [] } })
    window.location.hash = `#/sessions/${encodeURIComponent(RACE.id)}`
    render(<App />)
    await screen.findByRole('heading', { name: 'Jeddah' })

    act(() => {
      window.location.hash = `#/sessions/${encodeURIComponent(OTHER.id)}`
      window.dispatchEvent(new HashChangeEvent('hashchange'))
    })

    expect(screen.queryByRole('heading', { name: 'Jeddah' })).not.toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Miami' })).toBeInTheDocument()
  })

  it('explains in English when the API cannot be reached, and tries again', async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)

    expect(await screen.findByText(ENGLISH['dashboard.error'])).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(fetchMock.mock.calls.length).toBeGreaterThan(1)
  })

  it('switches between dark and light themes', async () => {
    fakeApi(API)
    render(<App />)
    await screen.findByRole('heading', { name: 'Sessões' })
    const wasDark = document.documentElement.classList.contains('dark')

    await userEvent.click(screen.getByRole('button', { name: wasDark ? 'Tema claro' : 'Tema escuro' }))

    expect(document.documentElement.classList.contains('dark')).toBe(!wasDark)
  })
})
