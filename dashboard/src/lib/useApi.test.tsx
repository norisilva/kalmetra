import { act, renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { useApi } from './useApi'

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((done) => { resolve = done })
  return { promise, resolve }
}

describe('useApi', () => {
  it('drops an answer that arrives after a newer request', async () => {
    const first = deferred<string>()
    const second = deferred<string>()
    const answers: Record<string, Promise<string>> = { a: first.promise, b: second.promise }
    const { result, rerender } = renderHook(({ key }) => useApi(() => answers[key], [key]), { initialProps: { key: 'a' } })

    rerender({ key: 'b' })
    await act(async () => second.resolve('b'))
    await act(async () => first.resolve('a'))

    expect(result.current.data).toBe('b')
  })

  it('keeps what it had while the next answer is on its way', async () => {
    const next = deferred<string>()
    const answers: Record<string, Promise<string>> = { a: Promise.resolve('a'), b: next.promise }
    const { result, rerender } = renderHook(({ key }) => useApi(() => answers[key], [key]), { initialProps: { key: 'a' } })
    await act(async () => {})

    rerender({ key: 'b' })

    expect(result.current).toMatchObject({ data: 'a', loading: true })
  })
})
