# Kalmetra manual

**English** | [Português (Brasil)](../pt-BR/manual.md)

A short guide to recording your sessions with Kalmetra, using it next to other programs and getting your data out.

## 1. Start

1. Download [`Kalmetra.exe`](https://github.com/norisilva/kalmetra/releases/latest/download/Kalmetra.exe). It is one portable file: put it in any folder; there is nothing to install and no administrator rights are needed.
2. Open it. Until the program is digitally signed, Windows may warn about an unknown publisher: choose **More info**, then **Run anyway**.
3. A window shows what Kalmetra is doing, and the dashboard opens in your browser.
4. Set up the game (next section) and drive. Each session is saved on its own when it ends.
5. To stop, close the window. A session still open is saved first.

Your recordings, history and settings stay in `%LOCALAPPDATA%\Kalmetra`, not next to the program, so replacing or deleting `Kalmetra.exe` keeps them.

### Linux, macOS, or Windows with Python

With Python 3.12 or newer, install Kalmetra in an environment of its own and open it:

```
python3 -m venv kalmetra-env
kalmetra-env/bin/python -m pip install "kalmetra[dashboard,care]"
kalmetra-env/bin/kalmetra
```

On Windows, use `python` in place of `python3` and `kalmetra-env\Scripts` in place of `kalmetra-env/bin`. On Linux, the sounds also need the PortAudio package of the system (`libportaudio2` on Debian and Ubuntu). From there on, everything works as in steps 3 to 5. Outside Windows, your recordings, history and settings stay in `~/.local/share/kalmetra`.

## 2. Set up the game

The game has to send its telemetry to Kalmetra. Choose one way.

**Let Kalmetra do it.** In the dashboard, open **Settings** (the gear at the top) and tick **Set up F1 25 for me**, then save. From then on, each time Kalmetra opens with the game closed, it sets the game's telemetry for you. It keeps a copy of the game's settings file the first time, ending in `.kalmetra-backup`. It also turns off the game's broadcast and sends only to this computer, so a phone or another device that read the telemetry over the network stops getting it. If the game is open, Kalmetra only tells you to close it and open Kalmetra again.

**Do it in the game.** In F1 25, open **Settings**, **Telemetry Settings**, and set:

| Setting | Value |
|---|---|
| UDP Telemetry | On |
| UDP Broadcast Mode | Off |
| UDP IP Address | `127.0.0.1` |
| UDP Port | `20777`, or the port shown in Kalmetra's settings |
| UDP Send Rate | 60 |
| UDP Format | 2026 |

## 3. Use it with another telemetry program

Kalmetra does not take the game's port away from the programs you already use. It sits in front of them and passes every packet on, as soon as it arrives.

1. In the dashboard, open **Settings** and choose **With another program**.
2. Kalmetra suggests its own port `20778` and leaves the other program on `20777`, the port it already uses. Change them if yours are different, then save.
3. Point the game at Kalmetra's port (or let Kalmetra do it, as above).
4. Close Kalmetra and open it again. The window says it is passing packets on.

The other program changes nothing. While Kalmetra is closed, though, it gets nothing: open Kalmetra, or point the game back at the other program. Kalmetra cannot tell whether the other program is open: if it gets nothing, check that it is open and listens on that port. If the computer could not send some packets on, Kalmetra says how many when it stops.

## 4. The dashboard

The dashboard lives at `http://127.0.0.1:8720`. It shows:

- every session, newest first, with your result, filtered by kind of session and by online or offline;
- each session's results, lap and sector times, and charts of lap times and top speed, comparing your car with any other;
- in each session, **Export laps (CSV)**, which saves every lap and sector of every car to a file that spreadsheets and other programs open;
- **Recordings**, which opens the folder with your recordings in Windows Explorer;
- **Alerts**, a page for a second screen with the alerts that hold now (see [Kalmetra Care](care.md)), and **Alert preferences**;
- buttons to change the language, switch between light and dark, open the settings and check for a new version.

Other human drivers show up by car index, not by name. Your name and, offline, the AI drivers' names are shown.

## 5. Get your data out

Your telemetry is yours, in open and documented formats. Use whichever fits:

| What | Where | For |
|---|---|---|
| The full recording of each session | `.f1pcap` files in `%LOCALAPPDATA%\Kalmetra\recordings` ([format](recording-format.md)) | Programs that replay or analyse raw packets |
| The history: sessions, cars, laps, sectors, top speed | `kalmetra.db`, a SQLite file in the same folder ([schema](database.md)) | Spreadsheets, notebooks, any SQLite tool |
| The same history over HTTP | `http://127.0.0.1:8720/v1` ([API](api.md)) | Your own programs, in any language |
| Ready-made clients | `kalmetra-sdk` for Python and TypeScript ([SDK](sdk.md)) | Your own programs, with no parsing |
| The laps and sectors of one session | **Export laps (CSV)** on the session's page: one row per lap, times in milliseconds, comma-separated | Spreadsheets and analysis tools. In Excel set to Portuguese, open it with **Data**, **From Text/CSV** |
| The live packets | **With another program** in Settings | Any program that reads the game's telemetry |

The CSV has one row per lap with these columns: `session_id`, `game`, `track`, `session_type`, `car_index`, `driver` (empty for other human drivers), `team_id`, `is_player`, `lap`, `lap_time_ms`, `sector1_ms`, `sector2_ms`, `sector3_ms`, `valid` and `top_speed_kmh`. `track`, `session_type` and `team_id` are the codes of the [history](database.md), not names; times are in milliseconds.

The **Recordings** button at the top of the dashboard opens that folder. To back up or move to another computer, copy the `%LOCALAPPDATA%\Kalmetra` folder.

## 6. Game on another device

When the game runs on a console or another PC, Kalmetra can run on any computer in your network: Windows, Linux or macOS, even a server with no screen. There, it has to listen on the network. Run:

```
kalmetra record --bind 0.0.0.0
```

With the Windows file, open a terminal in its folder and write `.\Kalmetra.exe` in place of `kalmetra`.

In the game, set the UDP IP Address to the network address of the computer that runs Kalmetra. Windows may ask whether Kalmetra can use the network: allow it on private networks. On Linux and macOS, if there is a firewall, allow UDP port `20777`.

To see the dashboard at the same time, run `kalmetra api` in a second terminal and `kalmetra dashboard` in a third, and open `http://127.0.0.1:8730` on that computer. If it is a server with no screen, reach it from your own computer through SSH, and open the same address there:

```
ssh -L 8730:127.0.0.1:8730 user@server
```

With more than one game PC, run one Kalmetra for each, with its own `--port` and `--data-dir`.

## 7. When something goes wrong

| What you see | What to do |
|---|---|
| Nothing is recorded | Check the game settings of section 2: telemetry on, format 2026, the same port as Kalmetra. |
| "Could not listen on port" | Another program already uses that port. Close it, or use **With another program** (section 3). |
| "The game's settings were not found" | Open the game once so it creates its settings, or set the game by hand. |
| "The game is open" | Close the game, then open Kalmetra again before the game. |
| The browser did not open | Go to `http://127.0.0.1:8720` yourself. |
| The other program gets nothing | It is closed, or listens on another port than the one in Kalmetra's settings. |

If a recording stopped in the middle, for example after a crash or a power cut, the next start recovers what was already written, in the background.

## 8. Update and remove

- **Update:** in the dashboard, **Check for a new version**. It only looks when you ask and never installs anything. To update, close Kalmetra, download the new `Kalmetra.exe` and use it in place of the old one. More in [versions and updates](updates.md).
- **Remove:** delete `Kalmetra.exe`. To remove your data as well, delete `%LOCALAPPDATA%\Kalmetra`. If you let Kalmetra set up the game, the game's original settings are in the `.kalmetra-backup` file next to them.

## 9. Command line

`Kalmetra.exe` and, with Python, `kalmetra` (`pip install "kalmetra[dashboard]"`; without `[dashboard]` there is no dashboard, and Kalmetra says so) take the same commands. Without a command, they record and open the dashboard, using the settings of the dashboard, and take `--allow-origin` for [pages of your own](care.md#pages-of-your-own).

| Command | What it does |
|---|---|
| `record` | Only records. It uses only its options below, not the settings of the dashboard |
| `api` | Only serves the API, with the data and no pages (`--port`, `--data-dir`, `--game`, `--allow-origin`) |
| `dashboard` | Only serves the dashboard pages and passes their requests on to the API (`--port`, `--api-port`) |
| `index` | Adds missing recordings to the history |
| `recover` | Recovers recordings that stopped in the middle |
| `replay` | Sends a recording over UDP again, to test programs that read telemetry without opening the game |
| `update` | Checks for a new version |
| `care sound-test` | Plays the sounds of the alerts in your headset ([Kalmetra Care](care.md)) |

| Option of `record` | Default |
|---|---|
| `--port` | `20777` |
| `--bind` | `127.0.0.1`; `0.0.0.0` when the game runs on another device |
| `--forward-port` | none; passes every packet on to another program on this port of this computer |
| `--data-dir` | `%LOCALAPPDATA%\Kalmetra\recordings` on Windows, `~/.local/share/kalmetra/recordings` elsewhere |
| `--game` | `f1_25` |
| `--no-care`, `--no-sound`, `--volume`, `--screen-port` | the alerts, for this run only ([Kalmetra Care](care.md)) |
| `--lang` | the system language; `en` or `pt-BR`, also through `KALMETRA_LANG` |

| Option of `replay` | Default |
|---|---|
| `--target` | `127.0.0.1:20777`; repeat it to send to several programs |
| `--rate` | `1.0`, as recorded; `2` is twice as fast, `max` does not wait at all |
| `--loop` | off; starts over at the end, until Ctrl+C |
| `--seek` | `0`; the second of the recording to start at |
| `--max-pause` | `2`; the longest wait between packets, in seconds, so long pauses are cut |

`kalmetra replay RECORDING.f1pcap` sends every packet exactly as the game sent it. At the end, or on Ctrl+C, it tells the packets sent, the complete cycles, the time it took and the largest drift from the recorded pace. A few things to know:

- Close Kalmetra first, or send to another port: it listens on `20777` too and would record the replay as a new session.
- It takes finished recordings (`.f1pcap`), not one still being recorded (`.part`).
- With `--loop` and a late `--seek` in a long recording, each round starts with a few seconds of silence while the file is read up to that point.
- With `--rate max`, a program that reads slowly loses packets, as with any UDP sender.
- Sent to another computer, the packets may carry the names of other drivers. Kalmetra says so when it starts.

`--help` after any command lists everything it takes.

## 10. Alerts while you drive

Kalmetra Care beeps for the start lights, flags, the safety car, the pit limiter and more, and shows them on the dashboard's **Alerts** page. It is on by default. To turn it off or change the volume, open **Alert preferences** in the dashboard. Everything is in [Kalmetra Care](care.md).
