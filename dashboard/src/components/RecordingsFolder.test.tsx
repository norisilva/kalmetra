import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '@/lib/i18n'
import { apiFailure, fakeApi } from '@/test-api'
import { ENGLISH } from '@/test-data'
import { RecordingsFolder } from './RecordingsFolder'

const FOLDER = { path: 'C:\\Users\\driver\\AppData\\Local\\Kalmetra\\recordings' }

function renderButton() {
  return render(<I18nProvider language="en" messages={ENGLISH}><RecordingsFolder /></I18nProvider>)
}

describe('RecordingsFolder', () => {
  it('asks Kalmetra to show the folder, with the request that says so', async () => {
    const fetchMock = fakeApi({ '/v1/recordings/folder/open': FOLDER })
    renderButton()

    await userEvent.click(screen.getByRole('button', { name: 'Open the recordings folder' }))

    const [url, init] = fetchMock.mock.calls[0]
    expect(String(url)).toContain('/v1/recordings/folder/open')
    expect(init?.method).toBe('POST')
    expect(new Headers(init?.headers).get('X-Kalmetra-Request')).toBe('open-folder')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('tells when the folder could not be opened', async () => {
    fakeApi({ '/v1/recordings/folder/open': apiFailure(500, 'folder-not-opened') })
    renderButton()

    await userEvent.click(screen.getByRole('button', { name: 'Open the recordings folder' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('message of folder-not-opened')
  })
})
