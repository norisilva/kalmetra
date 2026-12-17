# Versions and updates

**English** | [Português (Brasil)](../pt-BR/updates.md)

## Checking for a new version

Press **Check for a new version** at the top of the dashboard, or run:

```
kalmetra update
```

Kalmetra then asks the [releases page](https://github.com/norisilva/kalmetra/releases) on GitHub which version is the latest. It does this only when you ask, never on its own, and sends nothing but that request: no sessions, no names, no settings. Like any request on the internet, GitHub sees your network address, and the request says which Kalmetra version asks. If there is a newer version, it shows its number, what is new, a link to its page and how to update. It never installs anything by itself.

To update, close every Kalmetra window. Using the portable `Kalmetra.exe`, download the new one from the release page and use it in place of the old: your recordings and history stay. Installed with pip, run:

```
python -m pip install --upgrade "kalmetra[dashboard,care]"
```

Leave out of the brackets what you do not use: `dashboard` is the dashboard, `care` the sounds of Kalmetra Care. Version 1.0.0 always brought the dashboard; from 1.1.0 on it comes with `dashboard`. Also from 1.1.0 on, `kalmetra api` alone answers only with data: for the pages, run `kalmetra`, or `kalmetra-dashboard` next to it.

A history written by an older Kalmetra is brought up to date the next time Kalmetra starts.

## Version numbers

Kalmetra, `kalmetra-dashboard`, `kalmetra-sdk` for Python and `kalmetra-sdk` for TypeScript come out together, with the same number, in the form `major.minor.patch`. From version 1.0.0:

- **patch** (1.0.**1**): fixes only.
- **minor** (1.**1**.0): something added, such as a new route, field, filter, command, option or game. Whatever worked before keeps working.
- **major** (**2**.0.0): something that may break a program or script that uses Kalmetra. It is said in the release notes.

What the promise covers:

| Part | Within one major version |
|---|---|
| [API](api.md) | `/v1` only gains routes, fields and optional parameters. A field that may be empty is said in its description and stays so. A test keeps the API from losing or changing anything [`sdk/openapi.json`](../../sdk/openapi.json) describes |
| [Live alerts and signals](care.md#alerts-in-your-own-program) | `kalmetra.care.alerts.v1` and `kalmetra.care.signals.v1` only gain fields and names. A test compares them with [`sdk/openapi-care.json`](../../sdk/openapi-care.json) |
| [SDK](sdk.md) | Calls, their parameters and the fields of their answers are kept |
| [Database](database.md) | The schema only gains tables and columns; the version in `PRAGMA user_version` says which |
| [Recording files](recording-format.md) | Kalmetra keeps reading every `.f1pcap` it wrote |
| Commands | Commands and options are kept. One exception was made in 1.1.0: the dashboard became a program of its own, so `kalmetra api` alone and plain `pip install kalmetra` no longer bring its pages |

Before 1.0.0, versions are previews and may change any of these.
