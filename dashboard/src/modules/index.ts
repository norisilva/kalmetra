import type { ComponentType } from 'react'
import { careModule } from './care'

/** A module that adds a page to the dashboard. Another module is one more entry in `MODULES`, nothing else changes. */
export interface DashboardModule {
  route: string
  /** Key of the menu link text, in the language files. */
  navLabel: string
  Page: ComponentType
  /** What the module puts in the header, such as a button for its settings. */
  Controls?: ComponentType
}

export const MODULES: DashboardModule[] = [careModule]
