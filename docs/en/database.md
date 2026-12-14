# History database

**English** | [Português (Brasil)](../pt-BR/database.md)

Kalmetra keeps the history of your sessions in a SQLite file, `kalmetra.db`, in the recordings folder. Any program can read it directly, without Kalmetra running. This page describes schema version 2.

## How it is filled

- After each session is saved, the recorder starts `kalmetra index` for that file in a separate idle-priority process. A session saved because Kalmetra was closing enters the history the next time Kalmetra starts.
- When the recorder starts, it adds every recording still missing from the history. If the recorder had stopped unexpectedly, the recovered recordings are added first.
- `kalmetra index` adds the missing recordings by hand. Each recording is read in full and its sessions replace what the history had for it, in one transaction.
- A recording that holds more than one game session gives one row per session.
- A session that comes back after being saved, for example after two minutes of silence, continues in a new recording, `..._part2.f1pcap`. Each part is a row of its own in `sessions`, with the same `session_label` and its `part` number. The game's lap history is cumulative, so the last part has every lap; the final classification comes in the last part too. If the recorder restarts in the middle of a session, the numbering starts again at 1 and the same part can appear more than once: order the rows of a session by `started_at`; the complete one is the one with `finished = 1`, or else the latest `ended_at`.
- Deleting a recording does not remove its rows. Renaming or moving a recording adds its sessions again under the new path.

## Reading it

- Open the file read-only, for example `file:kalmetra.db?mode=ro`. The database runs in WAL mode, so reading never waits for Kalmetra and Kalmetra never waits for a reader.
- The schema version is in `PRAGMA user_version`. A newer Kalmetra only adds to the schema: new tables or new columns. Check the version and ignore what you do not know.
- Version 2 changes no table: it empties `cars.best_lap_ms` where it was `0` and `cars.total_time_ms` for cars that did not finish, values that version 1 kept as the game sent them.
- The `id` columns change every time a recording is read again. To refer to a session from outside, use `game`, `session_label` and `started_at`.
- Times are UTC in ISO 8601 with milliseconds, as in `2026-12-13T17:05:09.250Z`. Durations are integers in milliseconds. Flags are `0` or `1`.

## Privacy

Only your own name and the names of AI drivers are stored. Other people appear only by car index: their `driver_name` is always empty. A car that a person drove at any moment of the session, even one the AI took over later, counts as a person's car. In online sessions only your name is stored, because an AI car there may have been taken over from a person before the recording began.

## Tables

### `recordings`

| Column | Meaning |
|---|---|
| `id` | Row id |
| `path` | Recording file, relative to the recordings folder, with `/` |
| `stamp` | File size and modification time when it was read; when the file changes, it is read again |
| `indexed_at` | When the recording was read |

### `sessions`

| Column | Meaning |
|---|---|
| `id` | Row id |
| `recording_id` | The recording it came from |
| `game` | Game id, such as `f1_25` |
| `session_label` | Session label from the game. For F1 25, `m_sessionUID` in 16 hex digits |
| `part` | Which part of the session the recording holds, from 1 |
| `started_at`, `ended_at` | Time of the session's first and last packet |
| `packet_count` | Packets recorded for the session |
| `finished` | `1` when the game sent the final classification |
| `category` | `practice`, `qualifying`, `race`, `time_trial` or `unknown`; empty if the session sent no session packet |
| `session_type`, `track` | The game's codes, as in the file names (see [recording format](recording-format.md)) |
| `online` | `1` online, `0` offline |

### `session_extras`

What only one game has, as name and value. Both are text.

| Name (F1 25) | Value |
|---|---|
| `car` | `f1-26`, `f1-generic` and the other car codes |
| `game_mode` | `grand-prix-23`, `time-trial`, `splitscreen`, `online-custom`, `online-weekly-event`, `story-mode-braking-point`, `my-team-career-25`, `driver-career-25`, `career-25-online`, `challenge-career-25`, `story-mode-apxgp`, `benchmark` |
| `ai_difficulty` | 0 to 110. Absent online and in time trial |
| `total_laps` | Laps of the session. Absent when the session has no set number of laps |
| `packet_format` | Telemetry format the game sent, `2026` |

A code the game sends that Kalmetra does not know keeps its number, as in `game-mode-99`.

### `cars`

One row per car of the session, keyed by `session_id` and `car_index`.

| Column | Meaning |
|---|---|
| `car_index` | Car index in the game's packets |
| `is_player`, `is_ai` | Your car; a car driven by the AI for the whole session |
| `driver_name` | Filled only for your car and, offline, for AI drivers |
| `team` | The game's team number. For F1 25, the "Team IDs" table of EA's 2026 document |
| `final_position`, `grid_position`, `laps_completed` | From the final classification; empty without it |
| `best_lap_ms`, `total_time_ms`, `penalty_ms` | From the final classification. `best_lap_ms` is empty without a complete lap. `total_time_ms` is kept only for a car that finished and does not include penalties |
| `result` | `invalid`, `inactive`, `active`, `finished`, `did-not-finish`, `disqualified`, `not-classified`, `retired` |

### `laps`

One row per completed lap, keyed by `session_id`, `car_index` and `lap_number`. Lap and sector times come from the game's own lap history.

| Column | Meaning |
|---|---|
| `lap_time_ms` | Lap time |
| `sector1_ms`, `sector2_ms`, `sector3_ms` | Sector times; a game with fewer sectors leaves the rest empty |
| `valid` | `0` when the game invalidated the lap |
| `top_speed_kmh` | Highest speed of the car on the lap. Right after the line, a sample counts for the new lap even while the game still reports the previous lap number for other cars |
