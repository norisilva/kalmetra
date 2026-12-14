import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { I18nProvider } from '@/lib/i18n'
import { apiFailure, fakeApi } from '@/test-api'
import { ENGLISH } from '@/test-data'
import { Settings } from './Settings'

const ALONE = { telemetry_port: 20777, forward_port: null, configure_game: false }
const F1_25 = { id: 'f1_25', default_port: 20777, can_configure: true }

/** The settings a fake Kalmetra keeps: read with GET, replaced with PUT. */
function kalmetraWith(saved: object, game: object = F1_25) {
  const sent: object[] = []
  const fetchMock = fakeApi({
    '/v1/settings/game': game,
    '/v1/settings': (_url: URL, init?: RequestInit) => {
      if (init?.method === 'PUT') {
        sent.push(JSON.parse(String(init.body)))
        return sent.at(-1)
      }
      return saved
    },
  })
  return { fetchMock, sent }
}

async function openSettings() {
  render(<I18nProvider language="en" messages={ENGLISH}><Settings /></I18nProvider>)
  await userEvent.click(screen.getByRole('button', { name: 'Settings' }))
  return screen.findByRole('dialog', { name: 'Settings' })
}

describe('Settings', () => {
  it('asks nothing until opened', () => {
    const { fetchMock } = kalmetraWith(ALONE)

    render(<I18nProvider language="en" messages={ENGLISH}><Settings /></I18nProvider>)

    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('shows the saved settings and how to set the game by hand', async () => {
    kalmetraWith(ALONE)

    await openSettings()

    expect(screen.getByRole('radio', { name: /Only Kalmetra/ })).toBeChecked()
    expect(screen.getByRole('spinbutton', { name: /Kalmetra's port/ })).toHaveValue(20777)
    expect(screen.queryByRole('spinbutton', { name: /other program's port/ })).not.toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Set up F1 25 for me' })).not.toBeChecked()
    expect(screen.getByText(/IP address 127\.0\.0\.1, port 20777/)).toBeInTheDocument()
  })

  it('with another program, suggests ports that leave it where it is and saves them', async () => {
    const { fetchMock, sent } = kalmetraWith(ALONE)
    await openSettings()

    await userEvent.click(screen.getByRole('radio', { name: /With another program/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText('Saved. Close Kalmetra and open it again for them to apply.')).toBeInTheDocument()
    expect(sent).toEqual([{ telemetry_port: 20778, forward_port: 20777, configure_game: false }])
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT')
    expect(new Headers(put?.[1]?.headers).get('X-Kalmetra-Request')).toBe('change-settings')
  })

  it('sets the game itself when asked, so the manual steps go away', async () => {
    const { sent } = kalmetraWith(ALONE)
    await openSettings()

    await userEvent.click(screen.getByRole('checkbox', { name: 'Set up F1 25 for me' }))

    expect(screen.queryByText(/IP address 127\.0\.0\.1/)).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    await screen.findByText(/Saved\./)
    expect(sent).toEqual([{ ...ALONE, configure_game: true }])
  })

  it('suggests ports from the usual port of the game being recorded', async () => {
    const { sent } = kalmetraWith({ ...ALONE, telemetry_port: 9000 }, { ...F1_25, default_port: 9000 })
    await openSettings()

    await userEvent.click(screen.getByRole('radio', { name: /With another program/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    await screen.findByText(/Saved\./)
    expect(sent).toEqual([{ telemetry_port: 9001, forward_port: 9000, configure_game: false }])
  })

  it('offers to set up the game only when Kalmetra knows how', async () => {
    kalmetraWith(ALONE, { ...F1_25, can_configure: false })

    await openSettings()

    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
    expect(screen.getByText(/IP address 127\.0\.0\.1, port 20777/)).toBeInTheDocument()
  })

  it('cannot be saved twice at once', async () => {
    kalmetraWith(ALONE)
    await openSettings()
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})))

    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
    await userEvent.type(screen.getByRole('spinbutton', { name: /Kalmetra's port/ }), '1')
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
  })

  it('tells why Kalmetra refused the settings', async () => {
    fakeApi({ '/v1/settings/game': F1_25, '/v1/settings': (_url: URL, init?: RequestInit) =>
      init?.method === 'PUT' ? apiFailure(422, 'settings-same-port') : { ...ALONE, forward_port: 20778 } })
    await openSettings()

    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText('message of settings-same-port')).toBeInTheDocument()
  })

  it('tells when Kalmetra cannot be reached', async () => {
    fakeApi({})

    await openSettings()

    expect(await screen.findByText('Could not reach Kalmetra. Is it still open?')).toBeInTheDocument()
  })
})
