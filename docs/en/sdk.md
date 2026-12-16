# SDK

**English** | [Português (Brasil)](../pt-BR/sdk.md)

Two small kits read the history and follow the live alerts of [Kalmetra Care](care.md) from another program, through `kalmetra api`: one for Python and one for TypeScript or JavaScript. Both have no dependencies, offer the same calls and answer with the fields described in [api](api.md). Start `kalmetra api` first; the kits talk to `http://127.0.0.1:8720` unless told otherwise.

## Install

```
pip install kalmetra-sdk
```

```
npm install kalmetra-sdk
```

Python 3.11 or newer. Node 18 or newer. In a browser, on a page served by Kalmetra; the alerts, the signals and the texts also on [pages you allow](care.md#pages-of-your-own).

## Python

```python
from kalmetra_sdk import KalmetraClient

client = KalmetraClient()
for session in client.all_sessions(category="race", online=False):
    print(session.track, session.started_at, session.player and session.player.final_position)

latest = next(client.all_sessions(category="race"), None)
if latest and latest.player:
    laps = client.laps(latest.id, car=latest.player.car_index)
```

Answers are frozen dataclasses. Times are `datetime` in UTC; a `datetime` without a zone passed to `since` or `until` is local time, as everywhere in Python.

## TypeScript

```ts
import { KalmetraClient } from 'kalmetra-sdk'

const client = new KalmetraClient()
for await (const session of client.allSessions({ category: 'race', online: false })) {
  console.log(session.track, session.started_at, session.player?.final_position)
}
```

Answers are the API's JSON, typed. Times are ISO 8601 text; `since` and `until` also take a `Date`, which carries its zone. A text without a zone is UTC, as in the API.

## Alerts

The alerts of [Kalmetra Care](care.md#alerts-in-your-own-program), live, while a recording is open:

```python
from kalmetra_sdk import KalmetraClient

client = KalmetraClient()
texts = client.messages("en")
for board in client.follow_alerts():
    print(board.state, [texts[alert.text_key].format(**alert.params) for alert in board.alerts])
```

```ts
import { KalmetraClient } from 'kalmetra-sdk'

for await (const board of new KalmetraClient().followAlerts()) {
  console.log(board.state, board.alerts.map((alert) => alert.alert))
}
```

Each step of the loop is the whole board: the state and every alert showing now. The loop has no end. When the connection drops it gives one board with the state `lost`, then reconnects by itself, every 2.5 seconds (`retry_after`, `retryAfterMs`). An error on the API's side (status 500 and up) counts as a lost connection too; a refusal raises `KalmetraApiError`, such as 404 from a Kalmetra that has no alerts. In a [page of your own](care.md#pages-of-your-own) that was not allowed, the browser hides the refusal and the state stays `lost`. Only the loop waits for Kalmetra to open: `messages` raises `KalmetraUnavailable` if it is not open yet.

In Python the loop waits for each change, so in a program that does anything else give it a thread of its own, with `daemon=True` so it does not hold the program open. In TypeScript, leave the loop or pass a `signal` to stop it.

To make rules of your own, follow the [signals](care.md#signals-for-rules-of-your-own) instead, in the same way; in TypeScript the call is `followSignals()`:

```python
for told in client.follow_signals():
    print(told.signals.flag, told.signals.safety_car, [moment.moment for moment in told.moments])
```

While the connection is lost, every signal is empty.

## Calls

| Python | TypeScript | Route |
|---|---|---|
| `info()` | `info()` | `GET /v1/info` |
| `sessions(...)` | `sessions({...})` | `GET /v1/sessions`, one page, with every filter of the route |
| `all_sessions(...)` | `allSessions({...})` | every matching session, asking a page at a time |
| `session(id)` | `session(id)` | `GET /v1/sessions/{id}`, with the cars |
| `laps(id, car=None)` | `laps(id, car?)` | `GET /v1/sessions/{id}/laps` |
| `languages()` | `languages()` | `GET /v1/locales` |
| `messages(language)` | `messages(language)` | `GET /v1/locales/{language}` |
| `check_update()` | `checkUpdate()` | `GET /v1/update`, with the header it needs |
| `settings()` | `settings()` | `GET /v1/settings` |
| `recorded_game()` | `recordedGame()` | `GET /v1/settings/game` |
| `recordings_folder()` | `recordingsFolder()` | `GET /v1/recordings/folder` |
| `open_recordings_folder()` | `openRecordingsFolder()` | `POST /v1/recordings/folder/open`, with the header it needs |
| `change_settings(settings)` | `changeSettings(settings)` | `PUT /v1/settings`, with the header it needs; the only call that changes anything |
| `alerts()` | `alerts()` | `GET /v1/care/alerts`, the alerts showing now |
| `follow_alerts()` | `followAlerts()` | `GET /v1/care/alerts/stream`, each change as it happens |
| `alert_stats()` | `alertStats()` | `GET /v1/care/alerts/stats`, what became of the sounds |
| `signals()` | `signals()` | `GET /v1/care/signals`, what the game shows the driver now |
| `follow_signals()` | `followSignals()` | `GET /v1/care/signals/stream`, each change as it happens |

The client takes the address and a timeout: `KalmetraClient("http://127.0.0.1:9000", timeout=5)` in Python, `new KalmetraClient({ baseUrl: 'http://127.0.0.1:9000', timeoutMs: 5000 })` in TypeScript, which also accepts its own `fetch`.

`all_sessions` and `allSessions` give the newest first. A session recorded while they walk the list is left for the next walk, and none comes twice.

The Python kit never sends its requests through a proxy, even one set in the environment, since the API is on this computer. The `fetch` of Node does not use one unless told to; in a browser, the page asks its own address.

## Errors

Both kits raise the same three kinds:

| Error | When |
|---|---|
| `KalmetraApiError` | The API answered with an error. `status` is the HTTP status, `code` the stable code of [api](api.md), `message` a text for people |
| `KalmetraUnavailable` | Nothing answered at the address, or not in time: `kalmetra api` is not running there |
| `KalmetraError` | The parent of both |

## Other languages

[`sdk/openapi.json`](../../sdk/openapi.json) is the OpenAPI 3 description of the history API, with `info.version` set to the API version, and [`sdk/openapi-care.json`](../../sdk/openapi-care.json) is the one of the alerts and the signals. `kalmetra api` serves both together at `/openapi.json`. Tests keep them equal to the API, and the fields, filters and limits of both kits equal to them. Any OpenAPI tool can make a client in another language from them; for the live alerts, read the stream as [Kalmetra Care](care.md#alerts-in-your-own-program) shows.
