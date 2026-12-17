import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// jsdom cannot draw: charts render as a labelled figure.
vi.mock('@/components/LineChart', () => ({
  LineChart: ({ title }: { title: string }) => <figure aria-label={title} />,
}))

// The test files run as threads of one process, where a channel would carry what one file saves to the others.
const thisFile = crypto.randomUUID()
const Channel = globalThis.BroadcastChannel
globalThis.BroadcastChannel = class extends Channel {
  constructor(name: string) { super(`${name}-${thisFile}`) }
}

afterEach(cleanup)
