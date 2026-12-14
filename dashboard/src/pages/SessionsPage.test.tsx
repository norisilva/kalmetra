import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '@/lib/i18n'
import { fakeApi, requestedUrls } from '@/test-api'
import { ENGLISH, RACE } from '@/test-data'
import { SessionsPage } from './SessionsPage'

function renderPage() {
  return render(<I18nProvider language="en" messages={ENGLISH}><SessionsPage /></I18nProvider>)
}

describe('SessionsPage', () => {
  it('lists sessions with names in the user language and the player result', async () => {
    fakeApi({ '/v1/sessions': { sessions: [RACE], total: 1, limit: 50, offset: 0 } })

    renderPage()

    const row = (await screen.findByRole('link', { name: /Jeddah/ })).closest('tr')!
    expect(within(row).getByText('Race')).toBeInTheDocument()
    expect(within(row).getByText('P2')).toBeInTheDocument()
    expect(within(row).getByText('1:31.234')).toBeInTheDocument()
    expect(within(row).getByText('22:18')).toBeInTheDocument()
    expect(within(row).getByText('Offline')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Jeddah/ })).toHaveAttribute('href', `#/sessions/${encodeURIComponent(RACE.id)}`)
  })

  it('filters by kind of session and by network, from the first page', async () => {
    const fetchMock = fakeApi({ '/v1/sessions': { sessions: [RACE], total: 1, limit: 50, offset: 0 } })
    renderPage()
    await screen.findByRole('link', { name: /Jeddah/ })

    await userEvent.click(screen.getByRole('button', { name: 'Qualifying' }))
    await userEvent.click(screen.getByRole('button', { name: 'Online' }))

    const last = requestedUrls(fetchMock).at(-1)!
    expect(last.searchParams.get('category')).toBe('qualifying')
    expect(last.searchParams.get('online')).toBe('true')
    expect(last.searchParams.get('offset')).toBe('0')
    expect(screen.getByRole('button', { name: 'Qualifying' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('moves a page at a time', async () => {
    const fetchMock = fakeApi({
      '/v1/sessions': (url: URL) => ({ sessions: [RACE], total: 120, limit: 50, offset: Number(url.searchParams.get('offset')) }),
    })
    renderPage()
    expect(await screen.findByText('1–50 of 120')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()

    await userEvent.click(screen.getByRole('button', { name: 'Next' }))

    expect(await screen.findByText('51–100 of 120')).toBeInTheDocument()
    expect(requestedUrls(fetchMock).at(-1)!.searchParams.get('offset')).toBe('50')
  })

  it('names the page and links a session with no known track by its name', async () => {
    fakeApi({ '/v1/sessions': { sessions: [{ ...RACE, track: null }], total: 1, limit: 50, offset: 0 } })
    renderPage()

    expect(await screen.findByRole('link', { name: 'Race' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: 'Sessions' })).toBeInTheDocument()
  })

  it('says when there is nothing yet', async () => {
    fakeApi({ '/v1/sessions': { sessions: [], total: 0, limit: 50, offset: 0 } })

    renderPage()

    expect(await screen.findByText(ENGLISH['dashboard.sessions.empty'])).toBeInTheDocument()
  })
})
