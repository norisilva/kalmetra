import { KalmetraApiError, KalmetraUnavailable } from './errors.js'
import type { AlertBoard } from './models.js'

const LOST: AlertBoard = { schema: 'kalmetra.care.alerts.v1', state: 'lost', alerts: [] }

export interface FollowOptions {
  /** Stops following, even while waiting for a change. */
  signal?: AbortSignal
  retryAfterMs?: number
  /** How long without a word from the API counts as a lost connection; it gives a sign of life every 15 s. */
  silenceMs?: number
}

/** Each board as it comes; `lost` once when the connection drops, while it is tried again. */
export async function* follow(connect: (signal: AbortSignal) => Promise<Response>,
  { signal, retryAfterMs = 2500, silenceMs = 35_000 }: FollowOptions): AsyncGenerator<AlertBoard> {
  let lost = false
  while (!signal?.aborted) {
    const connection = new AbortController()
    const stop = () => connection.abort()
    signal?.addEventListener('abort', stop)
    try {
      for await (const board of boards(connect, connection, silenceMs)) {
        if (signal?.aborted) return
        lost = false
        yield board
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
      yield LOST
    }
    if (!signal?.aborted) await pause(retryAfterMs, signal)
  }
}

async function* boards(connect: (signal: AbortSignal) => Promise<Response>, connection: AbortController,
  silenceMs: number): AsyncGenerator<AlertBoard> {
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
    const events = text.replaceAll('\r\n', '\n').split('\n\n')
    text = events.pop()!
    for (const event of events) {
      const data = event.split('\n').filter((line) => line.startsWith('data:')).map((line) => line.slice(5))
      if (data.length > 0) yield board(data.join('\n'))
    }
  }
}

function board(text: string): AlertBoard {
  try {
    const read = JSON.parse(text) as AlertBoard | null
    if (!Array.isArray(read?.alerts)) throw new TypeError('not a board of alerts')
    return read
  } catch (failure) {
    return unavailable(failure)
  }
}

function unavailable(failure: unknown): never {
  throw new KalmetraUnavailable(`the alerts stopped: ${String(failure)}`, { cause: failure })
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
