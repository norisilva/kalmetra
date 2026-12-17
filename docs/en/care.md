# Kalmetra Care: alerts for drivers

**English** | [Português (Brasil)](../pt-BR/care.md)

Kalmetra Care turns what the game already shows the driver into alerts you can hear and read: a beep for a flag, the safety car, the pit limiter, the start lights, a car alongside. It helps anyone who misses the small signals on the screen, and it is on by default.

## What it tells

| Alert | When | Sound |
|---|---|---|
| Start light, lights out | Each start light, then the start | One group for each |
| Car alongside | When a car comes next to yours, then every 1.5 seconds while it stays (you can change it) | One short, high beep in the ear of its side; with cars on both sides, left and then right |
| Red flag, yellow flag, safety car, virtual safety car | When it begins | One group, "attention" |
| Blue flag | When it begins | Its own |
| Pit limiter left on | A second after leaving the pit lane, then every 2 seconds | The pits group |
| Over the pit lane speed limit | When it begins, then every second | The pits group |
| Overtake aid available | When it becomes available | Its own |
| Penalty to serve, track limits warning, lap invalidated | When it happens | The rules group |
| Break reminder | After an hour of playing, once you are not driving | Two soft notes |

Each alert also shows on the **Alerts** page of the dashboard, in words and with its own symbol, never by colour alone. Nothing on that page moves or asks for a click, so it can stay on a second screen. It does not say "all clear" when nothing arrives from the game: it says the game is not being followed.

**Car alongside** counts the cars that overlap yours on the track, up to 6 metres to the side from the middle of one car to the middle of the other. Cars in the pits and cars on a road above or below do not count. Nothing plays while you are in the pits, in a time trial or in one-shot qualifying, where the other cars are ghosts. On the **Alerts** page it takes the half of the screen of its side, with an arrow and the word. Use a headset, and check with `kalmetra care sound-test` that it is on the right way round.

The **break reminder** counts the time the game is open and playing; ten minutes away count as a break, and the time starts over; a shorter stop stays in the count. It never comes while you drive: it waits for ten seconds in the garage, in a menu, in a pause or with the car stopped after the race, and leaves the screen as soon as you drive again. Nothing about how long you play is saved.

Run `kalmetra care sound-test --all` to hear every sound in the headset, one at a time (`--volume N` sets the volume, from 0 to 100).

## Profiles

A profile is a choice of how to get the alerts, to start from. Choose one in **Alert preferences**, the speaker at the top of the dashboard, then change what you like: your changes stay.

| Profile | Sound | Screen | Which alerts | Car alongside |
|---|---|---|---|---|
| **Standard**, out of the box | On | On | All but track limits warnings and invalidated laps | Repeats |
| **More sound** | On | On | All | Repeats |
| **All on the screen** | Off | On, in larger letters | All | On the screen |
| **Only the essentials** | On | On | Start, car alongside, red flag, safety car, pit lane speed | One beep |

The break reminder comes in all of them. Choosing a profile does not change the volume, nor how often or whether you are reminded of a break.

## Turning it off, and the volume

- In the dashboard, **Alert preferences**: alerts on or off, sound on or off, volume, which alerts come, how often a car that stays alongside beeps (every 1 to 5 seconds, or only once), how long until a break is suggested (30 minutes to 3 hours), larger letters on the **Alerts** page, and whether a screen reader reads out each new alert there. To turn off the break reminder, take it out of the list of alerts. A recording that is open follows a change within a second. If the alerts were off when Kalmetra opened, open Kalmetra again.
- For one run only, `record` takes `--no-care` (no alerts), `--no-sound` (alerts only on the page) and `--volume N`.
- The recording sends its alerts to the Kalmetra API, which the **Alerts** page follows. Opened as usual, Kalmetra does this by itself. If you run `kalmetra record` and `kalmetra api` apart and give the API another port, tell the recording with `--screen-port` (the API's port, default `8720`).

## Sound

The sound plays on the default output of Windows and follows it when you plug a headset in or out. It needs the `sounddevice` library: `Kalmetra.exe` already includes it; with Python, install `pip install "kalmetra[care]"`. Without it Kalmetra records as always and says once how to get the sound.

## The `care.db` file

Next to `settings.json` (`%LOCALAPPDATA%\Kalmetra\care.db`). It is a SQLite file, schema version 1 in `PRAGMA user_version`, opened only for the moment of reading or saving. Another program can read it directly; to change it, use the API below.

| Table | Columns | Meaning |
|---|---|---|
| `preference` | `name`, `value` | `enabled`, `sound`, `large_text` and `read_out` as `0` or `1`; `volume` from `0` to `100`; `car_alongside_repeat`, in seconds, from `1` to `5`, or `0` for only once; `break_every`, in minutes, from `30` to `180` |
| `muted_alert` | `alert` | One row for each alert that does not come, with its name, such as `blue_flag` |

A newer Kalmetra only adds to the schema, and a preference that is not there has its value from the **Standard** profile. A file written by a newer version is left alone, and the preferences show as unavailable. A damaged file is set aside as `care.db.damaged` the next time the preferences are saved.

## The API

Under `/v1/care`, with the same protections as the rest of the [API](api.md).

| Route | What |
|---|---|
| `GET /v1/care/preferences` | The preferences, named as in `care.db`, with the alerts that do not come in `muted` |
| `PUT /v1/care/preferences` | Replaces them all. Needs the header `X-Kalmetra-Request: change-care-preferences`, or answers `403 care-change-not-asked`. A value out of range answers `422`: `care-invalid-volume`, `care-invalid-repeat`, `care-invalid-break-interval` or `care-unknown-alert` |
| `GET /v1/care/preferences/alerts` | The names of the alerts that can be muted, the most urgent first |
| `GET /v1/care/preferences/profiles` | The profiles, with what each one sets. Their texts are `care.profile.{name}` and `care.profile.{name}.about` in `GET /v1/locales/{language}` |
| `GET /v1/care/alerts` | The alerts showing now: `state` (`playing`, `waiting`, `off` or `absent`) and `alerts` |
| `GET /v1/care/alerts/stream` | The same as server-sent events: the whole board when it changes, and a sign of life every 15 seconds |
| `GET /v1/care/alerts/stats` | `state`, as in the alerts, and `sound`: what became of the sound of each alert since the recording opened: `played`, `expired` (too late to be of use), `queue_full`, `muted` and `no_output`. Empty when no recording with sound is open |
| `GET /v1/care/signals`, `GET /v1/care/signals/stream` | What the game shows the driver, for programs with rules of their own |

## Alerts in your own program

An overlay, a vest that vibrates, a broadcast tool or a screen reader can follow the alerts, ready to show or play, with no knowledge of the game's telemetry. The kits do it in a few lines: see [SDK](sdk.md#alerts). In any other language, read `GET /v1/care/alerts/stream`, which is plain HTTP with one JSON board in each `data:` line:

```json
{"schema": "kalmetra.care.alerts.v1", "state": "playing", "alerts": [
  {"id": 1797181509251, "alert": "blue_flag", "priority": 2, "side": "both", "at": 1797181509.25,
   "params": {}, "text_key": "care.alert.blue_flag"}]}
```

The stream gives the board when you connect and the whole board again on each change, so keep only the last one. The list says what to show the driver now, which is not the same as the state of the track:

- `start_light`, `lights_out`, `red_flag`, `penalty_pending`, `track_limit_warning` and `lap_invalidated` tell of a moment and stay for up to 5 seconds; `break_reminder`, for up to a minute. The others stay while what they tell of lasts.
- A pause empties the list, except for a `break_reminder`, and what was already happening when the game comes back is not told again.
- Alerts the driver turned off do not come.

So never read an empty list as a clear track: show the alerts that come, and nothing in their place. To know which flag and which safety car the driver sees now, read the [signals](#signals-for-rules-of-your-own).

| Field | What |
|---|---|
| `schema` | The contract: `kalmetra.care.alerts.v1` |
| `state` | `playing`: the game is sending. `waiting`: the recording is open and nothing comes from the game, as in a pause. `off`: the alerts are turned off. `absent`: no recording with alerts is open, or Care was off when it opened |
| `alerts` | The alerts showing now, the most urgent first |
| `id` | Changes each time an alert plays again, so you can tell a repeat from one that stays |
| `alert` | The name of the alert, from the table below |
| `priority` | 1 is the most urgent |
| `side` | `both`, `left` or `right`: the ear it plays in. For `car_alongside`, the sides that have a car |
| `at` | When it was raised, in seconds since 1970 |
| `params` | `count`: the number of the start light or of the warning |
| `text_key` | The key of its text in `GET /v1/locales/{language}`, with `{count}` where the number goes |

| `alert` | What |
|---|---|
| `start_light`, `lights_out` | The start |
| `car_alongside` | A car next to the driver's, on the `side` given |
| `red_flag`, `yellow_flag`, `blue_flag` | The flags |
| `safety_car`, `virtual_safety_car` | The safety car |
| `pit_speeding`, `pit_limiter_on` | Over the pit lane speed limit; pit limiter left on |
| `overtake_aid` | Overtake aid available |
| `penalty_pending`, `track_limit_warning`, `lap_invalidated` | Penalty to serve, track limits warning, lap invalidated |
| `break_reminder` | Time for a break. Comes only while the driver is not driving |

When the connection drops, or not even the sign of life comes, tell the driver: an empty screen would look like a clear track. Both kits give the state `lost` for that.

**What you can count on.** Within `v1`, for the alerts and for the signals below, fields and names are only added, never renamed or removed, so ignore the ones you do not know. A change that breaks this becomes `v2`, and `v1` stays for at least one more version of Kalmetra. [`sdk/openapi-care.json`](../../sdk/openapi-care.json) describes the contract, and a test keeps the API equal to it.

## Signals, for rules of your own

The signals are what the game shows the driver, before Care decides what to alert, in words that are the same for every game. `GET /v1/care/signals/stream` works as the stream of the alerts: everything known, when you connect and again on each change.

```json
{"schema": "kalmetra.care.signals.v1", "state": "playing",
 "signals": {"flag": "yellow", "safety_car": "none", "in_pit_lane": false, "pit_limiter": false,
             "pit_speed_margin_kmh": null, "pending_penalties": 0, "track_limit_warnings": 1,
             "lap_invalid": false, "overtake_aid": "none", "car_alongside": "left", "driving": true},
 "moments": [{"id": 1797181509251, "moment": "start_light", "at": 1797181509.25, "params": {"count": 3}}]}
```

| Signal | Values |
|---|---|
| `flag` | The flag shown to this driver, not the state of the whole track: `none`, `green`, `blue` or `yellow`. A red flag comes only in `moments` |
| `safety_car` | `none`, `full`, `virtual` or `formation` (the formation lap) |
| `in_pit_lane`, `pit_limiter`, `lap_invalid` | `true` or `false` |
| `pit_speed_margin_kmh` | How far over the pit lane speed limit the car is, below zero when under it; `null` out of the pit lane. Comes up to about 20 times a second |
| `pending_penalties` | Penalties still to serve in the pits |
| `track_limit_warnings` | Track limits warnings so far |
| `overtake_aid` | `none`, `wing` (the movable rear wing) or `energy` (extra electric power) |
| `car_alongside` | Which sides of the car have another one next to it: `none`, `left`, `right` or `both` |
| `driving` | `true` on the track and in the pit lane; `false` in the garage and once the car stops after the race |

A signal is `null` while it is not known: in a pause, with the alerts off, or before the game tells it. `moments` has what happened in the last 5 seconds: `start_light` (with `count`), `lights_out` and `red_flag`. The game tells when a red flag comes out, not when it ends, so keep it on your screen for as long as your program needs. `state` is the same as in the alerts.

To use your own alerts in place of the beeps, the driver turns off the sound and leaves the alerts on: with the alerts off, the signals stop too.

## Pages of your own

A web page that is not the dashboard, such as an overlay for a broadcast, reads the alerts, the signals and the texts (`/v1/locales`) once you allow its address:

```
kalmetra --allow-origin http://localhost:3000
```

Write it as the browser does, with `http://` or `https://` and the port if the address shows one, and repeat the option for each address. To a page that was not allowed, the browser shows only a failed connection, so the kit gives the state `lost`: if it never leaves it, check the address. `kalmetra api` takes the option too. A page opened from a file has no address to allow: serve it, for example with `python -m http.server 3000`.
