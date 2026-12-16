<p align="center"><img src="https://norisilva.github.io/kalmetra/brand/kalmetra-mark.svg" width="96" alt=""></p>

<h1 align="center">Kalmetra</h1>

<p align="center"><strong>Clean telemetry, for every program and every source.</strong></p>

<p align="center"><strong>English</strong> | <a href="https://github.com/norisilva/kalmetra/blob/main/README.pt-BR.md">Português (Brasil)</a></p>

Kalmetra is an open telemetry engineering layer, by Nori Silva. It takes the raw, noisy telemetry each source publishes, keeps it in open, documented formats and hands one clean model to any program, right next to the tools you already use. It weighs almost nothing on what it records, and nothing leaves your computer.

It starts with sim racing: today it supports **F1 25** with the 2026 telemetry format. More games are on the way, and later telemetry from software in general.

The name comes from the Kalman filter, which turns noisy measurements into one clean estimate. Kalmetra follows the same idea: each source's format goes in, one clean model comes out.

## Get started

1. Download [`Kalmetra.exe`](https://github.com/norisilva/kalmetra/releases/latest/download/Kalmetra.exe) and open it. It is one portable file, with nothing to install and no administrator rights needed. Until it is digitally signed, Windows may warn about an unknown publisher: choose **More info** and **Run anyway**.
2. In the game, turn on UDP telemetry, format 2026, IP `127.0.0.1`, port 20777, or tick **Set up F1 25 for me** in the dashboard's settings.
3. Drive. Each session is saved on its own, and the history dashboard opens in your browser. Close the window to stop.

The [manual](https://github.com/norisilva/kalmetra/blob/main/docs/en/manual.md) covers the rest: using Kalmetra next to another telemetry program, a game on a console or another PC, getting your data out, and what to do when something goes wrong.

**Windows, Linux and macOS.** Kalmetra runs on any of them with Python 3.12 or newer: `pip install "kalmetra[dashboard]"`, then `kalmetra`. Plain `pip install kalmetra` leaves the dashboard out: you still get the recorder and the API. The ready-to-run `Kalmetra.exe` is Windows only for now, because the only source it reads today, F1 25, runs on Windows. A ready-to-run build for another system comes with the first source that runs there.

## What you get

- **Every session, saved.** Each session goes to its own `.f1pcap` file as you drive, closed on the final results, when a new session starts or after two minutes without data. It is classified while it records: type, track, car and online or offline, decided by most of the session's packets. If the recorder stops unexpectedly, the next start recovers what was already written.
- **A history dashboard** at `http://127.0.0.1:8720`: every session with your result, the results of each race, lap and sector times, and charts of lap times and top speed against any other car.
- **Works alongside.** Already using another telemetry program? Kalmetra takes the game's packets and passes every one on to that program's port. Nothing changes on its side.
- **Light on the race.** 1.6% of one processor core with zero packets lost, measured on a 6-minute time trial replayed at game speed. Everything heavy runs afterwards, at idle priority.
- **Alerts while you drive.** Kalmetra Care turns what the game already shows into beeps in your headset and an **Alerts** page for a second screen: start lights, flags, safety car, pit limiter, penalties. On by default, light on the race, and it only reads what the game publishes. See [Kalmetra Care](https://github.com/norisilva/kalmetra/blob/main/docs/en/care.md).
- **Your data, open.** Recordings in a [documented format](https://github.com/norisilva/kalmetra/blob/main/docs/en/recording-format.md), the history in a [SQLite database](https://github.com/norisilva/kalmetra/blob/main/docs/en/database.md) with a versioned schema, a local [HTTP API](https://github.com/norisilva/kalmetra/blob/main/docs/en/api.md), and [kits for Python and TypeScript](https://github.com/norisilva/kalmetra/blob/main/docs/en/sdk.md). Each session's laps and sectors export to CSV from the dashboard, and its **Recordings** button opens the folder with your files.

## For developers

Read sessions, laps and sectors from Kalmetra instead of learning each game's packets. The next game Kalmetra supports reaches your tool through the same API.

```python
from kalmetra_sdk import KalmetraClient

kalmetra = KalmetraClient()
for race in kalmetra.all_sessions(category="race"):
    print(race.game, race.track, race.started_at)
```

The API, the kits and the file formats are versioned: `v1` only gains fields and routes. See the [API](https://github.com/norisilva/kalmetra/blob/main/docs/en/api.md), the [SDK](https://github.com/norisilva/kalmetra/blob/main/docs/en/sdk.md) and [versions and updates](https://github.com/norisilva/kalmetra/blob/main/docs/en/updates.md).

## Coming up

- **More accessibility.** Beeps in the left or right ear for a car alongside, accessibility profiles and a break reminder, and the alerts as a versioned feed for other programs and the kits, so any tool can offer them without writing its own accessibility code.
- **More games.** Other sims, such as iRacing and Assetto Corsa, each as a separate module behind the same interface.
- **More languages**, through language files.

## Principles

- **Open.** MIT license, documented formats, tests you can run.
- **Light.** The race comes first: receiving a packet never waits for disk, compression or the database.
- **Alongside.** Kalmetra works next to any program and never takes the game's port away from it.
- **Yours.** Everything stays on your computer. Only an update check you ask for reaches GitHub, carrying none of your sessions or settings. The dashboard and the API only answer on this machine. Other human drivers show up by car index, not by name.
- **For everyone.** Accessibility from the start: Kalmetra Care alerts you to flags, the safety car and more, by sound and on screen.

## Contributing

Kalmetra is open source and stays that way. Use it, read how it works, change it, build on it. Serious contributions are welcome: see [CONTRIBUTING.md](https://github.com/norisilva/kalmetra/blob/main/CONTRIBUTING.md).

## License

MIT. See [LICENSE](https://github.com/norisilva/kalmetra/blob/main/LICENSE) and [NOTICE](https://github.com/norisilva/kalmetra/blob/main/NOTICE).

F1 is a trademark of Formula One Licensing B.V. iRacing and Assetto Corsa are trademarks of their owners. Kalmetra is an independent project, not affiliated with or endorsed by them.
