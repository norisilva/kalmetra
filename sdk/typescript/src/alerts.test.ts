import { describe, expect, it, vi } from 'vitest'
import description from '../../openapi-care.json' with { type: 'json' }
import { type Alert, type AlertBoard, KalmetraClient } from './index.js'

const alert = {
  id: 1, alert: 'blue_flag', priority: 2, side: 'both', at: 1797181509.25, params: {}, text_key: 'care.alert.blue_flag',
} satisfies Alert
const playing = { schema: 'kalmetra.care.alerts.v1', state: 'playing', alerts: [alert] } satisfies AlertBoard
const quiet: AlertBoard = { ...playing, alerts: [] }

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

async function take(count: number, boards: AsyncGenerator<AlertBoard>) {
  const taken: AlertBoard[] = []
  for await (const board of boards) {
    taken.push(board)
    if (taken.length === count) break
  }
  return taken
}

describe('the alerts of Kalmetra Care', () => {
  it.each([['Board', playing], ['LiveAlert', alert]])('have every field of the contract in %s', (model, example) => {
    const schemas = description.components.schemas as unknown as Record<string, { properties: object; required: string[] }>
    expect(Object.keys(example).sort()).toEqual(Object.keys(schemas[model].properties).sort())
    expect([...schemas[model].required].sort()).toEqual(Object.keys(example).sort())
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

  it.each(['null', '{"hello":1}', 'hello'])('take %s, which is no board, as a lost connection', async (other) => {
    const fetch = answering(() => events(`data: ${other}\n\n`), () => events(event(quiet)))

    const boards = await take(2, new KalmetraClient({ fetch }).followAlerts({ retryAfterMs: 1 }))

    expect(boards.map((board) => board.state)).toEqual(['lost', 'playing'])
  })

  it('are an error, not a wait without end, in a Kalmetra without them', async () => {
    const fetch = answering(() => new Response('', { status: 404 }))

    await expect(take(1, new KalmetraClient({ fetch }).followAlerts())).rejects.toMatchObject({ status: 404 })
  })
})
