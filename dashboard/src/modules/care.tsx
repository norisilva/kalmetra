import { CareAlerts } from '@/components/CareAlerts'
import { CarePreferences } from '@/components/CarePreferences'
import type { DashboardModule } from '.'

export const careModule: DashboardModule = {
  route: 'alerts', navLabel: 'care.screen.nav', Page: CareAlerts, Controls: CarePreferences,
}
