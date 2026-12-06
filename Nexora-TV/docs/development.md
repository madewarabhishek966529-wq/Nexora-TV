# Development guide

## Setup

```sh
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Tests

```sh
python -m pytest -q
```

The suite uses a fixture database (`tests/fixtures/data`) and fixture playlists (`tests/fixtures/streams`). The `project`
fixture copies them into a temp directory and redirects every directory used by `commands.py`, so tests never touch your
real `streams/` folder. Network access is patched out (`get_stream_info`, `StreamTester.test`, `load_issues`, `load_discussions`).

What is covered: M3U parsing, name/quality/label parsing, URL validation and normalisation, sorting, issue-form parsing,
linting, HLS/DASH parsing, media sniffing, stream lookups, geography, best-link selection, every generator, `readme update`,
`validate`, `format`, `export`, the issue/discussion bots, `playlist update` (add / edit / remove) and `playlist test --fix`.

## Adding a command

1. Write `def my_command(...) -> int` in `commands.py` (return the exit code).
2. Register arguments in `cli.build_parser` and route in `cli.main`.
3. Add a test using the `project` fixture.
4. Document it in `docs/cli.md`.

## Adding a public playlist family

Add a method to `Generators` that calls `self._write(kind, filepath, streams)`, call it from `commands.playlist_generate`,
and (if it should appear in `PLAYLISTS.md`) add a table in `tables.py` and an `#include` in `.readme/template.md`.

## Style

`ruff check .` with a 120-column limit. Type hints everywhere; `from __future__ import annotations` in every module.
