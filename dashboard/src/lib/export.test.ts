import { describe, expect, it } from 'vitest'
import { LAPS, RACE_WITH_CARS } from '@/test-data'
import { lapsCsv, lapsFileName } from './export'

describe('lapsCsv', () => {
  it('has one row per lap, with the car and the session, in machine-readable values', () => {
    const lines = lapsCsv(RACE_WITH_CARS, LAPS).split('\r\n')

    expect(lines[0]).toBe('session_id,game,track,session_type,car_index,driver,team_id,is_player,lap,lap_time_ms,'
      + 'sector1_ms,sector2_ms,sector3_ms,valid,top_speed_kmh')
    expect(lines[1]).toBe(`${RACE_WITH_CARS.id},f1_25,jeddah,race,0,Owner,476,true,1,91234,30100,31000,30134,true,310`)
    expect(lines[3]).toBe(`${RACE_WITH_CARS.id},f1_25,jeddah,race,1,LECLERC,477,false,1,90111,29900,30111,30100,true,315`)
    expect(lines).toHaveLength(LAPS.length + 2)
    expect(lines.at(-1)).toBe('')
  })

  it('leaves out names the history does not keep and quotes what needs it', () => {
    const cars = [{ ...RACE_WITH_CARS.cars[2], team: 'Team "A", B' }]
    const laps = [{ car_index: 2, lap_number: 1, lap_time_ms: 99000, sector_times_ms: [33000], valid: true, top_speed_kmh: null }]

    const row = lapsCsv({ ...RACE_WITH_CARS, cars }, laps).split('\r\n')[1]

    expect(row).toBe(`${RACE_WITH_CARS.id},f1_25,jeddah,race,2,,"Team ""A"", B",false,1,99000,33000,,,true,`)
  })

  it('keeps a name that starts like a formula from running in a spreadsheet', () => {
    const cars = [{ ...RACE_WITH_CARS.cars[0], driver_name: '=HYPERLINK("x")' }, { ...RACE_WITH_CARS.cars[1], driver_name: '-Nori-' }]

    const rows = lapsCsv({ ...RACE_WITH_CARS, cars }, LAPS).split('\r\n')

    expect(rows[1].split(',').slice(5, 6)).toEqual([`"'=HYPERLINK(""x"")"`])
    expect(rows[3].split(',')[5]).toBe("'-Nori-")
    expect(rows[1].split(',')[9]).toBe('91234')
  })

  it('names the file after the session', () => {
    expect(lapsFileName(RACE_WITH_CARS)).toBe('kalmetra-2026-12-13-jeddah-race-laps.csv')
  })
})
