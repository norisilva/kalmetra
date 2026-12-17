import { useEffect, useState } from 'react'

export type Route = { page: 'sessions' } | { page: 'session'; id: string } | { page: 'module'; name: string }

const SESSION = /^#\/sessions\/(.+)$/

/** `modules` are the names of the pages that modules add, as in `#/alerts`. */
export function parseRoute(hash: string, modules: string[] = []): Route {
  const named = /^#\/([^/]+)$/.exec(hash)
  if (named && modules.includes(named[1])) return { page: 'module', name: named[1] }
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

export function useRoute(modules: string[] = []): Route {
  const [route, setRoute] = useState(() => parseRoute(window.location.hash, modules))
  useEffect(() => {
    const follow = () => setRoute(parseRoute(window.location.hash, modules))
    window.addEventListener('hashchange', follow)
    return () => window.removeEventListener('hashchange', follow)
  }, [modules.join()])
  return route
}
