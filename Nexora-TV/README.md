# Zapline

> Curate, validate and publish IPTV playlists - from one tiny Python package with **zero runtime dependencies**.

Zapline is a Python port of the `iptv-org/iptv` toolchain (originally TypeScript/Node.js). It keeps the same
playlist format and the same workflow - *internal playlists in, public playlists out* - but runs anywhere Python 3.10+ runs.

## Table of contents

- [Quick start](#quick-start)
- [What it does](#what-it-does)
- [Commands](#commands)
- [Project layout](#project-layout)
- [Configuration](#configuration)
- [Documentation](#documentation)
- [Development](#development)
- [Legal](#legal)
- [License](#license)

## Quick start

```sh
pip install -e ".[dev]"      # or just: pip install -e .
zapline api load             # download the channel database to ./temp/data
zapline playlist validate    # check IDs and links
zapline playlist generate    # build every public playlist into ./dist
```

Without installing you can also run `PYTHONPATH=src python -m zapline ...`.

## What it does

| Stage | Command | Result |
| ----- | ------- | ------ |
| Fetch data | `zapline api load` | Channel, feed, logo, guide and blocklist JSON in `temp/data/` |
| Clean up | `zapline playlist format` | Normalised URLs, no duplicates, sorted, missing quality detected |
| Check syntax | `zapline playlist lint` | Header / `#EXTINF` / title / URL structure errors |
| Check content | `zapline playlist validate` | Unknown IDs, duplicate URLs, blocklisted channels |
| Probe links | `zapline playlist test` | Live check of every URL (`--fix` removes dead ones) |
| Publish | `zapline playlist generate` | `dist/` with categories, countries, languages, regions, cities, ... |
| Export | `zapline playlist export` | `.api/streams.json` |
| Docs | `zapline readme update` | `PLAYLISTS.md` with link tables |
| Automation | `zapline playlist update`, `issue validate`, `discussion validate` | GitHub issue / discussion bots |

## Commands

```text
zapline api load
zapline playlist format   [files...] [-p N] [-x PROXY] [-t MS]
zapline playlist lint     [files...]
zapline playlist validate [files...] [--log-level error|warning]
zapline playlist test     [files...] [-p N] [-x PROXY] [-t MS] [--fix]
zapline playlist generate
zapline playlist export
zapline playlist update
zapline readme update
zapline issue validate --body TEXT [--labels a,b]
zapline discussion validate --number N --body TEXT
```

Every command returns a non-zero exit code on errors, so they can be used directly in CI.
Full reference: [docs/cli.md](docs/cli.md).

## Project layout

```text
src/zapline/      the package (see docs/architecture.md)
streams/          internal playlists, one per country/source
tests/            pytest suite + fixture database
docs/             documentation
.readme/          template used to build PLAYLISTS.md
.github/          workflows, issue and discussion templates
```

## Configuration

All paths and URLs can be overridden with environment variables:

| Variable | Default | Purpose |
| -------- | ------- | ------- |
| `ZAPLINE_STREAMS_DIR` | `./streams` | Internal playlists |
| `ZAPLINE_PUBLIC_DIR` | `./dist` | Generated public playlists |
| `ZAPLINE_DATA_DIR` | `./temp/data` | Downloaded database |
| `ZAPLINE_LOGS_DIR` | `./temp/logs` | Logs (`generators.log`, `errors.txt`, ...) |
| `ZAPLINE_API_DIR` | `./.api` | `streams.json` export |
| `ZAPLINE_README_DIR` | `./.readme` | Markdown template and fragments |
| `ZAPLINE_API_URL` | `https://iptv-org.github.io/api` | Where the database is downloaded from |
| `ZAPLINE_BASE_URL` | `https://iptv-org.github.io/iptv` | Public base URL used in `PLAYLISTS.md` |
| `ZAPLINE_OWNER` / `ZAPLINE_REPO` | `iptv-org` / `iptv` | Repository used by the GitHub bots |
| `GITHUB_TOKEN` | - | Token for the GitHub bots |

## Documentation

- [Architecture](docs/architecture.md)
- [CLI reference](docs/cli.md)
- [Channel database](docs/database.md)
- [Playlists](docs/playlists.md) · [Stream description scheme](docs/stream-description-scheme.md) · [Stream ID](docs/stream-id.md)
- [Stream testing](docs/stream-testing.md) · [Geo-blocking](docs/geo-blocking.md) · [Tokenized links](docs/tokenized-links.md) · [Xtream Codes](docs/xtream-codes.md)
- [Workflows](docs/workflows.md)
- [Development guide](docs/development.md)
- [Porting notes (TypeScript → Python)](docs/porting-notes.md)
- [Contributing](CONTRIBUTING.md) · [FAQ](FAQ.md) · [Code of Conduct](CODE_OF_CONDUCT.md)

## Development

```sh
pip install -e ".[dev]"
python -m pytest -q
```

## Legal

No video files are stored in this repository. It only contains user-submitted links to publicly available stream URLs
which, to the best of our knowledge, were made public intentionally by the rights holders. If a link infringes your rights,
open an issue and it will be reviewed. Note that linking is not a copy of the content; to remove content from the web,
contact the host that actually serves it.

## License

[CC0 1.0](LICENSE) - public domain dedication, same as the project this was ported from.
