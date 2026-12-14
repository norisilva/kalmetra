import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { I18nProvider } from '@/lib/i18n'
import { apiFailure, fakeApi } from '@/test-api'
import { ENGLISH, LAPS, RACE, RACE_WITH_CARS } from '@/test-data'
import { SessionPage } from './SessionPage'

const QUALIFYING = {
  ...RACE_WITH_CARS, id: 'f1_25.qualifying.1', category: 'qualifying', session_type: 'one-shot-qualifying',
  cars: [
    { ...RACE_WITH_CARS.cars[1], laps_completed: 3, best_lap_ms: 90111, total_time_ms: 280000 },
    { ...RACE_WITH_CARS.cars[0], laps_completed: 2, best_lap_ms: 91234, total_time_ms: 190000, penalty_ms: 0 },
    { ...RACE_WITH_CARS.cars[2], final_position: 3, laps_completed: 5, best_lap_ms: 90500, total_time_ms: 460000,
      result: 'finished' },
  ],
}

function renderPage(id = RACE.id) {
  fakeApi({
    [`/v1/sessions/${QUALIFYING.id}`]: QUALIFYING,
    [`/v1/sessions/${QUALIFYING.id}/laps`]: { laps: [] },
    [`/v1/sessions/${RACE.id}`]: RACE_WITH_CARS,
    [`/v1/sessions/${RACE.id}/laps`]: { laps: LAPS },
    '/v1/sessions/f1_25.missing.1': apiFailure(404, 'session-not-found'),
    '/v1/sessions/f1_25.missing.1/laps': apiFailure(404, 'session-not-found'),
  })
  return render(<I18nProvider language="en" messages={ENGLISH}><SessionPage id={id} /></I18nProvider>)
}

describe('SessionPage', () => {
  it('names the session and what it was', async () => {
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Jeddah' })).toBeInTheDocument()
    const facts = within(screen.getByRole('list', { name: 'About the session' }))
    expect(facts.getAllByRole('listitem').map((item) => item.textContent)).toEqual(
      ['Offline', 'Finished', 'AI 90', 'F1 26 car', 'Grand Prix', '13 laps'])
  })

  it('shows the results in order, naming only the player and the AI', async () => {
    renderPage()

    const table = await screen.findByRole('table', { name: 'Results' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows.map((row) => within(row).getAllByRole('cell')[1].textContent)).toEqual(['LECLERC', 'You', 'Car 2'])
    expect(within(rows[1]).getByText("Mercedes '26")).toBeInTheDocument()
    expect(within(rows[1]).getAllByRole('cell')[6]).toHaveTextContent('+8.500')
    expect(within(rows[1]).getAllByRole('cell')[7]).toHaveTextContent('+5.000')
    expect(within(rows[2]).getByText('DNF')).toBeInTheDocument()
    expect(within(rows[0]).getAllByRole('cell')[4]).toHaveTextContent('13')
  })

  it('compares best laps, not time on track, outside a race', async () => {
    renderPage(QUALIFYING.id)

    const table = await screen.findByRole('table', { name: 'Results' })
    const times = within(table).getAllByRole('row').slice(1).map((row) => within(row).getAllByRole('cell')[6].textContent)
    expect(times).toEqual(['1:30.111', '+1.123', '+0.389'])
  })

  it("shows the player's laps first and another car's when picked", async () => {
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Laps: You' })).toBeInTheDocument()
    const laps = screen.getByRole('table', { name: 'Laps: You' })
    expect(within(laps).getByText('1:31.234')).toBeInTheDocument()
    expect(within(laps).getByText('1:35.000')).toHaveAttribute('title', 'Invalid lap')
    expect(within(laps).getByText('Invalid lap')).toHaveClass('sr-only')

    await userEvent.click(screen.getByRole('button', { name: 'LECLERC' }))

    expect(screen.getByRole('heading', { name: 'Laps: LECLERC' })).toBeInTheDocument()
    expect(within(screen.getByRole('table', { name: 'Laps: LECLERC' })).getByText('29.900')).toHaveAttribute(
      'title', 'Best of the session')
  })

  it('draws the lap times and top speeds', async () => {
    renderPage()

    expect(await screen.findByRole('figure', { name: 'Lap times' })).toBeInTheDocument()
    expect(screen.getByRole('figure', { name: 'Top speed per lap' })).toBeInTheDocument()
  })

  it('says when the session is not in the history', async () => {
    renderPage('f1_25.missing.1')

    expect(await screen.findByText('That session is not in the history.')).toBeInTheDocument()
  })

  it('exports the laps of the session as a CSV file', async () => {
    const saved: Blob[] = []
    vi.stubGlobal('URL', class extends URL {
      static createObjectURL(blob: Blob) { saved.push(blob); return 'blob:laps' }
      static revokeObjectURL() {}
    })
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)
    renderPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Export laps (CSV)' }))

    expect(click).toHaveBeenCalledOnce()
    expect(saved[0].type).toBe('text/csv;charset=utf-8')
    expect((await saved[0].text()).split('\r\n')).toHaveLength(LAPS.length + 2)
  })

  it('offers no export for a session without laps', async () => {
    renderPage(QUALIFYING.id)

    expect(await screen.findByRole('button', { name: 'Export laps (CSV)' })).toBeDisabled()
  })
})
