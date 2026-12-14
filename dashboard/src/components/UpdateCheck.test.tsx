import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '@/lib/i18n'
import { apiFailure, fakeApi, requestedUrls } from '@/test-api'
import { ENGLISH, PORTUGUESE } from '@/test-data'
import { UpdateCheck } from './UpdateCheck'

const PAGE = 'https://github.com/norisilva/kalmetra/releases/tag/v1.1.0'
const COMMAND = 'python -m pip install --upgrade kalmetra'
const NEWER = { current_version: '1.0.0', latest_version: '1.1.0', newer: true, release_url: PAGE,
  notes: 'Faster index.\n\nFixes.', upgrade_command: COMMAND }
const NEWEST = { current_version: '1.1.0', latest_version: '1.1.0', newer: false, release_url: PAGE, notes: '',
  upgrade_command: COMMAND }

function renderCheck(messages = ENGLISH) {
  return render(<I18nProvider language="en" messages={messages}><UpdateCheck /></I18nProvider>)
}

describe('UpdateCheck', () => {
  it('asks nothing until the button is pressed', () => {
    const fetchMock = fakeApi({ '/v1/update': NEWER })

    renderCheck()

    expect(screen.getByRole('button', { name: 'Check for a new version' })).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('tells a newer version with what is new and how to update', async () => {
    const fetchMock = fakeApi({ '/v1/update': NEWER })
    renderCheck()

    await userEvent.click(screen.getByRole('button', { name: 'Check for a new version' }))

    expect(await screen.findByText('Kalmetra 1.1.0 is out. You have 1.0.0.')).toBeInTheDocument()
    expect(screen.getByText(/Faster index\./)).toBeInTheDocument()
    expect(screen.getByText(COMMAND)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'See the release page' })).toHaveAttribute('href', PAGE)
    expect(requestedUrls(fetchMock).map((url) => url.pathname)).toEqual(['/v1/update'])
    expect(new Headers(fetchMock.mock.calls[0][1]?.headers).get('X-Kalmetra-Request')).toBe('check-update')
  })

  it('tells the portable program to download the new one', async () => {
    fakeApi({ '/v1/update': { ...NEWER, upgrade_command: null } })
    renderCheck()

    await userEvent.click(screen.getByRole('button', { name: 'Check for a new version' }))

    expect(await screen.findByText('To update, close Kalmetra, download the new Kalmetra.exe from the release page and use it in place of the old one.')).toBeInTheDocument()
    expect(screen.queryByText(COMMAND)).not.toBeInTheDocument()
  })

  it('tells when this is the newest version, in the user language', async () => {
    fakeApi({ '/v1/update': NEWEST })
    renderCheck(PORTUGUESE)

    await userEvent.click(screen.getByRole('button', { name: 'Procurar versão nova' }))

    expect(await screen.findByText('O Kalmetra 1.1.0 é a versão mais nova.')).toBeInTheDocument()
    expect(screen.queryByText(COMMAND)).not.toBeInTheDocument()
  })

  it('tells when the releases page cannot be reached', async () => {
    fakeApi({ '/v1/update': apiFailure(503, 'update-source-unavailable') })
    renderCheck()

    await userEvent.click(screen.getByRole('button', { name: 'Check for a new version' }))

    expect(await screen.findByText('Could not reach the Kalmetra releases page. Try again later.')).toBeInTheDocument()
  })

  it('does not link a page that is not https', async () => {
    fakeApi({ '/v1/update': { ...NEWER, release_url: 'javascript:alert(1)' } })
    renderCheck()

    await userEvent.click(screen.getByRole('button', { name: 'Check for a new version' }))

    await screen.findByText('Kalmetra 1.1.0 is out. You have 1.0.0.')
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('closes the answer', async () => {
    fakeApi({ '/v1/update': NEWEST })
    renderCheck()
    await userEvent.click(screen.getByRole('button', { name: 'Check for a new version' }))
    await screen.findByText('Kalmetra 1.1.0 is the newest version.')

    await userEvent.click(screen.getByRole('button', { name: 'Close' }))

    expect(screen.queryByText('Kalmetra 1.1.0 is the newest version.')).not.toBeInTheDocument()
  })
})
