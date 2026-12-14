import { ArrowLeft, Download } from 'lucide-react'
import { useMemo, useState } from 'react'
import { ErrorMessage } from '@/components/ErrorMessage'
import { type Line, LineChart } from '@/components/LineChart'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Car, Lap, SessionWithCars } from 'kalmetra-sdk'
import { api } from '@/lib/api'
import { lapsCsv, lapsFileName, saveFile } from '@/lib/export'
import { dateTime, duration, gap, lapTime, orDash } from '@/lib/format'
import { useI18n } from '@/lib/i18n'
import { bestLapGap, driverName, raceTime, sessionFacts, sessionName, trackName } from '@/lib/names'
import { bestLapsByCar, bestSectors, lapChart, lapCounts, orderCars, speedChart } from '@/lib/session'
import { cn } from '@/lib/utils'
import { useApi } from '@/lib/useApi'

// Brand teal and amber, readable (3:1 or more) on both the light and the dark background.
const PLAYER_COLOR = '#0d9488'
const COMPARED_COLOR = '#d97706'
const seconds = (value: number) => lapTime(Math.round(value * 1000))

export function SessionPage({ id }: { id: string }) {
  const { t } = useI18n()
  const session = useApi(() => api.session(id), [id])
  const laps = useApi(() => api.laps(id), [id])
  const failure = session.error ?? laps.error

  return (
    <div className="flex flex-col gap-6">
      <a href="#/" className="inline-flex w-fit items-center gap-2 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" />
        {t('dashboard.back')}
      </a>
      {failure ? <ErrorMessage error={failure} onRetry={() => { session.reload(); laps.reload() }} />
        : session.data === null || laps.data === null ? <p className="py-10 text-center text-muted-foreground">{t('dashboard.loading')}</p>
          : <SessionDetails session={session.data} laps={laps.data} />}
    </div>
  )
}

function SessionDetails({ session, laps }: { session: SessionWithCars; laps: Lap[] }) {
  const { t } = useI18n()
  const bestLaps = useMemo(() => bestLapsByCar(laps), [laps])
  const cars = useMemo(() => orderCars(session.cars, bestLaps), [session.cars, bestLaps])
  const player = useMemo(() => session.cars.find((car) => car.is_player) ?? null, [session.cars])
  const [picked, setPicked] = useState<number | null>(player?.car_index ?? cars[0]?.car_index ?? null)
  const pickedCar = cars.find((car) => car.car_index === picked) ?? null
  const shown = useMemo(
    () => [player, pickedCar].filter((car, index, all): car is Car => car !== null && all.indexOf(car) === index),
    [player, pickedCar],
  )
  const lines: Line[] = useMemo(
    () => shown.map((car) => ({ label: driverName(t, car), color: car.is_player ? PLAYER_COLOR : COMPARED_COLOR })),
    [shown, t],
  )
  const lapData = useMemo(() => lapChart(laps, shown.map((car) => car.car_index)), [laps, shown])
  const speedData = useMemo(() => speedChart(laps, shown.map((car) => car.car_index)), [laps, shown])
  const kmh = useMemo(() => (value: number) => t('dashboard.unit.kmh', { value: Math.round(value) }), [t])

  return (
    <>
      <SessionHeading session={session} laps={laps} />
      <Card>
        <CardHeader>
          <CardTitle>{t('dashboard.results.title')}</CardTitle>
          <CardDescription>{t('dashboard.results.hint')}</CardDescription>
        </CardHeader>
        <CardContent>
          <Results session={session} cars={cars} bestLaps={bestLaps} laps={laps} picked={picked} onPick={setPicked} />
        </CardContent>
      </Card>
      <Card>
        <CardContent className="grid gap-8 lg:grid-cols-2">
          <LineChart title={t('dashboard.chart.lap_times')} xLabel={t('dashboard.column.lap')} data={lapData} lines={lines} formatValue={seconds} />
          <LineChart title={t('dashboard.chart.top_speed')} xLabel={t('dashboard.column.lap')} data={speedData} lines={lines} formatValue={kmh} />
        </CardContent>
      </Card>
      {pickedCar && <LapTable car={pickedCar} laps={laps} />}
    </>
  )
}

function SessionHeading({ session, laps }: { session: SessionWithCars; laps: Lap[] }) {
  const { t, language } = useI18n()
  const facts = sessionFacts(t, session)

  return (
    <header className="flex flex-col gap-3">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">{trackName(t, session)}</h1>
        <p className="text-muted-foreground">
          {sessionName(t, session)} · {dateTime(session.started_at, language)} · {duration(Date.parse(session.ended_at) - Date.parse(session.started_at))}
        </p>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <ul aria-label={t('dashboard.session.facts')} className="flex flex-wrap gap-2">
          {facts.map((fact) => <li key={fact}><Badge variant="secondary">{fact}</Badge></li>)}
        </ul>
        <Button variant="outline" size="sm" disabled={laps.length === 0}
          onClick={() => saveFile(lapsFileName(session), lapsCsv(session, laps), 'text/csv;charset=utf-8')}>
          <Download />
          {t('dashboard.export.laps')}
        </Button>
      </div>
    </header>
  )
}

interface ResultsProps {
  session: SessionWithCars
  cars: Car[]
  bestLaps: Map<number, number>
  laps: Lap[]
  picked: number | null
  onPick: (car: number) => void
}

function Results({ session, cars, bestLaps, laps, picked, onPick }: ResultsProps) {
  const { t } = useI18n()
  const counted = useMemo(() => lapCounts(laps), [laps])
  const winner = cars.find((car) => car.final_position === 1) ?? null
  const bestLap = (car: Car) => car.best_lap_ms || bestLaps.get(car.car_index) || null
  const fastest = Math.min(...cars.map((car) => bestLap(car) ?? Infinity))
  // Outside a race the cars run for different lengths of time, so only the best laps compare.
  const time = (car: Car) => session.category === 'race' ? raceTime(t, car, winner)
    : bestLapGap(bestLap(car), Number.isFinite(fastest) ? fastest : null)
  return (
    <Table aria-label={t('dashboard.results.title')}>
      <TableHeader>
        <TableRow>
          {['position', 'driver', 'team', 'grid', 'laps', 'best_lap', 'total_time', 'penalty', 'result'].map((column) => (
            <TableHead key={column}>{t(`dashboard.column.${column}`)}</TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {cars.map((car) => (
          <TableRow key={car.car_index} data-selected={car.car_index === picked}>
            <TableCell className="font-semibold">{car.final_position ? t('dashboard.position', { position: car.final_position }) : '—'}</TableCell>
            <TableCell>
              <button
                type="button"
                aria-pressed={car.car_index === picked}
                onClick={() => onPick(car.car_index)}
                className={cn('rounded-sm font-medium hover:text-primary focus-visible:outline-2', car.is_player && 'text-primary')}
              >
                {driverName(t, car)}
              </button>
            </TableCell>
            <TableCell className="text-muted-foreground">{car.team ? t.nameOf(`${session.game}.team`, car.team) : '—'}</TableCell>
            <TableCell>{orDash(car.grid_position)}</TableCell>
            <TableCell>{orDash(car.laps_completed ?? counted.get(car.car_index) ?? null)}</TableCell>
            <TableCell>{lapTime(bestLap(car))}</TableCell>
            <TableCell>{time(car)}</TableCell>
            <TableCell>{car.penalty_ms ? gap(car.penalty_ms) : '—'}</TableCell>
            <TableCell className="text-muted-foreground">{car.result ? t.nameOf(`${session.game}.result`, car.result) : '—'}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function LapTable({ car, laps }: { car: Car; laps: Lap[] }) {
  const { t } = useI18n()
  const overall = useMemo(() => bestSectors(laps), [laps])
  const own = laps.filter((lap) => lap.car_index === car.car_index)
  const personal = bestSectors(own)
  const bestLap = Math.min(...own.filter((lap) => lap.valid).map((lap) => lap.lap_time_ms))
  const title = t('dashboard.laps.title', { driver: driverName(t, car) })
  const mark = (time: number, sector: number) =>
    time === overall[sector] ? { className: 'font-semibold text-best-overall', label: t('dashboard.laps.best_overall') }
      : time === personal[sector] ? { className: 'font-semibold text-best-personal', label: t('dashboard.laps.best_personal') }
        : null

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {own.length === 0 ? <p className="py-6 text-center text-muted-foreground">{t('dashboard.laps.empty')}</p> : (
          <Table aria-label={title}>
            <TableHeader>
              <TableRow>
                <TableHead>{t('dashboard.column.lap')}</TableHead>
                <TableHead>{t('dashboard.column.total_time')}</TableHead>
                {[1, 2, 3].map((number) => <TableHead key={number}>{t('dashboard.column.sector', { number })}</TableHead>)}
                <TableHead>{t('dashboard.column.top_speed')}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {own.map((lap) => (
                <TableRow key={lap.lap_number}>
                  <TableCell className="text-muted-foreground">{lap.lap_number}</TableCell>
                  <TableCell>
                    <span
                      title={lap.valid ? undefined : t('dashboard.laps.invalid')}
                      className={cn(!lap.valid && 'text-muted-foreground line-through', lap.valid && lap.lap_time_ms === bestLap && 'font-semibold text-best-personal')}
                    >
                      {lapTime(lap.lap_time_ms)}
                    </span>
                    {!lap.valid && <span className="sr-only">{t('dashboard.laps.invalid')}</span>}
                  </TableCell>
                  {[0, 1, 2].map((sector) => {
                    const time = lap.sector_times_ms[sector] ?? null
                    const best = lap.valid && time !== null ? mark(time, sector) : null
                    return (
                      <TableCell key={sector}>
                        <span className={best?.className} title={best?.label}>{lapTime(time)}</span>
                        {best && <span className="sr-only">{best.label}</span>}
                      </TableCell>
                    )
                  })}
                  <TableCell>{lap.top_speed_kmh === null ? '—' : t('dashboard.unit.kmh', { value: lap.top_speed_kmh })}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  )
}
