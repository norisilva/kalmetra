import {
  ArrowLeft, ArrowLeftRight, ArrowRight, Ban, CircleDot, Coffee, Flag, Gauge, OctagonAlert, Siren, Timer, TriangleAlert, Wind, type LucideIcon,
} from 'lucide-react'

/** Every alert shows a symbol beside its words, so colour alone never tells one from another. */
const SYMBOLS: Record<string, LucideIcon> = {
  start_light: CircleDot,
  lights_out: Flag,
  red_flag: OctagonAlert,
  safety_car: Siren,
  virtual_safety_car: Siren,
  yellow_flag: TriangleAlert,
  blue_flag: Flag,
  pit_speeding: Gauge,
  pit_limiter_on: Gauge,
  overtake_aid: Wind,
  penalty_pending: Timer,
  track_limit_warning: Ban,
  lap_invalidated: Ban,
  break_reminder: Coffee,
}

const ARROWS: Record<string, LucideIcon> = { left: ArrowLeft, right: ArrowRight, both: ArrowLeftRight }

export function symbolOf(alert: string, side: string): LucideIcon {
  return (alert === 'car_alongside' ? ARROWS[side] : SYMBOLS[alert]) ?? TriangleAlert
}
