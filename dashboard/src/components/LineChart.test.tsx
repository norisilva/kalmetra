import { render } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.unmock('@/components/LineChart')

const charts: { destroyed: boolean; data: unknown }[] = []
vi.mock('uplot', () => ({
  default: class {
    record = { destroyed: false, data: null as unknown }
    constructor(_options: unknown, data: unknown) {
      this.record.data = data
      charts.push(this.record)
    }
    setSize() {}
    destroy() {
      this.record.destroyed = true
    }
  },
}))

const observers: { disconnected: boolean }[] = []
class FakeResizeObserver {
  record = { disconnected: false }
  constructor() { observers.push(this.record) }
  observe() {}
  disconnect() { this.record.disconnected = true }
}

const { LineChart } = await import('./LineChart')

describe('LineChart', () => {
  beforeEach(() => {
    charts.length = 0
    observers.length = 0
    vi.stubGlobal('ResizeObserver', FakeResizeObserver)
  })

  const props = { title: 'Lap times', xLabel: 'Lap', lines: [{ label: 'You', color: '#f00' }], formatValue: String }

  it('draws a new chart for new data and lets go of the old one', () => {
    const { rerender, unmount } = render(<LineChart {...props} data={[[1], [91]]} />)
    rerender(<LineChart {...props} data={[[1, 2], [91, 90]]} />)

    expect(charts.map((chart) => chart.destroyed)).toEqual([true, false])
    expect(charts[1].data).toEqual([[1, 2], [91, 90]])

    unmount()

    expect(charts.every((chart) => chart.destroyed)).toBe(true)
    expect(observers.every((observer) => observer.disconnected)).toBe(true)
  })
})
