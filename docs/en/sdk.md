# SDK

**English** | [Português (Brasil)](../pt-BR/sdk.md)

Two small kits read the history from another program, through `kalmetra api`: one for Python and one for TypeScript or JavaScript. Both have no dependencies, offer the same calls and answer with the fields described in [api](api.md). Start `kalmetra api` first; the kits talk to `http://127.0.0.1:8720` unless told otherwise.

## Install

The kits are not on PyPI or npm yet. Until then, install them from this repository:

```
pip install "kalmetra-sdk @ git+https://github.com/norisilva/kalmetra#subdirectory=sdk/python"
```

```
git clone https://github.com/norisilva/kalmetra
cd kalmetra/sdk/typescript && npm install && npm run build
cd your-project && npm install path/to/kalmetra/sdk/typescript
```

Python 3.11 or newer. Node 18 or newer, or any current browser.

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

[`sdk/openapi.json`](../../sdk/openapi.json) is the OpenAPI 3 description of the API, the same one `kalmetra api` serves at `/openapi.json`, with `info.version` set to the API version. A test keeps it equal to the API, and the fields, filters and limits of both kits equal to it. Any OpenAPI tool can make a client in another language from it.
