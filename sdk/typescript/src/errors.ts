/** Anything that kept the history from being read. */
export class KalmetraError extends Error {
  override name = 'KalmetraError'
}

/** The API could not be reached: `kalmetra api` is not running, or not at this address. */
export class KalmetraUnavailable extends KalmetraError {
  override name = 'KalmetraUnavailable'
}

/** The API answered with an error; `code` is stable, `message` is for people. */
export class KalmetraApiError extends KalmetraError {
  override name = 'KalmetraApiError'
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}
