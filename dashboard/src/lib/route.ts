import { useEffect, useState } from 'react'

export type Route = { page: 'sessions' } | { page: 'session'; id: string }

const SESSION = /^#\/sessions\/(.+)$/

export function parseRoute(hash: string): Route {
  const session = SESSION.exec(hash)
  if (!session) return { page: 'sessions' }
  try {
    return { page: 'session', id: decodeURIComponent(session[1]) }
  } catch {
    return { page: 'sessions' }
  }
}

export function sessionHref(id: string): string {
  return `#/sessions/${encodeURIComponent(id)}`
}

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parseRoute(window.location.hash))
  useEffect(() => {
    const follow = () => setRoute(parseRoute(window.location.hash))
    window.addEventListener('hashchange', follow)
    return () => window.removeEventListener('hashchange', follow)
  }, [])
  return route
}
