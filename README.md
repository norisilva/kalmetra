# Kalmetra

**English** | [Português (Brasil)](README.pt-BR.md)

Telemetry recorder for **F1 25** with the 2026 Season Pack, by Nori Silva.

Kalmetra listens to the telemetry the game sends over the network, writes every session to disk without weighing on the race, saves on its own when the session ends and organizes your history for later.

## Coming up

- Save automatically at the end of every session.
- Classify each session: race, offline race, qualifying, practice and the others.
- History in a SQLite database, with a documented schema other programs can read directly.
- History dashboard in the browser.
- Local, read-only API for other programs.
- SDK for Python and TypeScript.
- Room for other sim racing games.
- Interface and manual in English and Brazilian Portuguese, with more languages through language files.

## Principles

- **The race comes first.** Receiving a packet never waits for disk, compression or the database.
- **Your data stays with you.** Everything stays on your computer. The dashboard and the API only answer on this machine. Other human drivers show up by car number, not by name.

## License

MIT. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
