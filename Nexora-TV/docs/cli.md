# CLI reference

Install with `pip install -e .` and run `zapline --help`, or run from a checkout with `PYTHONPATH=src python -m zapline --help`.
Every command exits with `0` on success and `1` when it found errors.

- [api load](#api-load)
- [playlist format](#playlist-format)
- [playlist lint](#playlist-lint)
- [playlist validate](#playlist-validate)
- [playlist test](#playlist-test)
- [playlist generate](#playlist-generate)
- [playlist export](#playlist-export)
- [playlist update](#playlist-update)
- [readme update](#readme-update)
- [issue validate](#issue-validate)
- [discussion validate](#discussion-validate)

## api load

Downloads the latest channel, feed, stream, logo, guide, region, language, country, subdivision, city, timezone, category and
blocklist data into `ZAPLINE_DATA_DIR` (default `./temp/data`), six files at a time.

```sh
zapline api load
```

## playlist format

Formats internal playlists: [URL normalisation](https://en.wikipedia.org/wiki/URI_normalization), duplicate removal, removal of
unknown IDs, filling in missing feed IDs, detecting missing quality from the stream's manifest, and sorting by title,
geo-blocked, not-24/7, quality and URL.

```sh
zapline playlist format                       # everything in streams/
zapline playlist format streams/fr.m3u        # one file
zapline playlist format -p 16 -t 3000         # 16 workers, 3 s probe timeout
zapline playlist format -x socks5://127.0.0.1:9050
```

| Option | Default | Meaning |
| ------ | ------- | ------- |
| `-p, --parallel N` | CPU count | Streams probed concurrently |
| `-t, --timeout MS` | `1000` | Manifest request timeout |
| `-x, --proxy URL` | - | HTTP(S) proxy |

## playlist lint

Checks internal playlists for syntax errors. Rules: `require-header`, `no-empty-lines`, `attribute-quotes`, `require-info`,
`require-title`, `require-link`, `no-whitespace-before-title`, `no-multi-spaces`, `no-extra-comma`, `space-before-paren`.

```sh
zapline playlist lint
zapline playlist lint streams/fr.m3u
```

## playlist validate

Checks IDs and links:

| Severity | Condition |
| -------- | --------- |
| warning | Missing channel ID, channel not in the database, missing feed ID, unknown feed |
| error | URL already present in another file (or twice), not a valid URL, channel on the blocklist (DMCA / NSFW) |

```sh
zapline playlist validate
zapline playlist validate streams/fr.m3u --log-level error
```

`--log-level error` hides warnings; the exit code is `1` only if there are errors.

## playlist test

Opens every link and reports a status. Hard errors (`ECONNREFUSED`, `ENOTFOUND`, `ENETUNREACH`, `EPROTO`, HTTP 404 / 410) count as
errors unless the stream carries a `Geo-blocked` or `Not 24/7` label; everything else is a warning.

```sh
zapline playlist test streams/fr.m3u
zapline playlist test streams/fr.m3u --fix    # rewrite the file without broken links
```

```text
streams/fr.m3u
┌─────┬───────────────────────────┬─────────────────────────────────┬───────────────┬──────────────────────────┐
│     │ tvg-id                    │ url                             │ labels        │ status                   │
├─────┼───────────────────────────┼─────────────────────────────────┼───────────────┼──────────────────────────┤
│ 0   │ 6ter.fr                   │ https://example.com/a.m3u8      │               │ OK                       │
│ 1   │ AlpedHuezTV.fr            │ https://example.com/b.m3u8      │ Not 24/7      │ HTTP_404_NOT_FOUND       │
└─────┴───────────────────────────┴─────────────────────────────────┴───────────────┴──────────────────────────┘
```

Status codes: `OK`, `NO_VIDEO` (response is not a playlist or recognised media container), `TIMEOUT`,
`HTTP_<status>_<TEXT>`, network codes such as `ENOTFOUND`, and `UNKNOWN_ERROR`.
Options: `-p`, `-t` (default `30000` ms), `-x`, `--fix`. Needs an internet connection.

## playlist generate

Builds every public playlist into `ZAPLINE_PUBLIC_DIR` (default `./dist`) and writes `temp/logs/generators.log`:

```text
dist/
├── index.m3u  index.category.m3u  index.country.m3u  index.language.m3u
├── categories/ languages/ countries/ subdivisions/ cities/ regions/
├── sources/    (one per internal playlist, best link per channel)
└── raw/        (one per internal playlist, unfiltered)
```

NSFW channels are never included in any playlist except `raw/`.

## playlist export

Writes `.api/streams.json` - every stream as an object (`channel`, `feed`, `title`, `url`, `quality`, `labels`, `user_agent`,
`referrer`), sorted by stream ID.

## playlist update

Reads open GitHub issues carrying the `approved` label and applies them: `streams:add`, `streams:edit` and `streams:remove`.
Uses `GITHUB_TOKEN` (and `ZAPLINE_OWNER` / `ZAPLINE_REPO`). Writes `temp/logs/playlist_update.log` containing `closes #N, ...`
for the processed issues. A failed edit is rolled back.

## readme update

Reads `generators.log`, writes `_categories.md`, `_languages.md`, `_countries.md` and `_regions.md` into `.readme/`, then expands
`#include "..."` lines of `.readme/template.md` into `PLAYLISTS.md`.

## issue validate

```sh
zapline issue validate --body "### Stream ID ..." --labels "streams:add"
```

Parses an issue form and, if there are problems, writes them to `temp/logs/errors.txt` and exits `1`.

## discussion validate

```sh
zapline discussion validate --number 123 --body "### Stream ID ..."
```

Writes `temp/logs/result.json` with `status` (`ok`, `fulfilled`, `invalid_channel_id`, `missing_feed_id`, `duplicate_request`),
`label`, `comment` and `close`. Exits `0` only for `fulfilled`.
