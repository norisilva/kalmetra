import { useEffect, useState } from 'react'

export type AlertSide = 'both' | 'left' | 'right'
export interface LiveAlert { id: number; alert: string; priority: number; side: AlertSide; at: number; params: { count?: number } }
export type RecorderState = 'playing' | 'waiting' | 'off' | 'absent'
export type CareState = RecorderState | 'lost'
export interface LiveBoard { state: RecorderState; alerts: LiveAlert[] }
/** What a profile sets; the rest of the preferences stays as it is. */
export interface ProfileChoices {
  sound: boolean; muted: string[]; car_alongside_repeat: number; large_text: boolean; read_out: boolean
}
export interface CareProfile extends ProfileChoices { name: string }
export interface CarePreferences extends ProfileChoices { enabled: boolean; volume: number; break_every: number }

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

const BREAK = 'break_reminder'  // kept as it is by every profile
const CHANNEL = 'kalmetra-care-preferences'  // every window of the dashboard in this browser

export function withProfile(preferences: CarePreferences, { name: _, ...choices }: CareProfile): CarePreferences {
  return { ...preferences, ...choices, muted: [...choices.muted, ...preferences.muted.filter((alert) => alert === BREAK)] }
}

/** The profile the preferences are equal to, or none once something in them was changed. */
export function profileOf(preferences: CarePreferences, profiles: CareProfile[]): string | null {
  const same = (one: string[], other: string[]) => one.length === other.length && one.every((name) => other.includes(name))
  const muted = preferences.muted.filter((alert) => alert !== BREAK)
  return profiles.find((profile) => profile.sound === preferences.sound && same(profile.muted, muted)
    && profile.car_alongside_repeat === preferences.car_alongside_repeat
    && profile.large_text === preferences.large_text && profile.read_out === preferences.read_out)?.name ?? null
}

export const care = {
  preferences: () => call<CarePreferences>('/v1/care/preferences'),
  alertNames: async () => (await call<{ alerts: string[] }>('/v1/care/preferences/alerts')).alerts,
  profiles: async () => (await call<{ profiles: CareProfile[] }>('/v1/care/preferences/profiles')).profiles,
  save: async (preferences: CarePreferences) => {
    const saved = await call<CarePreferences>('/v1/care/preferences', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-Kalmetra-Request': ASKED },
      body: JSON.stringify(preferences),
    })
    const channel = new BroadcastChannel(CHANNEL)
    channel.postMessage(saved)
    channel.close()
    return saved
  },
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

export type Reading = Pick<CarePreferences, 'large_text' | 'read_out'>

/** How the page of the alerts is to be read: as saved, each time the connection opens, and when a window changes it. */
export function useReading(connected: boolean): Reading {
  const [reading, setReading] = useState<Reading>({ large_text: false, read_out: true })
  useEffect(() => {
    const channel = new BroadcastChannel(CHANNEL)
    channel.onmessage = (event: MessageEvent<CarePreferences>) => setReading(event.data)
    return () => channel.close()
  }, [])
  useEffect(() => {
    if (connected) care.preferences().then(setReading, () => undefined)  // the alerts matter more than how large they are
  }, [connected])
  return reading
}
