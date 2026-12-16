import { KalmetraApiError, KalmetraUnavailable } from './errors.js'
import type { AlertBoard, Signals } from './models.js'

/** Where a stream is, and what stands for what it tells while the connection is lost. */
export interface Stream<Told> { path: string; lost: Told }

export const ALERTS: Stream<AlertBoard> = {
  path: '/v1/care/alerts/stream', lost: { schema: 'kalmetra.care.alerts.v1', state: 'lost', alerts: [] },
}
export const SIGNALS: Stream<Signals> = {
  path: '/v1/care/signals/stream', lost: {
    schema: 'kalmetra.care.signals.v1', state: 'lost', moments: [], signals: {
      flag: null, safety_car: null, in_pit_lane: null, pit_limiter: null, pit_speed_margin_kmh: null,
      pending_penalties: null, track_limit_warnings: null, lap_invalid: null, overtake_aid: null,
      car_alongside: null, driving: null,
    },
  },
}

export interface FollowOptions {
  /** Stops following, even while waiting for a change. */
  signal?: AbortSignal
  retryAfterMs?: number
  /** How long without a word from the API counts as a lost connection; it gives a sign of life every 15 s. */
  silenceMs?: number
}

/** What the API tells, as it comes; `lost` once when the connection drops, while it is tried again. */
export async function* follow<Told>(stream: Stream<Told>, connect: (signal: AbortSignal) => Promise<Response>,
  { signal, retryAfterMs = 2500, silenceMs = 35_000 }: FollowOptions): AsyncGenerator<Told> {
  let lost = false
  while (!signal?.aborted) {
    const connection = new AbortController()
    const stop = () => connection.abort()
    signal?.addEventListener('abort', stop)
    try {
      for await (const event of events(connect, connection, silenceMs)) {
        if (signal?.aborted) return
        const told = read(stream, event)
        lost = false
        yield told
      }
    } catch (failure) {
      // Asking again would not change a refusal, as in a Kalmetra without alerts.
      if (failure instanceof KalmetraApiError && failure.status < 500) throw failure
      if (!(failure instanceof KalmetraApiError || failure instanceof KalmetraUnavailable)) throw failure
    } finally {
      signal?.removeEventListener('abort', stop)
      connection.abort()
    }
    if (signal?.aborted) return
    if (!lost) {
      lost = true
      yield stream.lost
    }
    if (!signal?.aborted) await pause(retryAfterMs, signal)
  }
}

async function* events(connect: (signal: AbortSignal) => Promise<Response>, connection: AbortController,
  silenceMs: number): AsyncGenerator<string> {
  const heard = async <T>(answer: Promise<T>): Promise<T> => {
    const silence = setTimeout(() => connection.abort(), silenceMs)
    try {
      return await answer
    } finally {
      clearTimeout(silence)
    }
  }
  const reader = (await heard(connect(connection.signal))).body!.getReader()
  const decoder = new TextDecoder()
  let text = ''
  while (true) {
    const { done, value } = await heard(reader.read()).catch(unavailable)
    if (done) return
    text += decoder.decode(value, { stream: true })
    const whole = text.replaceAll('\r\n', '\n').split('\n\n')
    text = whole.pop()!
    for (const event of whole) {
      const data = event.split('\n').filter((line) => line.startsWith('data:')).map((line) => line.slice(5))
      if (data.length > 0) yield data.join('\n')
    }
  }
}

function read<Told>(stream: Stream<Told>, event: string): Told {
  try {
    const told = JSON.parse(event)
    const same = Object.entries(stream.lost as object).every(([field, like]) => kindOf(told[field]) === kindOf(like))
    if (!same) throw new TypeError('another program answers there')
    return told as Told
  } catch (failure) {
    return unavailable(failure)
  }
}

const kindOf = (value: unknown) => (Array.isArray(value) ? 'array' : value === null ? 'null' : typeof value)

function unavailable(failure: unknown): never {
  throw new KalmetraUnavailable(`the stream stopped: ${String(failure)}`, { cause: failure })
}

function pause(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const over = () => {
      clearTimeout(timer)
      signal?.removeEventListener('abort', over)
      resolve()
    }
    const timer = setTimeout(over, ms)
    signal?.addEventListener('abort', over)
  })
}
