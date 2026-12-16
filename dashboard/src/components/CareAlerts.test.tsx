import { act, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { I18nProvider } from '@/lib/i18n'
import { ENGLISH, PORTUGUESE } from '@/test-data'
import { CareAlerts } from './CareAlerts'

class FakeSource {
  static all: FakeSource[] = []
  static CLOSED = 2
  readyState = 1
  onmessage: ((event: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  closed = false
  url: string
  constructor(url: string) {
    this.url = url
    FakeSource.all.push(this)
  }
  close() { this.closed = true }
  send(board: object) { act(() => this.onmessage?.({ data: JSON.stringify(board) })) }
  fail() { act(() => this.onerror?.()) }
  giveUp() {
    this.readyState = FakeSource.CLOSED
    this.fail()
  }
}

const BLUE = { id: 1, alert: 'blue_flag', priority: 2, side: 'both', at: 1, params: {} }
const LIGHT = { id: 2, alert: 'start_light', priority: 1, side: 'left', at: 2, params: { count: 3 } }

function show(messages = ENGLISH, language = 'en') {
  render(<I18nProvider language={language} messages={messages}><CareAlerts /></I18nProvider>)
  return FakeSource.all[0]
}

describe('CareAlerts', () => {
  beforeEach(() => { FakeSource.all = []; vi.stubGlobal('EventSource', FakeSource) })
  afterEach(() => vi.unstubAllGlobals())

  it('follows the stream of alerts of this Kalmetra and stops when closed', () => {
    const { unmount } = render(<I18nProvider language="en" messages={ENGLISH}><CareAlerts /></I18nProvider>)
    expect(FakeSource.all.map((source) => source.url)).toEqual(['/v1/care/alerts/stream'])
    unmount()
    expect(FakeSource.all[0].closed).toBe(true)
  })

  it('shows each alert in words, with its symbol and the ear it is in', () => {
    const source = show()
    source.send({ state: 'playing', alerts: [LIGHT, BLUE] })

    const items = screen.getAllByRole('listitem')
    expect(items.map((item) => item.dataset.alert)).toEqual(['start_light', 'blue_flag'])
    expect(within(items[0]).getByText('Start light 3')).toBeInTheDocument()
    expect(within(items[0]).getByText('Left')).toBeInTheDocument()
    expect(items[0].querySelector('svg')).not.toBeNull()
    expect(within(items[1]).getByText('Blue flag')).toBeInTheDocument()
    expect(within(items[1]).queryByText('Left')).not.toBeInTheDocument()
  })

  it('is read out as it changes, and nothing in it moves', () => {
    const source = show()
    source.send({ state: 'playing', alerts: [BLUE] })
    const list = screen.getByRole('list')
    expect(list).toHaveAttribute('aria-live', 'polite')
    expect(document.querySelector('[class*="animate"], [class*="transition"]')).toBeNull()
  })

  it('says there is no alert only while the game is being followed', () => {
    const source = show()
    source.send({ state: 'playing', alerts: [] })
    expect(screen.getByText('No alert right now')).toBeInTheDocument()
    source.send({ state: 'waiting', alerts: [] })
    expect(screen.queryByText('No alert right now')).not.toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(/does not mean all is clear/)
  })

  it.each([['off', /turned off in the preferences/], ['absent', /open Kalmetra again/]])(
    'tells when the state is %s', (state, text) => {
      show().send({ state, alerts: [] })
      expect(screen.getByRole('status')).toHaveTextContent(text)
    })

  it('never looks all clear before it hears anything or when the connection drops', () => {
    const source = show()
    expect(screen.getByRole('status')).toHaveTextContent(/lost|open Kalmetra again/)
    source.send({ state: 'playing', alerts: [BLUE] })
    source.fail()
    expect(screen.getByRole('status')).toHaveTextContent('The connection to Kalmetra was lost')
    expect(screen.queryByRole('listitem')).not.toBeInTheDocument()
    source.send({ state: 'playing', alerts: [BLUE] })
    expect(screen.getByText('Blue flag')).toBeInTheDocument()
  })

  it('tries again by itself when the browser gave up, as it does with an API that is not up yet', () => {
    vi.useFakeTimers()
    try {
      const source = show()
      source.giveUp()
      expect(screen.getByRole('status')).toHaveTextContent('The connection to Kalmetra was lost')
      expect(FakeSource.all).toHaveLength(1)
      act(() => { vi.advanceTimersByTime(2600) })
      expect(FakeSource.all).toHaveLength(2)
      FakeSource.all[1].send({ state: 'playing', alerts: [BLUE] })
      expect(screen.getByText('Blue flag')).toBeInTheDocument()
    } finally {
      vi.useRealTimers()
    }
  })

  it('leaves the browser to reconnect when it has not given up, and stops trying when closed', () => {
    vi.useFakeTimers()
    try {
      const { unmount } = render(<I18nProvider language="en" messages={ENGLISH}><CareAlerts /></I18nProvider>)
      FakeSource.all[0].fail()
      act(() => { vi.advanceTimersByTime(5000) })
      expect(FakeSource.all).toHaveLength(1)
      FakeSource.all[0].giveUp()
      unmount()
      act(() => { vi.advanceTimersByTime(5000) })
      expect(FakeSource.all).toHaveLength(1)
    } finally {
      vi.useRealTimers()
    }
  })

  it('speaks Portuguese when Kalmetra does', () => {
    show(PORTUGUESE, 'pt-BR').send({ state: 'playing', alerts: [BLUE] })
    expect(screen.getByRole('heading', { name: 'Avisos' })).toBeInTheDocument()
    expect(screen.getByText('Bandeira azul')).toBeInTheDocument()
  })
})
