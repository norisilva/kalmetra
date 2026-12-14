import { describe, expect, it } from 'vitest'
import description from '../../openapi.json' with { type: 'json' }
import { MAX_PAGE } from './index.js'
import type {
  Car, FolderPath, Info, KalmetraGame, KalmetraSettings, Lap, Languages, Player, Session, SessionList, SessionQuery, SessionWithCars, Update,
} from './index.js'

const player = { car_index: 0, final_position: null, best_lap_ms: null, laps_completed: 2 } satisfies Player
const session = {
  id: 'f1_25.aa.1', game: 'f1_25', session_label: 'aa', part: 1, started_at: '2026-12-13T17:00:00.250Z',
  ended_at: '2026-12-13T17:10:00.250Z', packet_count: 1000, finished: true, category: null, session_type: null,
  track: null, online: null, extras: {}, player: null,
} satisfies Session
const car = {
  car_index: 0, is_player: true, is_ai: false, driver_name: null, team: null, final_position: null, grid_position: null,
  laps_completed: null, best_lap_ms: null, total_time_ms: null, penalty_ms: null, result: null,
} satisfies Car

// Each one has every field of its type and no other, or the type check fails; a field the API allows empty is null
// here, so the type must allow it too. The API description must agree on both.
const EXAMPLES: Record<string, object> = {
  Info: { name: 'kalmetra', version: '0.2.0', api_version: 1 } satisfies Info,
  Player: player,
  Session: session,
  SessionList: { sessions: [session], total: 1, limit: 50, offset: 0 } satisfies SessionList,
  Car: car,
  SessionWithCars: { ...session, cars: [car] } satisfies SessionWithCars,
  Lap: { car_index: 0, lap_number: 1, lap_time_ms: 91500, sector_times_ms: [30000, 31000, 30500], valid: true,
    top_speed_kmh: null } satisfies Lap,
  Languages: { languages: ['en'], default: 'en' } satisfies Languages,
  KalmetraSettings: { telemetry_port: 20778, forward_port: null, configure_game: true } satisfies KalmetraSettings,
  KalmetraGame: { id: 'f1_25', default_port: 20777, can_configure: true } satisfies KalmetraGame,
  FolderPath: { path: 'C:\\Kalmetra\\recordings' } satisfies FolderPath,
  Update: { current_version: '1.0.0', latest_version: null, newer: false, release_url: null, notes: null,
    upgrade_command: null } satisfies Update,
}

const QUERY = {
  game: 'f1_25', category: 'race', session_type: 'race', track: 'jeddah', online: false, finished: true,
  since: '2026-12-13T17:00:00Z', until: '2026-12-13T18:00:00Z', limit: 50, offset: 0,
} satisfies Required<SessionQuery>

type Field = { anyOf?: { type?: string }[] }
type Parameter = { name: string; schema: { maximum?: number } }

describe('the kit and the API description', () => {
  const schemas = description.components.schemas as Record<string, { properties: Record<string, Field> }>
  const filters = description.paths['/v1/sessions'].get.parameters as Parameter[]

  it.each(Object.keys(EXAMPLES))('agree on every field of %s', (model) => {
    expect(Object.keys(EXAMPLES[model])).toEqual(Object.keys(schemas[model].properties))
  })

  it.each(Object.keys(EXAMPLES))('agree on which fields of %s may be empty', (model) => {
    const empty = Object.entries(schemas[model].properties)
      .filter(([, field]) => field.anyOf?.some((kind) => kind.type === 'null'))
      .map(([name]) => name)
    expect(Object.entries(EXAMPLES[model]).filter(([, value]) => value === null).map(([name]) => name)).toEqual(empty)
  })

  it('agree on the filters of the session list and its largest page', () => {
    expect(Object.keys(QUERY)).toEqual(filters.map((filter) => filter.name))
    expect(MAX_PAGE).toBe(filters.find((filter) => filter.name === 'limit')?.schema.maximum)
  })
})
