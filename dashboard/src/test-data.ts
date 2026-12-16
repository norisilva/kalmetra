import type { Lap, Session, SessionWithCars } from 'kalmetra-sdk'
import { ownMessages } from '@/locales'
import apiEn from './test-fixtures/api-messages.en.json'
import apiPt from './test-fixtures/api-messages.pt-BR.json'

// What the API serves (errors, games, alert names) plus what the dashboard carries itself.
export const ENGLISH: Record<string, string> = { ...apiEn, ...ownMessages('en') }
export const PORTUGUESE: Record<string, string> = { ...ENGLISH, ...apiPt, ...ownMessages('pt-BR') }

export const RACE: Session = {
  id: 'f1_25.bc669339a25c924e.1797181509250', game: 'f1_25', session_label: 'bc669339a25c924e', part: 1,
  started_at: '2026-12-13T17:05:09.250Z', ended_at: '2026-12-13T17:27:27.250Z', packet_count: 555266,
  finished: true, category: 'race', session_type: 'race', track: 'jeddah', online: false,
  extras: { ai_difficulty: '90', car: 'f1-26', game_mode: 'grand-prix-23', packet_format: '2026', total_laps: '13' },
  player: { car_index: 0, final_position: 2, best_lap_ms: 91234, laps_completed: 13 },
}

export const RACE_WITH_CARS: SessionWithCars = {
  ...RACE,
  cars: [
    { car_index: 0, is_player: true, is_ai: false, driver_name: 'Owner', team: '476', final_position: 2,
      grid_position: 5, laps_completed: 13, best_lap_ms: 91234, total_time_ms: 1342500, penalty_ms: 5000,
      result: 'finished' },
    { car_index: 1, is_player: false, is_ai: true, driver_name: 'LECLERC', team: '477', final_position: 1,
      grid_position: 1, laps_completed: 13, best_lap_ms: 90111, total_time_ms: 1339000, penalty_ms: 0,
      result: 'finished' },
    { car_index: 2, is_player: false, is_ai: false, driver_name: null, team: '999', final_position: null,
      grid_position: 3, laps_completed: 4, best_lap_ms: null, total_time_ms: null, penalty_ms: null,
      result: 'did-not-finish' },
  ],
}

export const LAPS: Lap[] = [
  { car_index: 0, lap_number: 1, lap_time_ms: 91234, sector_times_ms: [30100, 31000, 30134], valid: true, top_speed_kmh: 310 },
  { car_index: 0, lap_number: 2, lap_time_ms: 95000, sector_times_ms: [31000, 32000, 32000], valid: false, top_speed_kmh: 305 },
  { car_index: 1, lap_number: 1, lap_time_ms: 90111, sector_times_ms: [29900, 30111, 30100], valid: true, top_speed_kmh: 315 },
]
