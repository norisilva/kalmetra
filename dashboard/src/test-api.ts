import { vi } from 'vitest'

type Answer = unknown | ((url: URL, init?: RequestInit) => unknown)

const FAILURE = Symbol('failure')

export function apiFailure(status: number, code: string, withMessage = true) {
  return { [FAILURE]: true, status, code, withMessage }
}

/** Answers fetch from a table of paths; a path missing from it answers like the API's 404. */
export function fakeApi(answers: Record<string, Answer>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), 'http://127.0.0.1:8720')
    const answer = answers[url.pathname]
    if (answer === undefined) {
      return new Response(JSON.stringify({ error: { code: 'not-found', message: 'not found' } }), { status: 404 })
    }
    const body = typeof answer === 'function' ? answer(url, init) : answer
    if (body !== null && typeof body === 'object' && FAILURE in body) {
      const { status, code, withMessage } = body as unknown as { status: number; code: string; withMessage: boolean }
      const error = withMessage ? { code, message: `message of ${code}` } : { code }
      return new Response(JSON.stringify({ error }), { status })
    }
    return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export function requestedUrls(fetchMock: ReturnType<typeof fakeApi>): URL[] {
  return fetchMock.mock.calls.map(([input]) => new URL(String(input), 'http://127.0.0.1:8720'))
}
