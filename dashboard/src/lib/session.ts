import type uPlot from 'uplot'
import type { Car, Lap } from 'kalmetra-sdk'

export function bestLapsByCar(laps: Lap[]): Map<number, number> {
  const best = new Map<number, number>()
  for (const lap of laps) {
    if (lap.valid && lap.lap_time_ms < (best.get(lap.car_index) ?? Infinity)) best.set(lap.car_index, lap.lap_time_ms)
  }
  return best
}

export function lapCounts(laps: Lap[]): Map<number, number> {
  const counts = new Map<number, number>()
  for (const lap of laps) counts.set(lap.car_index, (counts.get(lap.car_index) ?? 0) + 1)
  return counts
}

export function orderCars(cars: Car[], bestLaps: Map<number, number>): Car[] {
  const rank = (car: Car) => [car.final_position ?? Infinity, car.best_lap_ms ?? bestLaps.get(car.car_index) ?? Infinity, car.car_index]
  return [...cars].sort((a, b) => {
    const [left, right] = [rank(a), rank(b)]
    const different = left.findIndex((value, index) => value !== right[index])
    return different === -1 ? 0 : left[different] - right[different]
  })
}

export function bestSectors(laps: Lap[]): number[] {
  const best: number[] = []
  for (const lap of laps.filter((lap) => lap.valid)) {
    lap.sector_times_ms.forEach((time, sector) => {
      if (time > 0 && time < (best[sector] ?? Infinity)) best[sector] = time
    })
  }
  return best
}

function byLap(laps: Lap[], cars: number[], value: (lap: Lap) => number | null): uPlot.AlignedData {
  const lapNumbers = [...new Set(laps.filter((lap) => cars.includes(lap.car_index)).map((lap) => lap.lap_number))]
    .sort((a, b) => a - b)
  const series = cars.map((car) => {
    const values = new Map(laps.filter((lap) => lap.car_index === car).map((lap) => [lap.lap_number, value(lap)]))
    return lapNumbers.map((number) => values.get(number) ?? null)
  })
  return [lapNumbers, ...series]
}

export function lapChart(laps: Lap[], cars: number[]): uPlot.AlignedData {
  return byLap(laps, cars, (lap) => (lap.valid ? lap.lap_time_ms / 1000 : null))
}

export function speedChart(laps: Lap[], cars: number[]): uPlot.AlignedData {
  return byLap(laps, cars, (lap) => lap.top_speed_kmh)
}
