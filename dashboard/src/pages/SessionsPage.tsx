import { useState } from 'react'
import { Choice } from '@/components/Choice'
import { ErrorMessage } from '@/components/ErrorMessage'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Session } from 'kalmetra-sdk'
import { api } from '@/lib/api'
import { dateTime, duration, lapTime, orDash } from '@/lib/format'
import { useI18n } from '@/lib/i18n'
import { sessionName, trackName } from '@/lib/names'
import { sessionHref } from '@/lib/route'
import { useApi } from '@/lib/useApi'
import { cn } from '@/lib/utils'

const PAGE_SIZE = 50
const CATEGORIES = ['practice', 'qualifying', 'race', 'time_trial']

export function SessionsPage() {
  const { t } = useI18n()
  const [category, setCategory] = useState<string | undefined>()
  const [online, setOnline] = useState<boolean | undefined>()
  const [offset, setOffset] = useState(0)
  const page = useApi(() => api.sessions({ category, online, limit: PAGE_SIZE, offset }), [category, online, offset])
  const filter = <T,>(set: (value: T) => void) => (value: T) => {
    set(value)
    setOffset(0)
  }

  return (
    <Card>
      <CardHeader>
        <h1 className="text-lg font-semibold leading-none tracking-tight">{t('dashboard.sessions.title')}</h1>
        <div className="flex flex-wrap gap-2">
          <Choice
            label={t('dashboard.filter.category')}
            value={category}
            onChange={filter(setCategory)}
            options={[{ value: undefined, label: t('dashboard.filter.all') },
              ...CATEGORIES.map((code) => ({ value: code, label: t(`dashboard.category.${code}`) }))]}
          />
          <Choice
            label={t('dashboard.filter.network')}
            value={online}
            onChange={filter(setOnline)}
            options={[{ value: undefined, label: t('dashboard.filter.all') },
              { value: true, label: t('dashboard.filter.online') }, { value: false, label: t('dashboard.filter.offline') }]}
          />
        </div>
      </CardHeader>
      <CardContent>
        {page.error ? <ErrorMessage error={page.error} onRetry={page.reload} />
          : page.data === null ? <p className="py-10 text-center text-muted-foreground">{t('dashboard.loading')}</p>
            : page.data.sessions.length === 0 ? <p className="py-10 text-center text-muted-foreground">{t('dashboard.sessions.empty')}</p>
              : (
                <div aria-busy={page.loading} className={cn('transition-opacity', page.loading && 'opacity-60')}>
                  <SessionTable sessions={page.data.sessions} />
                  <Pages total={page.data.total} offset={offset} onMove={setOffset} />
                </div>
              )}
      </CardContent>
    </Card>
  )
}

function SessionTable({ sessions }: { sessions: Session[] }) {
  const { t, language } = useI18n()
  return (
    <Table aria-label={t('dashboard.sessions.title')}>
      <TableHeader>
        <TableRow>
          {['date', 'session', 'track', 'result', 'best_lap', 'laps', 'duration'].map((column) => (
            <TableHead key={column}>{t(`dashboard.column.${column}`)}</TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {sessions.map((session) => (
          <TableRow key={session.id}>
            <TableCell className="text-muted-foreground">{dateTime(session.started_at, language)}</TableCell>
            <TableCell>
              <span className="flex items-center gap-2">
                <span>{sessionName(t, session)}</span>
                {session.online !== null && (
                  <Badge variant="secondary">{t(session.online ? 'dashboard.session.online' : 'dashboard.session.offline')}</Badge>
                )}
              </span>
            </TableCell>
            <TableCell>
              <a href={sessionHref(session.id)} className="font-medium underline-offset-4 hover:text-primary hover:underline">
                {session.track ? trackName(t, session) : sessionName(t, session)}
              </a>
            </TableCell>
            <TableCell className="font-semibold">
              {session.player?.final_position ? t('dashboard.position', { position: session.player.final_position }) : '—'}
            </TableCell>
            <TableCell>{lapTime(session.player?.best_lap_ms ?? null)}</TableCell>
            <TableCell>{orDash(session.player?.laps_completed ?? null)}</TableCell>
            <TableCell>{duration(Date.parse(session.ended_at) - Date.parse(session.started_at))}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function Pages({ total, offset, onMove }: { total: number; offset: number; onMove: (offset: number) => void }) {
  const { t } = useI18n()
  return (
    <div className="flex items-center justify-end gap-3 pt-4 text-sm text-muted-foreground">
      <span>{t('dashboard.page.range', { first: offset + 1, last: Math.min(offset + PAGE_SIZE, total), total })}</span>
      <Button variant="outline" size="sm" disabled={offset === 0} onClick={() => onMove(Math.max(0, offset - PAGE_SIZE))}>
        {t('dashboard.page.previous')}
      </Button>
      <Button variant="outline" size="sm" disabled={offset + PAGE_SIZE >= total} onClick={() => onMove(offset + PAGE_SIZE)}>
        {t('dashboard.page.next')}
      </Button>
    </div>
  )
}
