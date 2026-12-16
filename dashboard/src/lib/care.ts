import { useEffect, useState } from 'react'

export type AlertSide = 'both' | 'left' | 'right'
export interface LiveAlert { id: number; alert: string; priority: number; side: AlertSide; at: number; params: { count?: number } }
export type RecorderState = 'playing' | 'waiting' | 'off' | 'absent'
export type CareState = RecorderState | 'lost'
export interface LiveBoard { state: RecorderState; alerts: LiveAlert[] }
export interface CarePreferences { enabled: boolean; sound: boolean; volume: number; muted: string[] }

const ASKED = 'change-care-preferences'

export class CareUnavailable extends Error {}
export class CareRefused extends Error {}

async function answer<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => null)
  if (response.ok) return body as T
  const message: unknown = body?.error?.message
  throw typeof message === 'string' ? new CareRefused(message) : new CareUnavailable()
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  try {
    return await answer<T>(await fetch(path, init))
  } catch (failure) {
    throw failure instanceof CareRefused ? failure : new CareUnavailable()
  }
}

export const care = {
  preferences: () => call<CarePreferences>('/v1/care/preferences'),
  alertNames: async () => (await call<{ alerts: string[] }>('/v1/care/preferences/alerts')).alerts,
  save: (preferences: CarePreferences) => call<CarePreferences>('/v1/care/preferences', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-Kalmetra-Request': ASKED },
    body: JSON.stringify(preferences),
  }),
}

const RETRY_AFTER_MS = 2500

export type Connection = { connected: boolean; board: LiveBoard | null }

/** The alerts that hold now, followed as the recorder tells them; the browser reconnects by itself. */
export function useLiveAlerts(retryAfterMs = RETRY_AFTER_MS): Connection {
  const [connection, setConnection] = useState<Connection>({ connected: false, board: null })
  useEffect(() => {
    let source: EventSource | null = null
    let retry: ReturnType<typeof setTimeout> | undefined
    const connect = () => {
      const opened = new EventSource('/v1/care/alerts/stream')
      source = opened
      opened.onmessage = (event) => setConnection({ connected: true, board: JSON.parse(event.data) as LiveBoard })
      opened.onerror = () => {
        setConnection((current) => ({ ...current, connected: false }))
        // Given an error answer, such as the API not being up yet, the browser gives up for good: try again by hand.
        if (opened.readyState === EventSource.CLOSED) {
          opened.close()
          retry = setTimeout(connect, retryAfterMs)
        }
      }
    }
    connect()
    return () => {
      clearTimeout(retry)
      source?.close()
    }
  }, [retryAfterMs])
  return connection
}
