import { describe, expect, it } from 'vitest'
import type { Car, Lap } from 'kalmetra-sdk'
import { bestLapsByCar, bestSectors, lapChart, lapCounts, orderCars, speedChart } from './session'

const car = (car_index: number, extra: Partial<Car> = {}): Car => ({
  car_index, is_player: false, is_ai: true, driver_name: null, team: null, final_position: null, grid_position: null,
  laps_completed: null, best_lap_ms: null, total_time_ms: null, penalty_ms: null, result: null, ...extra,
})
const lap = (car_index: number, lap_number: number, lap_time_ms: number, extra: Partial<Lap> = {}): Lap => ({
  car_index, lap_number, lap_time_ms, sector_times_ms: [30000, 30000, lap_time_ms - 60000], valid: true,
  top_speed_kmh: 300, ...extra,
})

describe('orderCars', () => {
  it('follows the final classification', () => {
    const cars = [car(0, { final_position: 2 }), car(1, { final_position: 1 }), car(2)]
    expect(orderCars(cars, new Map()).map((c) => c.car_index)).toEqual([1, 0, 2])
  })

  it('without a classification, follows the best lap', () => {
    const cars = [car(0), car(1), car(2)]
    const best = new Map([[0, 91000], [1, 90000]])
    expect(orderCars(cars, best).map((c) => c.car_index)).toEqual([1, 0, 2])
  })
})

describe('bestLapsByCar', () => {
  it('keeps the best valid lap of each car', () => {
    const laps = [lap(0, 1, 91000), lap(0, 2, 89000, { valid: false }), lap(0, 3, 90500), lap(1, 1, 92000)]
    expect(bestLapsByCar(laps)).toEqual(new Map([[0, 90500], [1, 92000]]))
  })
})

describe('lapCounts', () => {
  it('counts the laps each car completed', () => {
    expect(lapCounts([lap(0, 1, 91000), lap(0, 2, 91000, { valid: false }), lap(4, 1, 92000)])).toEqual(new Map([[0, 2], [4, 1]]))
  })
})

describe('bestSectors', () => {
  it('finds the best valid time of each sector', () => {
    const laps = [lap(0, 1, 91000, { sector_times_ms: [30100, 30200, 30700] }),
                  lap(1, 1, 90000, { sector_times_ms: [29900, 30300, 29800] }),
                  lap(1, 2, 85000, { sector_times_ms: [20000, 20000, 45000], valid: false })]
    expect(bestSectors(laps)).toEqual([29900, 30200, 29800])
  })
})

describe('charts', () => {
  it('lines up lap times in seconds by lap number, with gaps where a car has no lap', () => {
    const laps = [lap(0, 1, 91000), lap(0, 2, 90500), lap(3, 2, 92000)]
    expect(lapChart(laps, [0, 3])).toEqual([[1, 2], [91, 90.5], [null, 92]])
  })

  it('leaves invalid laps out of the lap time line', () => {
    expect(lapChart([lap(0, 1, 91000, { valid: false })], [0])).toEqual([[1], [null]])
  })

  it('lines up the top speed of every lap', () => {
    const laps = [lap(0, 1, 91000, { top_speed_kmh: 310 }), lap(0, 2, 91000, { top_speed_kmh: null })]
    expect(speedChart(laps, [0])).toEqual([[1, 2], [310, null]])
  })
})
