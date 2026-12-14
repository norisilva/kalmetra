import { describe, expect, it } from 'vitest'
import type { Car } from 'kalmetra-sdk'
import { translator } from './i18n'
import { raceTime, sessionFacts } from './names'
import { ENGLISH, RACE } from '@/test-data'

const t = translator(ENGLISH)
const car = (extra: Partial<Car>): Car => ({
  car_index: 0, is_player: false, is_ai: true, driver_name: null, team: null, final_position: 2, grid_position: null,
  laps_completed: 13, best_lap_ms: null, total_time_ms: 1_000_000, penalty_ms: 0, result: null, ...extra,
})
const winner = car({ final_position: 1, total_time_ms: 990_000, penalty_ms: 2000 })

describe('raceTime', () => {
  it('shows the full time of the winner', () => {
    expect(raceTime(t, winner, winner)).toBe('16:30.000')
  })

  it('counts penalties in the gap to the winner', () => {
    expect(raceTime(t, car({ total_time_ms: 991_500, penalty_ms: 5000 }), winner)).toBe('+4.500')
  })

  it('shows laps down instead of seconds', () => {
    expect(raceTime(t, car({ laps_completed: 12 }), winner)).toBe('+1 lap')
    expect(raceTime(t, car({ laps_completed: 10 }), winner)).toBe('+3 laps')
  })

  it('shows nothing for a car without a time', () => {
    expect(raceTime(t, car({ total_time_ms: null }), winner)).toBe('—')
  })

  it('shows the time as it is without a winner to compare with', () => {
    expect(raceTime(t, car({ total_time_ms: 95_607 }), null)).toBe('1:35.607')
  })
})

describe('sessionFacts', () => {
  it("names each extra the game has a message for, and leaves the others out", () => {
    const facts = sessionFacts(t, { ...RACE, extras: { ...RACE.extras, packet_format: '2026' } })

    expect(facts).toEqual(['Offline', 'Finished', 'AI 90', 'F1 26 car', 'Grand Prix', '13 laps'])
  })
})
