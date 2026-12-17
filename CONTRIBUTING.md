# Contributing to Kalmetra

**English** | [Português (Brasil)](CONTRIBUTING.pt-BR.md)

Kalmetra is open so that anyone can use it, understand it and extend it. Contributions that keep it light, honest and easy to extend are welcome: a new game, a new way to store or pass on data, a new language, a fix, a measurement.

## Three ways to take part

- **Integrate.** Use Kalmetra in your program, through the [API](docs/en/api.md), the [kits](docs/en/sdk.md) or the files, and tell us how it went.
- **Contribute.** If something could be better, improve it. The rest of this page shows how.
- **Open an issue.** No code needed. Say which game or which data your program needs, or what got in your way.

Why this matters: [the story of Kalmetra](https://norisilva.github.io/kalmetra/story/).

## Before you start

- For anything bigger than a small fix, open an issue first and say what you want to change and why. It saves you work that might not fit.
- Kalmetra runs on the player's PC during a race. A change that costs the race time does not go in, however useful.
- Data comes from the telemetry each game publishes for other programs, and goes out to people and programs.

## Set up

```
python -m venv .venv
.venv/Scripts/python -m pip install -e ./dashboard/server -e .[dev]     # .venv/bin/python on Linux and macOS
.venv/Scripts/python -m pytest -q
```

The dashboard and the TypeScript kit need Node 24:

```
cd dashboard && npm ci && npm test && npm run build
cd sdk/typescript && npm ci && npm test
```

The dashboard is a program of its own, apart from the backend: its pages are the React app in `dashboard/` and its small server is `dashboard/server/` (`kalmetra-dashboard`, which serves the pages and passes the requests for data on to the API). `npm run build` writes the pages into `dashboard/server/kalmetra_dashboard/site/`, which is not kept in the repository: run it once after cloning to see the dashboard, and again after changing it. The packages and the Windows program build it themselves, so people who install Kalmetra need no Node. It is optional for them: `pip install "kalmetra[dashboard]"`; without it `kalmetra` runs the recorder and the API only, and says so.

## How the code is laid out

Kalmetra follows ports and adapters (hexagonal architecture). Dependencies point inward:

| Folder | Holds | May import |
|---|---|---|
| `kalmetra/domain` | The model: sessions, laps, settings | Nothing of Kalmetra |
| `kalmetra/application` | The use cases and the ports (interfaces) they need | `domain` |
| `kalmetra/adapters` | Network, files, SQLite, HTTP API, command line | `application`, `domain` |
| `kalmetra/games/<game>` | Everything one game needs: packets, classification, setup, texts | `application`, `domain` |
| `kalmetra/i18n`, `kalmetra/locales` | The translator and the language files | Nothing of Kalmetra |
| `kalmetra/main.py` | The only place that knows every piece and wires them together | Everything |

The question for every change: does the next game, or the next output, come in as a new piece without editing what exists? A new game is a new folder under `kalmetra/games/` behind the game module interface, registered in `kalmetra/main.py`. Nothing outside `main.py` imports from `kalmetra/games/`.

The loop that receives packets only receives, timestamps and queues. Compression, writing, classification and indexing happen elsewhere. A change to that path comes with a before-and-after measurement from `benchmarks/replay.py`: packets lost, memory and processor.

## Rules for the code

- **Tests first.** Write the test that shows the change, then the code. Every pull request keeps `pytest`, the dashboard tests and the kit tests green.
- **English** for names, comments, log messages, commit messages and file names.
- **No user-facing text in code.** Every text a person reads comes from a language file: `kalmetra/locales/<lang>.json`, `kalmetra/games/<game>/locales/` for a game's own texts, or `dashboard/src/locales/` for the dashboard's. Add each new key to `en` and `pt-BR`.
- **Names that say what things do.** A comment only when the code cannot say why, in one line.
- **No new dependency** without discussing it in an issue first.
- **Privacy.** Other human drivers are shown by car index, never by name. Nothing is sent outside the computer. Never commit recordings, databases or personal data.
- **The API and the file formats keep their promises.** `v1` only gains fields and routes; `tests/sdk/test_api_description.py` and, for the live alerts, `test_care_description.py` guard it. When the API changes, update `sdk/openapi.json` or `sdk/openapi-care.json` and both kits in the same pull request.

## Pull requests

- One subject per pull request, with a description of what changed and why, and how you checked it.
- Commit messages in the imperative, in English, saying what the change does.
- By contributing, you agree that your contribution is licensed under the MIT license of the project.
