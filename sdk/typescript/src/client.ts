import { ALERTS, follow, type FollowOptions, SIGNALS, type Stream } from './live.js'
import { KalmetraApiError, type KalmetraError, KalmetraUnavailable } from './errors.js'
import type {
  AlertBoard, AlertStats, FolderPath, Info, KalmetraGame, KalmetraSettings, Lap, Languages, Session, SessionList, SessionQuery, SessionWithCars, Signals,
  Update,
} from './models.js'

export const DEFAULT_URL = 'http://127.0.0.1:8720'
export const MAX_PAGE = 500

/** The part of `fetch` the client uses; the global one fits. */
export type Fetch = (url: string, init: RequestInit) => Promise<Response>

export interface ClientOptions {
  /** Where `kalmetra api` answers; an empty text asks the page's own address. */
  baseUrl?: string
  timeoutMs?: number
  fetch?: Fetch
}

/** Reads the session history from a running `kalmetra api`. */
export class KalmetraClient {
  readonly #baseUrl: string
  readonly #timeoutMs: number
  readonly #fetch: Fetch | undefined

  constructor({ baseUrl = DEFAULT_URL, timeoutMs = 10_000, fetch }: ClientOptions = {}) {
    this.#baseUrl = baseUrl.replace(/\/+$/, '')
    this.#timeoutMs = timeoutMs
    this.#fetch = fetch
  }

  info(): Promise<Info> {
    return this.#request('/v1/info')
  }

  /** One page, newest first. */
  sessions(query: SessionQuery = {}): Promise<SessionList> {
    return this.#request('/v1/sessions', query)
  }

  /**
   * Every session that matches, newest first, asking for one page at a time.
   * A session recorded meanwhile pushes the others a place down; each one still comes once.
   */
  async *allSessions(query: Omit<SessionQuery, 'limit' | 'offset'> = {}, pageSize = MAX_PAGE): AsyncGenerator<Session> {
    const seen = new Set<string>()
    let offset = 0
    while (true) {
      const page = await this.sessions({ ...query, limit: pageSize, offset })
      for (const session of page.sessions) {
        if (!seen.has(session.id)) yield session
        seen.add(session.id)
      }
      offset += page.sessions.length
      if (page.sessions.length === 0 || offset >= page.total) return
    }
  }

  session(id: string): Promise<SessionWithCars> {
    return this.#request(`/v1/sessions/${encodeURIComponent(id)}`)
  }

  async laps(id: string, car?: number): Promise<Lap[]> {
    return (await this.#request<{ laps: Lap[] }>(`/v1/sessions/${encodeURIComponent(id)}/laps`, { car })).laps
  }

  languages(): Promise<Languages> {
    return this.#request('/v1/locales')
  }

  async messages(language: string): Promise<Record<string, string>> {
    return (await this.#request<{ messages: Record<string, string> }>(`/v1/locales/${encodeURIComponent(language)}`)).messages
  }

  /** Has `kalmetra api` ask the Kalmetra releases page on GitHub for a newer version. */
  checkUpdate(): Promise<Update> {
    return this.#request('/v1/update', {}, { 'X-Kalmetra-Request': 'check-update' })
  }

  settings(): Promise<KalmetraSettings> {
    return this.#request('/v1/settings')
  }

  recordingsFolder(): Promise<FolderPath> {
    return this.#request('/v1/recordings/folder')
  }

  /** Shows the recordings folder in the file manager of the computer running Kalmetra. */
  openRecordingsFolder(): Promise<FolderPath> {
    return this.#request('/v1/recordings/folder/open', {}, { 'X-Kalmetra-Request': 'open-folder' }, { method: 'POST' })
  }

  /** The game Kalmetra records, its usual port and whether Kalmetra can set it up. */
  recordedGame(): Promise<KalmetraGame> {
    return this.#request('/v1/settings/game')
  }

  /** Saves Kalmetra's settings; a new port or forwarding applies the next time Kalmetra opens. */
  changeSettings(settings: KalmetraSettings): Promise<KalmetraSettings> {
    const headers = { 'X-Kalmetra-Request': 'change-settings', 'Content-Type': 'application/json' }
    return this.#request('/v1/settings', {}, headers, { method: 'PUT', body: JSON.stringify(settings) })
  }

  /** The alerts of Kalmetra Care showing now. */
  alerts(): Promise<AlertBoard> {
    return this.#request('/v1/care/alerts')
  }

  /**
   * The alerts showing now and again on each change, without end. When the connection drops it gives one board with
   * the state `lost` and tries again. Leave the loop or abort `signal` to stop.
   */
  followAlerts(options: FollowOptions = {}): AsyncGenerator<AlertBoard> {
    return this.#follow(ALERTS, options)
  }

  /** What became of the sounds of the alerts in the recording that is open. */
  alertStats(): Promise<AlertStats> {
    return this.#request('/v1/care/alerts/stats')
  }

  /** What the game shows the driver now, before any rule of the alerts. */
  signals(): Promise<Signals> {
    return this.#request('/v1/care/signals')
  }

  /** What the game shows the driver now and again on each change, without end, as `followAlerts` does. */
  followSignals(options: FollowOptions = {}): AsyncGenerator<Signals> {
    return this.#follow(SIGNALS, options)
  }

  #follow<Told>(stream: Stream<Told>, options: FollowOptions): AsyncGenerator<Told> {
    return follow(stream, (signal) => this.#answer(stream.path, { headers: { Accept: 'text/event-stream' }, signal }), options)
  }

  async #request<T>(path: string, query: object = {}, headers: Record<string, string> = {},
    change: { method: 'PUT' | 'POST'; body?: string } | null = null): Promise<T> {
    const parameters = new URLSearchParams()
    for (const [name, value] of Object.entries(query)) {
      if (value !== undefined) parameters.set(name, value instanceof Date ? value.toISOString() : String(value))
    }
    const search = parameters.toString()  // not `size`, which older Node and browsers lack
    const response = await this.#answer(`${path}${search ? `?${search}` : ''}`, {
      ...change, headers: { Accept: 'application/json', ...headers }, signal: AbortSignal.timeout(this.#timeoutMs),
    })
    return await response.json().catch((failure: unknown) => this.#unavailable(failure)) as T
  }

  async #answer(path: string, init: RequestInit): Promise<Response> {
    const fetcher: Fetch = this.#fetch ?? globalThis.fetch  // looked up on each call, so a page or a test can replace it
    let response: Response
    try {
      response = await fetcher(this.#baseUrl + path, init)
    } catch (failure) {
      return this.#unavailable(failure)
    }
    if (!response.ok) throw await apiError(response)
    return response
  }

  #unavailable(failure: unknown): never {
    throw new KalmetraUnavailable(`no Kalmetra API at ${this.#baseUrl || 'this page'}: ${String(failure)}`, { cause: failure })
  }
}

async function apiError(response: Response): Promise<KalmetraError> {
  const body = await response.json().catch(() => null)
  const error = body?.error
  // The dashboard program answers when the API behind it is down.
  if (error?.code === 'api-unavailable') return new KalmetraUnavailable('the Kalmetra API behind this address is not running')
  return typeof error?.code === 'string'
    ? new KalmetraApiError(response.status, error.code, String(error.message ?? ''))
    : new KalmetraApiError(response.status, 'http-error', response.statusText)
}
