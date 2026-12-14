import { useEffect, useRef } from 'react'
import uPlot from 'uplot'
import 'uplot/dist/uPlot.min.css'

export interface Line {
  label: string
  color: string
}

interface LineChartProps {
  title: string
  xLabel: string
  data: uPlot.AlignedData
  lines: Line[]
  formatValue: (value: number) => string
  height?: number
}

const AXIS = { stroke: 'rgb(140 140 150)', grid: { stroke: 'rgb(140 140 150 / 0.15)' }, ticks: { show: false } }

export function LineChart({ title, xLabel, data, lines, formatValue, height = 260 }: LineChartProps) {
  const container = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const element = container.current
    if (!element) return
    const chart = new uPlot(
      {
        width: element.clientWidth,
        height,
        scales: { x: { time: false } },
        axes: [
          { ...AXIS, values: (_, ticks) => ticks.map((tick) => (Number.isInteger(tick) ? String(tick) : '')) },
          { ...AXIS, size: 70, values: (_, ticks) => ticks.map(formatValue) },
        ],
        series: [
          { label: xLabel, value: (_, lap) => (lap === null ? '—' : String(lap)) },
          ...lines.map((line) => ({
            label: line.label,
            stroke: line.color,
            width: 2,
            spanGaps: false,
            points: { size: 6, fill: line.color },
            value: (_: uPlot, value: number | null) => (value === null ? '—' : formatValue(value)),
          })),
        ],
      },
      data,
      element,
    )
    const resize = new ResizeObserver(() => chart.setSize({ width: element.clientWidth, height }))
    resize.observe(element)
    return () => {
      resize.disconnect()
      chart.destroy()
    }
  }, [data, lines, formatValue, height, xLabel])

  return (
    <figure aria-label={title} className="flex flex-col gap-2">
      <figcaption className="text-sm font-medium">{title}</figcaption>
      <div ref={container} className="w-full" />
    </figure>
  )
}
