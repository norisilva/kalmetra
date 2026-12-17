import { Moon, Sun } from 'lucide-react'
import { Fragment, useEffect, useState } from 'react'
import { ownMessages } from '@/locales'
import { ErrorMessage } from '@/components/ErrorMessage'
import { RecordingsFolder } from '@/components/RecordingsFolder'
import { Settings } from '@/components/Settings'
import { UpdateCheck } from '@/components/UpdateCheck'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'
import { I18nProvider, type Messages, useI18n } from '@/lib/i18n'
import { useRoute } from '@/lib/route'
import { useApi } from '@/lib/useApi'
import { SessionPage } from '@/pages/SessionPage'
import { SessionsPage } from '@/pages/SessionsPage'
import { MODULES } from '@/modules'

const LANGUAGE_KEY = 'kalmetra.language'
const THEME_KEY = 'kalmetra.theme'
// The dashboard's own texts are bundled, so it can still explain itself when the API cannot be reached.
const FALLBACK: Messages = ownMessages('en')

async function loadLanguage(wanted: string | null) {
  const offer = await api.languages()
  const language = wanted !== null && offer.languages.includes(wanted) ? wanted : offer.default
  return { languages: offer.languages, language, messages: { ...ownMessages(language), ...(await api.messages(language)) } }
}

function useDarkTheme(): [boolean, () => void] {
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem(THEME_KEY)
    return saved === null ? (window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? true) : saved === 'dark'
  })
  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
  }, [dark])
  const toggle = () => setDark((current) => {
    localStorage.setItem(THEME_KEY, current ? 'light' : 'dark')
    return !current
  })
  return [dark, toggle]
}

export default function App() {
  const [wanted, setWanted] = useState(() => localStorage.getItem(LANGUAGE_KEY))
  const loaded = useApi(() => loadLanguage(wanted), [wanted])
  const choose = (language: string) => {
    localStorage.setItem(LANGUAGE_KEY, language)
    setWanted(language)
  }
  const language = loaded.data?.language ?? 'en'

  useEffect(() => {
    document.documentElement.lang = language
  }, [language])

  return (
    <I18nProvider language={language} messages={loaded.data?.messages ?? FALLBACK}>
      <Shell languages={loaded.data?.languages ?? []} onLanguage={choose}>
        {loaded.error ? <ErrorMessage error={loaded.error} onRetry={loaded.reload} />
          : loaded.data === null ? null : <Page />}
      </Shell>
    </I18nProvider>
  )
}

function Page() {
  const route = useRoute(MODULES.map((module) => module.route))
  if (route.page === 'module') {
    const Module = MODULES.find((module) => module.route === route.name)!.Page
    return <Module />
  }
  return route.page === 'session' ? <SessionPage key={route.id} id={route.id} /> : <SessionsPage />
}

function Shell({ languages, onLanguage, children }: { languages: string[]; onLanguage: (language: string) => void; children: React.ReactNode }) {
  const { t, language } = useI18n()
  const [dark, toggleTheme] = useDarkTheme()
  const languageName = (code: string) => new Intl.DisplayNames([language], { type: 'language' }).of(code) ?? code

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b bg-background/80 backdrop-blur">
        <div className="relative mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
          <a href="#/" className="flex items-baseline gap-3">
            <span className="flex items-center gap-2.5 text-[21px] font-semibold lowercase tracking-[-0.02em]">
              {/* The mark on its own square in the light theme, as on the site in the dark one. */}
              <img src="/favicon.svg" alt="" className="size-8 dark:hidden" />
              <img src="/kalmetra-mark-plain.svg" alt="" className="hidden size-8 dark:block" />
              {t('dashboard.title')}
            </span>
            <span className="hidden whitespace-nowrap text-sm text-muted-foreground sm:inline">{t('dashboard.subtitle')}</span>
          </a>
          <div className="flex flex-wrap items-center gap-2">
            {MODULES.map(({ route, navLabel, Controls }) => (
              <Fragment key={route}>
                <a href={`#/${route}`} className="rounded-md px-3 py-1.5 text-sm font-medium hover:bg-accent">{t(navLabel)}</a>
                {Controls && <Controls />}
              </Fragment>
            ))}
            <UpdateCheck />
            <RecordingsFolder />
            <Settings />
            {languages.length > 0 && (
              <select
                aria-label={t('dashboard.language')}
                value={language}
                onChange={(event) => onLanguage(event.target.value)}
                className="h-9 rounded-md border bg-card px-2 text-sm"
              >
                {languages.map((code) => <option key={code} value={code}>{languageName(code)}</option>)}
              </select>
            )}
            <Button variant="ghost" size="icon" aria-label={t(dark ? 'dashboard.theme.light' : 'dashboard.theme.dark')} onClick={toggleTheme}>
              {dark ? <Sun /> : <Moon />}
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
    </div>
  )
}
