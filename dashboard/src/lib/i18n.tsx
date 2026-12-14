import { createContext, type ReactNode, useContext, useMemo } from 'react'

export type Messages = Record<string, string>
type Params = Record<string, string | number>

export interface Translate {
  (key: string, params?: Params): string
  nameOf(prefix: string, code: string): string
  has(key: string): boolean
}

export function translator(messages: Messages): Translate {
  const translate = ((key: string, params: Params = {}) =>
    (messages[key] ?? key).replace(/\{(\w+)\}/g, (placeholder, name: string) =>
      name in params ? String(params[name]) : placeholder)) as Translate
  translate.nameOf = (prefix, code) => messages[`${prefix}.${code}`] ?? code
  translate.has = (key) => key in messages
  return translate
}

interface I18n {
  language: string
  t: Translate
}

const I18nContext = createContext<I18n | null>(null)

export function I18nProvider({ language, messages, children }: { language: string; messages: Messages; children: ReactNode }) {
  const value = useMemo(() => ({ language, t: translator(messages) }), [language, messages])
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

export function useI18n(): I18n {
  const i18n = useContext(I18nContext)
  if (i18n === null) throw new Error('useI18n needs an I18nProvider')
  return i18n
}
