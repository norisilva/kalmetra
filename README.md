# Kalmetra

**English** | [Português (Brasil)](README.pt-BR.md)

Telemetry recorder for **F1 25** with the 2026 Season Pack, by Nori Silva.

Kalmetra listens to the telemetry the game sends over the network, writes every session to disk without weighing on the race, saves on its own when the session ends and organizes your history for later.

## Usage

On Windows, download [`Kalmetra.exe`](https://github.com/norisilva/kalmetra/releases/latest/download/Kalmetra.exe) and open it. There is nothing to install: it is one portable file, with Python inside, that runs from any folder without administrator rights. A window shows what the recorder is doing and the history dashboard opens in the browser; close the window to stop, and the open session is saved. Until the program is digitally signed, Windows may warn about an unknown publisher: choose **More info** and **Run anyway**. Recordings and history stay in `%LOCALAPPDATA%\Kalmetra`, so deleting or replacing `Kalmetra.exe` keeps them. The licenses of everything inside it are in `Kalmetra-notices.txt`, on the same releases page.

With Python 3.12 or newer, on any system:

```
pip install .
kalmetra
```

`kalmetra` on its own does what opening `Kalmetra.exe` does: it records and opens the dashboard. `kalmetra record` only records.

In the game, turn on UDP telemetry, format 2026, port 20777. Kalmetra writes each session to its own `.f1pcap` file as it happens and closes it when the session ends: on the final results, when a new session starts, or after two minutes without data. Each session is classified while it is recorded: type, track, car (F1 26 or generic) and online or offline, decided by most of the session's packets, never by the first one. The file name and the saved message say what it was, as in `..._race_jeddah_....f1pcap`. If the recorder stops unexpectedly, the next start recovers what was already written, in a separate low-priority process that gives way to the game.

| Option | Default |
|---|---|
| `--port` | `20777` |
| `--bind` | `127.0.0.1`; use `0.0.0.0` when the game runs on another device, such as a console |
| `--game` | `f1_25` |
| `--data-dir` | `%LOCALAPPDATA%\Kalmetra\recordings` on Windows, `~/.local/share/kalmetra/recordings` elsewhere |
| `--lang` | system language; `en` or `pt-BR`, also through `KALMETRA_LANG` |

After each session, a separate idle-priority process adds it to the history: `kalmetra.db`, a SQLite file in the recordings folder with sessions, cars, laps, sector times and top speed per lap. Only your name and, offline, the AI drivers' names are stored; other people appear by car index. `kalmetra index` adds missing recordings by hand.

`kalmetra api` opens the history dashboard at `http://127.0.0.1:8720`: every session with your result, the results of each race, lap and sector times, and charts of lap times and top speed, comparing your car with any other. The same address serves the read-only API to other programs on this computer. It runs at idle priority and loads nothing from the internet. Programs in Python or TypeScript can read it through the Kalmetra SDK.

`kalmetra update`, or the dashboard's **Check for a new version** button, asks the GitHub releases page for a newer version, only when you ask, and shows how to update. It never installs anything by itself.

The file format is described in [docs/en/recording-format.md](docs/en/recording-format.md), the history database in [docs/en/database.md](docs/en/database.md), the API in [docs/en/api.md](docs/en/api.md), the SDK in [docs/en/sdk.md](docs/en/sdk.md), and versions and updates in [docs/en/updates.md](docs/en/updates.md).

## Coming up

- Room for other sim racing games.
- Interface and manual in English and Brazilian Portuguese, with more languages through language files.

## Principles

- **The race comes first.** Receiving a packet never waits for disk, compression or the database.
- **Your data stays with you.** Everything stays on your computer; only an update check you ask for reaches GitHub, and it carries none of your sessions or settings, only what any request shows: your network address and the Kalmetra version. The dashboard and the API only answer on this machine. Other human drivers show up by car number, not by name.

## License

MIT. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
