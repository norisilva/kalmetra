<p align="center"><img src="https://norisilva.github.io/kalmetra/brand/kalmetra-mark.svg" width="96" alt=""></p>

<h1 align="center">Kalmetra</h1>

<p align="center"><strong>Game telemetry for every program and every player.</strong></p>

<p align="center"><strong>English</strong> | <a href="https://github.com/norisilva/kalmetra/blob/main/README.pt-BR.md">Português (Brasil)</a></p>

Kalmetra is an open layer for game telemetry, by Nori Silva. It records what your game publishes, keeps it in open, documented formats and hands it, clean and organized, to any program: through an API, kits for Python and TypeScript, and files anyone can read. **Kalmetra Care**, its accessibility module, turns the same data into alerts you can hear and read while you drive.

Today it supports **F1 25** with the 2026 telemetry format. More racing games are on the way. It weighs almost nothing on the race and works next to the tools you already use.

The name comes from the Kalman filter, which turns noisy measurements into one clean estimate. Kalmetra follows the same idea: each game's format goes in, one clean model comes out.

## Get started

1. Download [`Kalmetra.exe`](https://github.com/norisilva/kalmetra/releases/latest/download/Kalmetra.exe) and open it. It is one portable file, with nothing to install and no administrator rights needed. Until it is digitally signed, Windows may warn about an unknown publisher: choose **More info** and **Run anyway**.
2. In the game, turn on UDP telemetry, format 2026, IP `127.0.0.1`, port 20777, or tick **Set up F1 25 for me** in the dashboard's settings.
3. Drive. Each session is saved on its own, and the history dashboard opens in your browser. Close the window to stop.

The [manual](https://github.com/norisilva/kalmetra/blob/main/docs/en/manual.md) covers the rest: using Kalmetra next to another telemetry program, a game on a console or another PC, getting your data out, and what to do when something goes wrong.

### Other ways to get it

Kalmetra runs on Windows, Linux and macOS, on the PC you play on or on another computer in your network.

| For | How |
|---|---|
| Any system with Python 3.12 or newer | `pip install "kalmetra[dashboard,care]"`, then `kalmetra`. `dashboard` and `care` (the sounds of Kalmetra Care) are optional: plain `pip install kalmetra` brings the recorder and the API |
| A home server, a LAN center or another computer | Install it there with `pip install kalmetra` and run `kalmetra record --bind 0.0.0.0`, then point the game's UDP address to that computer ([how to](https://github.com/norisilva/kalmetra/blob/main/docs/en/manual.md#6-game-on-another-device)) |
| Your own program | `pip install kalmetra-sdk` or `npm install kalmetra-sdk` |
| The dashboard as a program of its own | `pip install kalmetra-dashboard`, then `kalmetra-dashboard`: it serves the pages at `http://127.0.0.1:8730` and reads the data from the Kalmetra API |

## Integrate your program

Read sessions, laps and sectors from Kalmetra instead of learning each game's packets. The next game Kalmetra supports reaches your program through the same integration. Choose the way in that suits you:

| Way in | What it gives |
|---|---|
| [HTTP API](https://github.com/norisilva/kalmetra/blob/main/docs/en/api.md) | Sessions, cars, laps and sectors in JSON, described in OpenAPI |
| [Kits](https://github.com/norisilva/kalmetra/blob/main/docs/en/sdk.md) | `pip install kalmetra-sdk` or `npm install kalmetra-sdk`: typed, with no dependencies |
| Live packets | Every packet passed on, as the game sent it, to your program's port |
| [SQLite](https://github.com/norisilva/kalmetra/blob/main/docs/en/database.md) and [recordings](https://github.com/norisilva/kalmetra/blob/main/docs/en/recording-format.md) | The history and the raw session files, read directly, in documented formats |
| CSV | Each session's laps and sectors, for spreadsheets |

```python
from kalmetra_sdk import KalmetraClient

kalmetra = KalmetraClient()
for race in kalmetra.all_sessions(category="race"):
    print(race.game, race.track, race.started_at)
```

The API, the kits and the file formats are versioned: `v1` only gains fields and routes. See the [API](https://github.com/norisilva/kalmetra/blob/main/docs/en/api.md), the [SDK](https://github.com/norisilva/kalmetra/blob/main/docs/en/sdk.md) and [versions and updates](https://github.com/norisilva/kalmetra/blob/main/docs/en/updates.md).

## Why it exists

I was just another person who played now and then, raced as a hobby and had needs that no game or telemetry program met. I tried every one I could find, paid and free, and started writing my own. Then I looked at the whole scene: overlays, training, support for coaches and leagues, all good ideas, and all of them writing the same adapter for each game again.

We do not need this. YAGNI. It took me back to 2008, to my teacher Franklin Nascimento telling the story of Hibernate: a layer in between, so that each system no longer has to speak the dialect of each database. Replace "database" with "game", and that is Kalmetra.

If you build software for racing games: **integrate** your program, **contribute** if something could be better, or just **[open an issue](https://github.com/norisilva/kalmetra/issues/new)** saying what you need. Read [the whole story](https://norisilva.github.io/kalmetra/story/).

Nori Silva

## What you get

- **Every session, saved.** Each session goes to its own `.f1pcap` file as you drive, closed on the final results, when a new session starts or after two minutes without data. It is classified while it records: type, track, car and online or offline, decided by most of the session's packets. If the recorder stops unexpectedly, the next start recovers what was already written.
- **A history dashboard** at `http://127.0.0.1:8720`: every session with your result, the results of each race, lap and sector times, and charts of lap times and top speed against any other car.
- **Works alongside.** Already using another telemetry program? Kalmetra takes the game's packets and passes every one on to that program's port. Nothing changes on its side.
- **Light on the race.** About 6% of one processor core with the alerts on and about 2% without them, with zero packets lost, measured on a 6-minute time trial replayed at game speed. Everything heavy runs afterwards, at idle priority.
- **Your data, open.** Recordings in a [documented format](https://github.com/norisilva/kalmetra/blob/main/docs/en/recording-format.md), the history in a [SQLite database](https://github.com/norisilva/kalmetra/blob/main/docs/en/database.md) with a versioned schema, an [HTTP API](https://github.com/norisilva/kalmetra/blob/main/docs/en/api.md), and [kits for Python and TypeScript](https://github.com/norisilva/kalmetra/blob/main/docs/en/sdk.md). Each session's laps and sectors export to CSV from the dashboard, and its **Recordings** button opens the folder with your files.

## Kalmetra Care

Kalmetra Care is the accessibility module of Kalmetra. Racing games show much of what matters as a small signal on the screen. Care takes that same information from the telemetry the game publishes and gives it to the driver another way.

- **Sound and words.** Beeps in the headset and an **Alerts** page for a second screen: a car alongside (in the ear of its side), start lights, flags, safety car, pit limiter, overtake aid, penalties and invalidated laps. Each alert has its own symbol, never only a colour.
- **Set by each person.** Profiles to start from, such as everything on the screen or only the essentials, then sound, volume and each single alert, in the dashboard. On by default.
- **A break reminder.** After an hour of playing, and only when you are not driving.
- **For other programs too.** The same alerts as a versioned live feed, with one call in the Python and TypeScript kits, so any tool can offer them.

See the [Kalmetra Care guide](https://github.com/norisilva/kalmetra/blob/main/docs/en/care.md).

## Coming up

- **More games.** Other sims, such as iRacing and Assetto Corsa, each as a separate module behind the same interface.
- **More languages**, through language files.

## Principles

- **Open.** MIT license, documented formats, tests you can run.
- **Light.** The race comes first: receiving a packet never waits for disk, compression or the database.
- **Alongside.** Kalmetra works next to any program and never takes the game's port away from it.
- **Yours.** The recordings and the history are your files, in open formats, to use as you like.
- **For everyone.** Accessibility from the start: Kalmetra Care alerts you to flags, the safety car and more, by sound and on screen.

## Contributing

Kalmetra is open source and stays that way. Use it, read how it works, change it, build on it. Serious contributions are welcome: see [CONTRIBUTING.md](https://github.com/norisilva/kalmetra/blob/main/CONTRIBUTING.md).

## License

MIT. See [LICENSE](https://github.com/norisilva/kalmetra/blob/main/LICENSE) and [NOTICE](https://github.com/norisilva/kalmetra/blob/main/NOTICE).

F1 is a trademark of Formula One Licensing B.V. iRacing and Assetto Corsa are trademarks of their owners. Kalmetra is an independent project, not affiliated with or endorsed by them.
