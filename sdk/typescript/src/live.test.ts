import { describe, expect, it, vi } from 'vitest'
import description from '../../openapi-care.json' with { type: 'json' }
import {
  type Alert, type AlertBoard, type AlertStats, KalmetraClient, type Moment, type Signals, type SignalStates, type SoundCounts,
} from './index.js'

const alert = {
  id: 1, alert: 'blue_flag', priority: 2, side: 'both', at: 1797181509.25, params: {}, text_key: 'care.alert.blue_flag',
} satisfies Alert
const playing = { schema: 'kalmetra.care.alerts.v1', state: 'playing', alerts: [alert] } satisfies AlertBoard
const quiet: AlertBoard = { ...playing, alerts: [] }

const states = {
  flag: 'blue', safety_car: 'none', in_pit_lane: false, pit_limiter: false, pit_speed_margin_kmh: null,
  pending_penalties: 0, track_limit_warnings: 1, lap_invalid: false, overtake_aid: 'wing',
  car_alongside: 'left', driving: true,
} satisfies SignalStates
const moment = { id: 1, moment: 'start_light', at: 1797181509.25, params: { count: 3 } } satisfies Moment
const told = { schema: 'kalmetra.care.signals.v1', state: 'playing', signals: states, moments: [moment] } satisfies Signals
const sound = { played: 3, expired: 0, queue_full: 0, muted: 0, no_output: 0 } satisfies SoundCounts
const stats = { state: 'playing', sound } satisfies AlertStats

const event = (board: object) => `data: ${JSON.stringify(board)}\n\n`

function events(...chunks: (string | Uint8Array)[]) {
  return new Response(new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(typeof chunk === 'string' ? new TextEncoder().encode(chunk) : chunk)
      controller.close()
    },
  }))
}

const answering = (...answers: (() => Response)[]) =>
  vi.fn(async (_url: string, _init: RequestInit) => (answers.length > 1 ? answers.shift()! : answers[0])())

async function take<Told>(count: number, boards: AsyncGenerator<Told>) {
  const taken: Told[] = []
  for await (const board of boards) {
    taken.push(board)
    if (taken.length === count) break
  }
  return taken
}

describe('the alerts of Kalmetra Care', () => {
  it.each([
    ['Board', playing], ['LiveAlert', alert], ['Signals', told], ['SignalStates', states], ['Moment', moment],
    ['AlertStats', stats], ['SoundCounts', sound],
  ])('have every field of the contract in %s', (model, example) => {
    const schemas = description.components.schemas as unknown as Record<string, { properties: object; required: string[] }>
    expect(Object.keys(example).sort()).toEqual(Object.keys(schemas[model].properties).sort())
    expect([...schemas[model].required].sort()).toEqual(Object.keys(example).sort())
  })

  it.each([
    ['Board', playing], ['LiveAlert', alert], ['Signals', told], ['SignalStates', states], ['Moment', moment],
    ['AlertStats', stats], ['SoundCounts', sound],
  ])('have the types of the contract in %s', (model, example) => {
    type Field = { type?: string; $ref?: string; anyOf?: Field[] }
    const schemas = description.components.schemas as unknown as Record<string, Field & { properties: Record<string, Field> }>
    const kinds = (field: Field): string[] => {
      if (field.anyOf) return field.anyOf.flatMap(kinds)
      if (field.$ref) return kinds(schemas[field.$ref.split('/').pop()!])
      return [field.type === 'integer' ? 'number' : field.type!]
    }
    for (const [name, value] of Object.entries(example)) {
      const kind = Array.isArray(value) ? 'array' : value === null ? 'null' : typeof value
      expect(kinds(schemas[model].properties[name]), name).toContain(kind)
    }
  })

  it('are read once', async () => {
    const fetch = answering(() => new Response(JSON.stringify(playing)))

    expect(await new KalmetraClient({ fetch }).alerts()).toEqual(playing)
    expect(fetch.mock.calls[0][0]).toBe('http://127.0.0.1:8720/v1/care/alerts')
  })

  it('come one board at a time, however the bytes are split', async () => {
    const bytes = new TextEncoder().encode(`: still here\n\n${event({ ...playing, note: 'é' })}${event(quiet)}`)
    const accent = bytes.indexOf(0xc3) + 1
    const fetch = answering(() => events(bytes.slice(0, 5), bytes.slice(5, accent), bytes.slice(accent)))

    expect(await take(2, new KalmetraClient({ fetch }).followAlerts())).toEqual([{ ...playing, note: 'é' }, quiet])
    expect(fetch.mock.calls[0][0]).toBe('http://127.0.0.1:8720/v1/care/alerts/stream')
  })

  it('have the signals behind them in a stream of their own', async () => {
    const fetch = answering(() => events(event(told)))

    const [first, lost] = await take(2, new KalmetraClient({ fetch }).followSignals())

    expect(first).toEqual(told)
    expect(lost.state).toBe('lost')
    expect(Object.keys(lost.signals)).toEqual(Object.keys(states))
    expect(Object.values(lost.signals).every((value) => value === null)).toBe(true)
    expect(fetch.mock.calls[0][0]).toBe('http://127.0.0.1:8720/v1/care/signals/stream')
  })

  it.each([['signals', told], ['alertStats', stats]] as const)('answer %s once', async (call, answer) => {
    const fetch = answering(() => new Response(JSON.stringify(answer)))

    expect(await new KalmetraClient({ fetch })[call]()).toEqual(answer)
  })

  it('tell a lost connection once, then come again', async () => {
    const down = () => new Response('{"error":{"code":"api-unavailable"}}', { status: 502 })
    const fetch = answering(() => events(event(quiet)), down, () => { throw new TypeError('fetch failed') },
      () => events(event(quiet)))

    const boards = await take(3, new KalmetraClient({ fetch }).followAlerts({ retryAfterMs: 1 }))

    expect(boards.map((board) => board.state)).toEqual(['playing', 'lost', 'playing'])
    expect(boards[1].alerts).toEqual([])
  })

  it('count as lost when not even the sign of life comes', async () => {
    const fetch = vi.fn(async (_url: string, init: RequestInit) => new Response(new ReadableStream({
      start(controller) { init.signal?.addEventListener('abort', () => controller.error(init.signal?.reason)) },
    })))

    const [board] = await take(1, new KalmetraClient({ fetch }).followAlerts({ silenceMs: 20 }))

    expect(board.state).toBe('lost')
  })

  it('end when the program asks, even while waiting', async () => {
    const stop = new AbortController()
    const fetch = vi.fn(async (_url: string, init: RequestInit) => new Response(new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode(event(quiet)))
        init.signal?.addEventListener('abort', () => controller.error(init.signal?.reason))
      },
    })))
    const seen: string[] = []

    for await (const board of new KalmetraClient({ fetch }).followAlerts({ signal: stop.signal })) {
      seen.push(board.state)
      setTimeout(() => stop.abort(), 5)
    }

    expect(seen).toEqual(['playing'])
    expect(fetch).toHaveBeenCalledTimes(1)
  })

  it('end at once when the program stops on a lost connection', async () => {
    const stop = new AbortController()
    const client = new KalmetraClient({ fetch: answering(() => new Response('', { status: 500 })) })
    const started = Date.now()

    for await (const board of client.followAlerts({ signal: stop.signal, retryAfterMs: 3000 })) {
      expect(board.state).toBe('lost')
      stop.abort()
    }

    expect(Date.now() - started).toBeLessThan(1000)
  })

  it('give nothing more after the program stops, even what came together', async () => {
    const stop = new AbortController()
    const client = new KalmetraClient({ fetch: answering(() => events(event(playing) + event(quiet))) })
    const seen: AlertBoard[] = []

    for await (const board of client.followAlerts({ signal: stop.signal })) {
      seen.push(board)
      stop.abort()
    }

    expect(seen).toEqual([playing])
  })

  it.each(['null', '{"hello":1}', 'hello', '{"schema":"x","state":"playing","alerts":1}'])('take %s, which is no board, as a lost connection', async (other) => {
    const fetch = answering(() => events(`data: ${other}\n\n`), () => events(event(quiet)))

    const boards = await take(2, new KalmetraClient({ fetch }).followAlerts({ retryAfterMs: 1 }))

    expect(boards.map((board) => board.state)).toEqual(['lost', 'playing'])
  })

  it('are an error, not a wait without end, in a Kalmetra without them', async () => {
    const fetch = answering(() => new Response('', { status: 404 }))

    await expect(take(1, new KalmetraClient({ fetch }).followAlerts())).rejects.toMatchObject({ status: 404 })
  })
})
