import en from './en.json'
import ptBR from './pt-BR.json'

const BUNDLED: Record<string, Record<string, string>> = { en, 'pt-BR': ptBR }

export function ownMessages(language: string): Record<string, string> {
  return { ...en, ...BUNDLED[language] }
}
