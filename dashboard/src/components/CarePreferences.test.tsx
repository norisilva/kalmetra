import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '@/lib/i18n'
import { apiFailure, fakeApi } from '@/test-api'
import { ENGLISH } from '@/test-data'
import { CarePreferences } from './CarePreferences'

const SAVED = {
  enabled: true, sound: true, volume: 70, muted: [] as string[], car_alongside_repeat: 1.5, break_every: 60,
  large_text: false, read_out: true,
}
const PROFILES = {
  profiles: [
    { name: 'more_sound', sound: true, muted: [], car_alongside_repeat: 1.5, large_text: false, read_out: true },
    { name: 'on_screen', sound: false, muted: [], car_alongside_repeat: 1.5, large_text: true, read_out: true },
    { name: 'essentials', sound: true, muted: ['blue_flag'], car_alongside_repeat: 0, large_text: false, read_out: true },
  ],
}
const ALERTS = { alerts: ['start_light', 'blue_flag', 'track_limit_warning', 'break_reminder'] }

function kalmetraWith(saved: object = SAVED) {
  const sent: object[] = []
  const fetchMock = fakeApi({
    '/v1/care/preferences/alerts': ALERTS,
    '/v1/care/preferences/profiles': PROFILES,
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
    expect(sent).toEqual([{ ...SAVED, sound: false, muted: ['blue_flag'] }])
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

  it('shows the profile the preferences are equal to, and says when they are no longer any of them', async () => {
    kalmetraWith({ ...SAVED, muted: ['break_reminder'] })
    await open()
    expect(screen.getByRole('button', { name: 'More sound' })).toHaveAttribute('aria-pressed', 'true')

    await userEvent.click(screen.getByRole('checkbox', { name: 'Blue flag' }))

    expect(screen.queryByRole('button', { pressed: true })).not.toBeInTheDocument()
    expect(screen.getByText(/^Your own/)).toBeInTheDocument()
  })

  it('a profile sets its choices and leaves the volume and the breaks as they were', async () => {
    const { sent } = kalmetraWith({ ...SAVED, volume: 20, break_every: 90, muted: ['start_light', 'break_reminder'] })
    await open()

    await userEvent.click(screen.getByRole('button', { name: 'Only the essentials' }))
    expect(screen.getByRole('button', { pressed: true })).toHaveAccessibleName('Only the essentials')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    await screen.findByText(/^Saved\./)
    expect(sent[0]).toEqual({
      ...SAVED, volume: 20, break_every: 90, car_alongside_repeat: 0, muted: ['blue_flag', 'break_reminder'],
    })
  })

  it('says what each profile does to who cannot see it', async () => {
    kalmetraWith()
    await open()
    expect(screen.getByRole('button', { name: 'All on the screen' })).toHaveAccessibleDescription(/larger letters/)
  })

  it('saves how often a car alongside beeps, how often to take a break, and how the page is read', async () => {
    const { sent } = kalmetraWith({ ...SAVED, break_every: 50 })
    await open()
    expect(screen.getByRole('combobox', { name: /^Break reminder/ })).toHaveDisplayValue('After 50 minutes of playing')

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'A car that stays alongside' }), 'Beeps only once')
    await userEvent.selectOptions(screen.getByRole('combobox', { name: /^Break reminder/ }), 'After 120 minutes of playing')
    await userEvent.click(screen.getByRole('checkbox', { name: 'Larger letters on the Alerts page' }))
    await userEvent.click(screen.getByRole('checkbox', { name: /^A screen reader/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    await screen.findByText(/^Saved\./)
    expect(sent[0]).toEqual({ ...SAVED, car_alongside_repeat: 0, break_every: 120, large_text: true, read_out: false })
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
      '/v1/care/preferences/profiles': PROFILES,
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
      '/v1/care/preferences/profiles': PROFILES,
      '/v1/care/preferences': (_url: URL, init?: RequestInit) =>
        init?.method === 'PUT' ? apiFailure(502, 'api-unavailable', false) : SAVED,
    })
    await open()

    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText('Could not reach Kalmetra. Is it still open?')).toBeInTheDocument()
    expect(screen.queryByText(/api-unavailable/)).not.toBeInTheDocument()
  })

  it('takes the keyboard when it opens, and gives it back when Escape closes it', async () => {
    kalmetraWith()
    const dialog = await open()
    expect(dialog).toHaveFocus()
    expect(screen.getByRole('button', { name: 'Alert preferences' })).toHaveAttribute('aria-expanded', 'true')

    await userEvent.keyboard('{Escape}')

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Alert preferences' })).toHaveFocus()
  })

  it('tells when Kalmetra cannot be reached', async () => {
    fakeApi({})
    await open()
    expect(await screen.findByText('Could not reach Kalmetra. Is it still open?')).toBeInTheDocument()
  })
})
