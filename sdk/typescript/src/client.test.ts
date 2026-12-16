import { describe, expect, it, vi } from 'vitest'
import { KalmetraApiError, KalmetraClient, KalmetraUnavailable } from './index.js'

function answering(...bodies: { status?: number; body: unknown }[]) {
  const answers = [...bodies]
  return vi.fn(async (_url: string, _init?: RequestInit) => {
    const { status = 200, body } = answers.shift() ?? { body: null }
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), { status })
  })
}

const page = (labels: string[], total: number, offset = 0) => ({
  sessions: labels.map((label) => ({ id: `f1_25.${label}.1`, session_label: label })), total, limit: labels.length, offset,
})

describe('KalmetraClient', () => {
  it('asks the local API by default', async () => {
    const fetch = answering({ body: { name: 'kalmetra', version: '0.2.0', api_version: 1 } })

    expect(await new KalmetraClient({ fetch }).info()).toEqual({ name: 'kalmetra', version: '0.2.0', api_version: 1 })
    expect(fetch.mock.calls[0][0]).toBe('http://127.0.0.1:8720/v1/info')
  })

  it('sends only the filters given, in the form the API reads', async () => {
    const fetch = answering({ body: page([], 0) })
    const client = new KalmetraClient({ baseUrl: 'http://127.0.0.1:9000/', fetch })

    await client.sessions({ category: 'race', online: false, since: new Date('2026-12-13T17:00:00Z'), limit: 10 })

    const url = new URL(fetch.mock.calls[0][0])
    expect(url.origin + url.pathname).toBe('http://127.0.0.1:9000/v1/sessions')
    expect(Object.fromEntries(url.searchParams)).toEqual(
      { category: 'race', online: 'false', since: '2026-12-13T17:00:00.000Z', limit: '10' })
  })

  it('walks every session a page at a time', async () => {
    const fetch = answering({ body: page(['c', 'b'], 3) }, { body: page(['a'], 3, 2) })
    const labels: string[] = []

    for await (const session of new KalmetraClient({ fetch }).allSessions({ track: 'jeddah' }, 2)) {
      labels.push(session.session_label)
    }

    expect(labels).toEqual(['c', 'b', 'a'])
    expect(fetch.mock.calls.map(([url]) => new URL(url).search)).toEqual(
      ['?track=jeddah&limit=2&offset=0', '?track=jeddah&limit=2&offset=2'])
  })

  it('sends the filters where the address has no size to count them', async () => {
    vi.stubGlobal('URLSearchParams', class extends URLSearchParams {
      override get size(): number { return undefined as unknown as number }
    })
    const fetch = answering({ body: { laps: [] } })
    try {
      await new KalmetraClient({ fetch }).laps('f1_25.a.1', 3)
    } finally {
      vi.unstubAllGlobals()
    }

    expect(fetch.mock.calls[0][0]).toBe('http://127.0.0.1:8720/v1/sessions/f1_25.a.1/laps?car=3')
  })

  it('gives a session that moves to the next page once', async () => {
    const fetch = answering({ body: page(['c', 'b'], 3) }, { body: page(['b', 'a'], 4, 2) })
    const labels: string[] = []

    for await (const session of new KalmetraClient({ fetch }).allSessions({}, 2)) labels.push(session.session_label)

    expect(labels).toEqual(['c', 'b', 'a'])
  })

  it('keeps a session id whole in the address', async () => {
    const fetch = answering({ body: { laps: [{ lap_number: 1 }] } })

    expect(await new KalmetraClient({ fetch }).laps('f1_25.a/b.1', 3)).toEqual([{ lap_number: 1 }])
    expect(fetch.mock.calls[0][0]).toBe('http://127.0.0.1:8720/v1/sessions/f1_25.a%2Fb.1/laps?car=3')
  })

  it('gives the languages and the messages of one', async () => {
    const fetch = answering({ body: { languages: ['en', 'pt-BR'], default: 'en' } },
      { body: { language: 'pt-BR', messages: { 'dashboard.title': 'Kalmetra' } } })
    const client = new KalmetraClient({ fetch })

    expect(await client.languages()).toEqual({ languages: ['en', 'pt-BR'], default: 'en' })
    expect(await client.messages('pt-BR')).toEqual({ 'dashboard.title': 'Kalmetra' })
  })

  it('checks for a new version saying it was asked to', async () => {
    const update = { current_version: '1.0.0', latest_version: '1.1.0', newer: true,
      release_url: 'https://github.com/norisilva/kalmetra/releases/tag/v1.1.0', notes: 'Faster.',
      upgrade_command: 'python -m pip install --upgrade kalmetra' }
    const fetch = answering({ body: update })

    expect(await new KalmetraClient({ fetch }).checkUpdate()).toEqual(update)
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe('http://127.0.0.1:8720/v1/update')
    expect(new Headers(init?.headers).get('X-Kalmetra-Request')).toBe('check-update')
  })

  it('reads the settings', async () => {
    const settings = { telemetry_port: 20777, forward_port: null, configure_game: false }
    const fetch = answering({ body: settings })

    expect(await new KalmetraClient({ fetch }).settings()).toEqual(settings)
    expect(fetch.mock.calls[0][0]).toBe('http://127.0.0.1:8720/v1/settings')
  })

  it('opens the recordings folder with a request that says so', async () => {
    const folder = { path: 'C:\\Kalmetra\\recordings' }
    const fetch = answering({ body: folder })

    expect(await new KalmetraClient({ fetch }).openRecordingsFolder()).toEqual(folder)
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe('http://127.0.0.1:8720/v1/recordings/folder/open')
    expect(init?.method).toBe('POST')
    expect(new Headers(init?.headers).get('X-Kalmetra-Request')).toBe('open-folder')
  })

  it('reads the recorded game', async () => {
    const game = { id: 'f1_25', default_port: 20777, can_configure: true }
    const fetch = answering({ body: game })

    expect(await new KalmetraClient({ fetch }).recordedGame()).toEqual(game)
    expect(fetch.mock.calls[0][0]).toBe('http://127.0.0.1:8720/v1/settings/game')
  })

  it('changes the settings with a request that says so', async () => {
    const settings = { telemetry_port: 20778, forward_port: 20777, configure_game: true }
    const fetch = answering({ body: settings })

    expect(await new KalmetraClient({ fetch }).changeSettings(settings)).toEqual(settings)
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe('http://127.0.0.1:8720/v1/settings')
    expect(init?.method).toBe('PUT')
    expect(new Headers(init?.headers).get('X-Kalmetra-Request')).toBe('change-settings')
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json')
    expect(JSON.parse(String(init?.body))).toEqual(settings)
  })

  it('turns an API error into one with its status and code', async () => {
    const fetch = answering({ status: 404, body: { error: { code: 'session-not-found', message: 'No such session.' } } })

    const error = await new KalmetraClient({ fetch }).session('f1_25.missing.1').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(KalmetraApiError)
    expect(error).toMatchObject({ name: 'KalmetraApiError', status: 404, code: 'session-not-found', message: 'No such session.' })
  })

  it('still reports an error that is not the API own', async () => {
    const fetch = answering({ status: 502, body: '<html>Bad gateway</html>' })

    await expect(new KalmetraClient({ fetch }).info()).rejects.toMatchObject({ status: 502, code: 'http-error' })
  })

  it('tells apart an API that is not running, keeping the cause', async () => {
    const failure = new TypeError('fetch failed')
    const fetch = vi.fn(async () => { throw failure })

    const error = await new KalmetraClient({ fetch }).info().catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(KalmetraUnavailable)
    expect(error).toMatchObject({ name: 'KalmetraUnavailable', cause: failure })
  })

  it('reports a fetch that fails at once as any other', async () => {
    const fetch = () => { throw new TypeError('blocked') }

    await expect(new KalmetraClient({ fetch }).info()).rejects.toBeInstanceOf(KalmetraUnavailable)
  })

  it('takes a dashboard without its API as an API that is not running', async () => {
    const fetch = answering({ status: 502, body: { error: { code: 'api-unavailable' } } })

    await expect(new KalmetraClient({ fetch }).info()).rejects.toBeInstanceOf(KalmetraUnavailable)
  })

  it('tells apart another program at the address', async () => {
    const fetch = answering({ body: 'hello' })

    await expect(new KalmetraClient({ fetch }).info()).rejects.toBeInstanceOf(KalmetraUnavailable)
  })

  it('gives up on an answer whose body does not come in time', async () => {
    const fetch = vi.fn(async () => new Response(new ReadableStream({
      start(controller) { controller.error(new DOMException('The operation timed out.', 'TimeoutError')) },
    })))

    await expect(new KalmetraClient({ fetch }).info()).rejects.toBeInstanceOf(KalmetraUnavailable)
  })

  it('gives up on an API that does not answer in time', async () => {
    const fetch = vi.fn((_url: string, init?: RequestInit) => new Promise<Response>((_, reject) => {
      init?.signal?.addEventListener('abort', () => reject(init.signal?.reason))
    }))

    await expect(new KalmetraClient({ fetch, timeoutMs: 20 }).info()).rejects.toBeInstanceOf(KalmetraUnavailable)
  })

  it('uses the fetch of the moment when none is given', async () => {
    const fetch = answering({ body: { languages: [], default: 'en' } })
    vi.stubGlobal('fetch', fetch)
    try {
      await new KalmetraClient({ baseUrl: '' }).languages()
    } finally {
      vi.unstubAllGlobals()
    }

    expect(fetch.mock.calls[0][0]).toBe('/v1/locales')
  })
})
