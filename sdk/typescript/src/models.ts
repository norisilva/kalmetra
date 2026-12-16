/** What `GET /v1/info` answers. */
export interface Info {
  name: string
  version: string
  api_version: number
}

export interface Player {
  car_index: number
  final_position: number | null
  best_lap_ms: number | null
  laps_completed: number
}

/** Times are ISO 8601 in UTC, as in `2026-12-13T17:05:09.250Z`; durations are milliseconds. */
export interface Session {
  id: string
  game: string
  session_label: string
  part: number
  started_at: string
  ended_at: string
  packet_count: number
  finished: boolean
  category: string | null
  session_type: string | null
  track: string | null
  online: boolean | null
  extras: Record<string, string>
  player: Player | null
}

export interface SessionList {
  sessions: Session[]
  total: number
  limit: number
  offset: number
}

export interface Car {
  car_index: number
  is_player: boolean
  is_ai: boolean
  driver_name: string | null
  team: string | null
  final_position: number | null
  grid_position: number | null
  laps_completed: number | null
  best_lap_ms: number | null
  total_time_ms: number | null
  penalty_ms: number | null
  result: string | null
}

export interface SessionWithCars extends Session {
  cars: Car[]
}

export interface Lap {
  car_index: number
  lap_number: number
  lap_time_ms: number
  sector_times_ms: number[]
  valid: boolean
  top_speed_kmh: number | null
}

export interface Languages {
  languages: string[]
  default: string
}

/** Filters of `GET /v1/sessions`; a time given as text without a zone is read as UTC. */
export interface SessionQuery {
  game?: string
  category?: string
  session_type?: string
  track?: string
  online?: boolean
  finished?: boolean
  since?: Date | string
  until?: Date | string
  limit?: number
  offset?: number
}

export interface Update {
  current_version: string
  latest_version: string | null
  newer: boolean
  release_url: string | null
  notes: string | null
  upgrade_command: string | null
}

export interface FolderPath {
  path: string
}

export interface KalmetraGame {
  id: string
  default_port: number
  can_configure: boolean
}

export interface KalmetraSettings {
  telemetry_port: number
  forward_port: number | null
  configure_game: boolean
}

export interface Alert {
  id: number
  /** A stable name, such as `blue_flag`. Ignore the ones you do not know: new ones may appear. */
  alert: string
  /** 1 is the most urgent. */
  priority: number
  side: 'both' | 'left' | 'right'
  /** Seconds since 1970. */
  at: number
  params: { count?: number }
  /** The key of its text in `messages(language)`. */
  text_key: string
}

export interface AlertBoard {
  schema: string
  /** `lost` comes from the kit itself, while the API cannot be reached. */
  state: 'playing' | 'waiting' | 'off' | 'absent' | 'lost'
  alerts: Alert[]
}
