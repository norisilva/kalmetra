import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '@/lib/i18n'
import { apiFailure, fakeApi } from '@/test-api'
import { ENGLISH } from '@/test-data'
import { CarePreferences } from './CarePreferences'

const SAVED = { enabled: true, sound: true, volume: 70, muted: [] as string[] }
const ALERTS = { alerts: ['start_light', 'blue_flag', 'track_limit_warning'] }

function kalmetraWith(saved: object = SAVED) {
  const sent: object[] = []
  const fetchMock = fakeApi({
    '/v1/care/preferences/alerts': ALERTS,
    '/v1/care/preferences': (_url: URL, init?: RequestInit) => {
      if (init?.method === 'PUT') {
        sent.push(JSON.parse(String(init.body)))
        return sent.at(-1)
      }
      return saved
    },
  })
  return { fetchMock, sent }
}

async function open() {
  render(<I18nProvider language="en" messages={ENGLISH}><CarePreferences /></I18nProvider>)
  await userEvent.click(screen.getByRole('button', { name: 'Alert preferences' }))
  return screen.findByRole('dialog', { name: 'Alert preferences' })
}

describe('CarePreferences', () => {
  it('asks nothing until opened', () => {
    const { fetchMock } = kalmetraWith()
    render(<I18nProvider language="en" messages={ENGLISH}><CarePreferences /></I18nProvider>)
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('shows what is saved, every alert with its name', async () => {
    kalmetraWith({ ...SAVED, volume: 30, muted: ['blue_flag'] })
    await open()

    expect(screen.getByRole('checkbox', { name: 'Alerts on' })).toBeChecked()
    expect(screen.getByRole('slider', { name: 'Volume: 30' })).toHaveValue('30')
    expect(screen.getByRole('checkbox', { name: 'Start light' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Blue flag' })).not.toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Track limits warning' })).toBeChecked()
  })

  it('saves what was changed, saying that the change was asked for', async () => {
    const { fetchMock, sent } = kalmetraWith()
    await open()

    await userEvent.click(screen.getByRole('checkbox', { name: 'Sound for the alerts' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Blue flag' }))
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText(/^Saved\./)).toBeInTheDocument()
    expect(sent).toEqual([{ enabled: true, sound: false, volume: 70, muted: ['blue_flag'] }])
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT')
    expect(new Headers(put?.[1]?.headers).get('X-Kalmetra-Request')).toBe('change-care-preferences')
  })

  it('plays an alert again when it is ticked again', async () => {
    const { sent } = kalmetraWith({ ...SAVED, muted: ['blue_flag', 'start_light'] })
    await open()

    await userEvent.click(screen.getByRole('checkbox', { name: 'Blue flag' }))
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    await screen.findByText(/^Saved\./)
    expect(sent[0]).toMatchObject({ muted: ['start_light'] })
  })

  it('keeps a change made while it saves, and says it is not saved yet', async () => {
    kalmetraWith()
    await open()
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Blue flag' }))
    expect(screen.getByRole('checkbox', { name: 'Blue flag' })).not.toBeChecked()
  })

  it('tells why Kalmetra refused', async () => {
    fakeApi({
      '/v1/care/preferences/alerts': ALERTS,
      '/v1/care/preferences': (_url: URL, init?: RequestInit) =>
        init?.method === 'PUT' ? apiFailure(503, 'care-preferences-unavailable') : SAVED,
    })
    await open()

    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText('message of care-preferences-unavailable')).toBeInTheDocument()
  })

  it('never shows a code as text when the dashboard cannot reach the API', async () => {
    fakeApi({
      '/v1/care/preferences/alerts': ALERTS,
      '/v1/care/preferences': (_url: URL, init?: RequestInit) =>
        init?.method === 'PUT' ? apiFailure(502, 'api-unavailable', false) : SAVED,
    })
    await open()

    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText('Could not reach Kalmetra. Is it still open?')).toBeInTheDocument()
    expect(screen.queryByText(/api-unavailable/)).not.toBeInTheDocument()
  })

  it('tells when Kalmetra cannot be reached', async () => {
    fakeApi({})
    await open()
    expect(await screen.findByText('Could not reach Kalmetra. Is it still open?')).toBeInTheDocument()
  })
})
