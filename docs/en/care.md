# Kalmetra Care: alerts for drivers

**English** | [Português (Brasil)](../pt-BR/care.md)

Kalmetra Care turns what the game already shows the driver into alerts you can hear and read: a beep for a flag, the safety car, the pit limiter, the start lights. It helps anyone who misses the small signals on the screen, and it is on by default. It only reads the telemetry the game publishes. It never acts in the game, and it is information, not a safety system.

## What it tells

| Alert | When | Sound |
|---|---|---|
| Start light, lights out | Each start light, then the start | One group for each |
| Red flag, yellow flag, safety car, virtual safety car | When it begins | One group, "attention" |
| Blue flag | When it begins | Its own |
| Pit limiter left on | A second after leaving the pit lane, then every 2 seconds | The pits group |
| Over the pit lane speed limit | When it begins, then every second | The pits group |
| Overtake aid available | When it becomes available | Its own |
| Penalty to serve, track limits warning, lap invalidated | When it happens | The rules group |

Each alert also shows on the **Alerts** page of the dashboard, in words and with its own symbol, never by colour alone. Nothing on that page moves or asks for a click, so it can stay on a second screen. It does not say "all clear" when nothing arrives from the game: it says the game is not being followed.

Run `kalmetra care sound-test --all` to hear every sound in the headset, one at a time (`--volume N` sets the volume, from 0 to 100).

## Turning it off, and the volume

- In the dashboard, **Alert preferences** (the speaker at the top): alerts on or off, sound on or off, volume, and which alerts play. A recording that is open follows a change within a second. If the alerts were off when Kalmetra opened, open Kalmetra again.
- For one run only, `record` takes `--no-care` (no alerts), `--no-sound` (alerts only on the page) and `--volume N`.
- The recording sends its alerts to the Kalmetra API, which the **Alerts** page follows. Opened as usual, Kalmetra does this by itself. If you run `kalmetra record` and `kalmetra api` apart and give the API another port, tell the recording with `--screen-port` (the API's port, default `8720`).

## Sound

The sound plays on the default output of Windows and follows it when you plug a headset in or out. It needs the `sounddevice` library: `Kalmetra.exe` already includes it; with Python, install `pip install "kalmetra[care]"`. Without it Kalmetra records as always and says once how to get the sound.

## Privacy

Care stores no health, diagnosis or disability data. Only your choices are kept, in `care.db`. Nothing leaves your computer: the sound never goes through the network.

## The `care.db` file

Next to `settings.json` (`%LOCALAPPDATA%\Kalmetra\care.db`). It is a SQLite file, schema version 1 in `PRAGMA user_version`, opened only for the moment of reading or saving. Another program can read it directly; to change it, use the API below.

| Table | Columns | Meaning |
|---|---|---|
| `preference` | `name`, `value` | `enabled` and `sound` as `0` or `1`; `volume` from `0` to `100` |
| `muted_alert` | `alert` | One row for each alert that does not play, with its name, such as `blue_flag` |

A newer Kalmetra only adds to the schema. A file written by a newer version is left alone, and the preferences show as unavailable. A damaged file is set aside as `care.db.damaged` the next time the preferences are saved.

## The API

Under `/v1/care`, with the same protections as the rest of the [API](api.md).

| Route | What |
|---|---|
| `GET /v1/care/preferences` | The preferences: `enabled`, `sound`, `volume`, `muted` |
| `PUT /v1/care/preferences` | Replaces them. Needs the header `X-Kalmetra-Request: change-care-preferences` |
| `GET /v1/care/preferences/alerts` | The names of the alerts that can be muted, the most urgent first |
| `GET /v1/care/alerts` | The alerts that hold now: `state` (`playing`, `waiting`, `off` or `absent`) and `alerts` |
| `GET /v1/care/alerts/stream` | The same as server-sent events: the whole board when it changes, and a sign of life every 15 seconds |

`absent` means no recording with alerts is open, or Care was off when it opened. Each alert has `id`, `alert` (its name), `priority` (1 is the most urgent), `side` (`both`, `left` or `right`), `at` (seconds since 1970) and `params` (`count` for a start light or a warning). The text of an alert comes from the language files: `care.alert.<name>`. A formal contract with a version for other programs comes later.
