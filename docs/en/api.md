# History API

**English** | [Português (Brasil)](../pt-BR/api.md)

`kalmetra api` serves the history to other programs on this computer. It serves data only, no pages: the dashboard is a program of its own, `kalmetra dashboard`, which passes the requests for data on to this API, so everything here is also reachable at the dashboard's address. It only reads the history, answers only at `127.0.0.1` and runs at idle priority, so it never takes time from the game. It reads the same `kalmetra.db` described in [database](database.md); it can run while the recorder runs. When it starts, it first brings a history written by an older Kalmetra up to the current schema version.

```
kalmetra api
```

| Option | Default |
|---|---|
| `--port` | `8720` |
| `--data-dir` | the recordings folder, as in `kalmetra record` |
| `--game` | the game whose settings the dashboard shows; `f1_25` |
| `--lang` | language of the error messages |

Opened with a double click or with plain `kalmetra`, Kalmetra runs this API on port `8721` behind the dashboard, and everything is at `http://127.0.0.1:8720`, as always. `kalmetra api` alone, at `8720`, answers only with data: its address no longer shows the dashboard. Open `kalmetra`, or run `kalmetra dashboard` too (or `kalmetra-dashboard`, the same program, which comes with `pip install "kalmetra[dashboard]"`). Without the dashboard installed, `kalmetra` runs the API at `8720` itself.

The live alerts, the signals behind them and their preferences, under `/v1/care`, are in [Kalmetra Care](care.md).

The description of every route and field, in OpenAPI 3, is at `http://127.0.0.1:8720/openapi.json`.

## Rules

- Only `GET`, except `PUT /v1/settings`, `PUT /v1/care/preferences` ([Kalmetra Care](care.md)) and `POST /v1/recordings/folder/open`. Any other method is refused, with `405` or `404`. The history is never changed.
- Only the host names `127.0.0.1` and `localhost`. A request for another name answers `403`: this stops a web page from reading the history through your browser.
- A request sent by a page from anywhere but `127.0.0.1` or `localhost` (its `Origin` header) answers `403`, except for the live alerts, signals and texts on [pages you allow](care.md#pages-of-your-own).
- The API is versioned in the path. `v1` only gains fields and routes; a change that breaks a client becomes `v2`.
- Times are UTC in ISO 8601 with milliseconds. Durations are in milliseconds.
- Privacy is the database's: only your name and, offline, the AI drivers' names.

## Sessions

A session is named by its `id`, `<game>.<session_label>.<start in milliseconds since 1970>`, as in `f1_25.bc669339a25c924e.1797181509250`. It stays the same when Kalmetra reads a recording again. A recording that was renamed or moved is in the database twice; the API shows the session once, as read last.

### `GET /v1/info`

```json
{"name": "kalmetra", "version": "1.0.0", "api_version": 1}
```

### `GET /v1/sessions`

Newest first, a page at a time.

| Parameter | Meaning |
|---|---|
| `game`, `category`, `session_type`, `track` | Codes, as in [database](database.md) |
| `online`, `finished` | `true` or `false` |
| `since`, `until` | Start of the session, ISO 8601; without a zone it is UTC |
| `limit` | 1 to 500, default 50 |
| `offset` | Sessions to skip, default 0, at most 2147483647 |

```json
{
  "sessions": [
    {
      "id": "f1_25.bc669339a25c924e.1797181509250",
      "game": "f1_25",
      "session_label": "bc669339a25c924e",
      "part": 1,
      "started_at": "2026-12-13T17:05:09.250Z",
      "ended_at": "2026-12-13T17:27:27.250Z",
      "packet_count": 555266,
      "finished": true,
      "category": "race",
      "session_type": "race",
      "track": "jeddah",
      "online": false,
      "extras": {"car": "f1-26", "game_mode": "grand-prix-23", "total_laps": "13"},
      "player": {"car_index": 0, "final_position": 2, "best_lap_ms": 91234, "laps_completed": 13}
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

`player` is your result, or `null` when the session has no car of yours: `car_index`, `final_position` (empty without the final classification), `best_lap_ms` (from the final classification, otherwise your best valid lap) and `laps_completed` (from the final classification, otherwise the laps recorded).

### `GET /v1/sessions/{id}`

The session, as in the list, with `cars`: the columns of the `cars` table.

### `GET /v1/sessions/{id}/laps`

`{"laps": [...]}`, by car and then by lap, with `car_index`, `lap_number`, `lap_time_ms`, `sector_times_ms` (a list), `valid` and `top_speed_kmh`. `?car=<index>` keeps one car.

## Languages

### `GET /v1/locales`

`{"languages": ["en", "pt-BR"], "default": "pt-BR"}`: the languages on offer and the one `kalmetra api` runs in.

### `GET /v1/locales/{language}`

`{"language": "pt-BR", "messages": {...}}`: every message of Kalmetra and of its games in that language, English filling the gaps. Messages use `{name}` placeholders. Game codes are named by keys such as `f1_25.track.jeddah`, `f1_25.session_type.race` and `f1_25.team.476`; a code without a key is shown as it is.

## Updates

### `GET /v1/update`

Asks the Kalmetra [releases page](https://github.com/norisilva/kalmetra/releases) on GitHub for the latest version, as the dashboard's **Check for a new version** button does. The request must carry the header `X-Kalmetra-Request: check-update`, or it answers `403` without asking GitHub: a web page cannot send that header to this address, so no other site can make Kalmetra contact GitHub. Nothing but the request itself is sent; GitHub sees your network address and the Kalmetra version.

```json
{"current_version": "1.0.0", "latest_version": "1.1.0", "newer": true,
 "release_url": "https://github.com/norisilva/kalmetra/releases/tag/v1.1.0", "notes": "...",
 "upgrade_command": "python -m pip install --upgrade \"kalmetra[dashboard,care]\""}
```

`latest_version`, `release_url` and `notes` are empty when nothing was released yet. `upgrade_command` is empty in the portable `Kalmetra.exe`, which is updated by downloading the new one from `release_url`. More in [versions and updates](updates.md).

## Settings

### `GET /v1/settings`

Kalmetra's own settings, the ones of the dashboard's **Settings**. They apply the next time Kalmetra opens.

```json
{"telemetry_port": 20778, "forward_port": 20777, "configure_game": true}
```

| Field | Meaning |
|---|---|
| `telemetry_port` | the port the game sends to; `20777` by default |
| `forward_port` | the port of another program on this computer that gets every packet, or `null` when Kalmetra reads alone |
| `configure_game` | whether Kalmetra turns on the game's telemetry when it opens with the game closed |

They are kept in `settings.json`, next to the recordings folder (`%LOCALAPPDATA%\Kalmetra\settings.json` on Windows): the same three fields plus `"version": 1`, the version of the file's format. A missing or damaged file means the defaults; unknown fields are ignored.

### `GET /v1/settings/game`

The game Kalmetra records, as the settings screen needs it: `id`, the game's usual telemetry port `default_port`, and `can_configure`, whether Kalmetra can set the game's telemetry itself.

```json
{"id": "f1_25", "default_port": 20777, "can_configure": true}
```

### `PUT /v1/settings`

Saves the three fields of `GET /v1/settings`, all of them, and answers with what was saved. With opening the recordings folder, this is the only change the API makes. The request must carry the header `X-Kalmetra-Request: change-settings`, or it answers `403` and saves nothing: a web page cannot send that header to this address, so no other site can change Kalmetra's settings. Ports go from 1 to 65535, and `forward_port` cannot be `telemetry_port`; otherwise it answers `422`. A body that is not valid answers `422` before the header is checked; either way, nothing is saved.

## Recordings folder

### `GET /v1/recordings/folder`

Where the recordings and the history are kept on this computer.

```json
{"path": "C:\\Users\\you\\AppData\\Local\\Kalmetra\\recordings"}
```

### `POST /v1/recordings/folder/open`

Shows that folder in the file manager of the computer running Kalmetra, as the dashboard's **Recordings** button does, and answers with the same `path`. It creates the folder if it does not exist yet, and changes nothing else. The request must carry the header `X-Kalmetra-Request: open-folder`, or it answers `403` and opens nothing: a web page cannot send that header to this address. When the folder cannot be shown, it answers `500` with `folder-not-opened`.

## Errors

Every error has the same shape, with a fixed `code` for programs and a `message` in the language of `--lang`:

```json
{"error": {"code": "session-not-found", "message": "That session is not in the history."}}
```

| Status | `code` |
|---|---|
| 403 | `invalid-host`, `invalid-origin`, `update-check-not-asked`, `settings-change-not-asked`, `folder-open-not-asked` |
| 404 | `session-not-found`, `language-not-found`, `not-found` |
| 405 | `method-not-allowed` |
| 422 | `invalid-request`; the message names the parameters to check. `settings-invalid-port`, `settings-same-port` for refused settings |
| 500 | `internal-error`; the details are in the window running `kalmetra api`. `folder-not-opened`: the file manager could not show the folder |
| 503 | `update-source-unavailable`: the releases page could not be reached |
| other | `http-error` |

When you use the dashboard's address (port 8720 when you open Kalmetra) instead of the API's own, its small program can answer before the API does. Its errors carry only the `code`, with no `message`: `502 api-unavailable` (the API behind it is not running), `400 invalid-length`, `408 request-timeout`, `411 length-required`, `413 too-large` and `403 invalid-host-or-origin`.
