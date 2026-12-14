import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// jsdom cannot draw: charts render as a labelled figure.
vi.mock('@/components/LineChart', () => ({
  LineChart: ({ title }: { title: string }) => <figure aria-label={title} />,
}))

afterEach(cleanup)
