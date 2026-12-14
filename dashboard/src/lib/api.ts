export interface Player {
  car_index: number
  final_position: number | null
  best_lap_ms: number | null
  laps_completed: number
}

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

export interface SessionQuery {
  category?: string
  online?: boolean
  limit: number
  offset: number
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string) {
    super(code)
    this.status = status
    this.code = code
  }
}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(path, { headers: { Accept: 'application/json' } })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, body?.error?.code ?? 'http-error')
  }
  return response.json() as Promise<T>
}

export function listSessions(query: SessionQuery): Promise<SessionList> {
  const params = new URLSearchParams({ limit: String(query.limit), offset: String(query.offset) })
  if (query.category) params.set('category', query.category)
  if (query.online !== undefined) params.set('online', String(query.online))
  return get(`/v1/sessions?${params}`)
}

export function getSession(id: string): Promise<SessionWithCars> {
  return get(`/v1/sessions/${encodeURIComponent(id)}`)
}

export async function getLaps(id: string): Promise<Lap[]> {
  return (await get<{ laps: Lap[] }>(`/v1/sessions/${encodeURIComponent(id)}/laps`)).laps
}

export function getLanguages(): Promise<{ languages: string[]; default: string }> {
  return get('/v1/locales')
}

export async function getMessages(language: string): Promise<Record<string, string>> {
  return (await get<{ messages: Record<string, string> }>(`/v1/locales/${encodeURIComponent(language)}`)).messages
}
