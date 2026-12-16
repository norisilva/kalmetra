import { KalmetraApiError } from 'kalmetra-sdk'
import { FolderOpen } from 'lucide-react'
import { useState } from 'react'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { HeaderPanel } from './HeaderPanel'
import { Button } from './ui/button'

/** Has Kalmetra show the recordings folder in the file manager: a web page cannot open a folder itself. */
export function RecordingsFolder() {
  const { t } = useI18n()
  const [opening, setOpening] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)

  const open = async () => {
    setOpening(true)
    setFailure(null)
    try {
      await api.openRecordingsFolder()
    } catch (error) {
      setFailure(error instanceof KalmetraApiError && error.message !== '' ? error.message : t('dashboard.folder.unavailable'))
    } finally {
      setOpening(false)
    }
  }

  return (
    <div className="relative">
      <Button variant="ghost" size="sm" aria-label={t('dashboard.folder.open')} disabled={opening} onClick={open}>
        <FolderOpen />
        <span className="hidden md:inline">{t('dashboard.folder.label')}</span>
      </Button>
      {failure !== null && (
        <HeaderPanel role="alert" closeLabel={t('dashboard.folder.close')} onClose={() => setFailure(null)}
          className="w-[min(24rem,90vw)]">
          <p>{failure}</p>
        </HeaderPanel>
      )}
    </div>
  )
}
