# Architecture

Zapline is a small pipeline: **internal playlists + channel database → validated, normalised data → public playlists**.

```text
                 ┌──────────────┐
  api load ────► │ temp/data/*  │  channels, feeds, logos, guides, blocklist ...
                 └──────┬───────┘
                        │ api.load_data()
  streams/*.m3u ─► PlaylistParser ─► Stream objects ─┬─► format  ─► streams/*.m3u
   (internal)        (m3u.py)        (models.py)     ├─► validate / lint / test
                                                     ├─► generate ─► dist/**.m3u + logs/generators.log
                                                     ├─► export   ─► .api/streams.json
                                                     └─► update   ◄─ GitHub issues
                                  logs/generators.log ─► readme update ─► PLAYLISTS.md
```

## Modules (`src/zapline/`)

| Module | Responsibility |
| ------ | -------------- |
| `cli.py` | `argparse` front end; maps `zapline <group> <command>` to functions in `commands.py` |
| `commands.py` | One function per command (`playlist_format`, `playlist_validate`, ...) |
| `constants.py` | Directories, URLs and the CRLF constant; every value can be overridden by environment variable |
| `records.py` | Dataclasses for database rows: `Channel`, `Feed`, `Category`, `Country`, `Subdivision`, `City`, `Region`, `Language`, `Logo`, `Guide`, `BlocklistRecord` |
| `api.py` | Downloads the database and builds the global `data` object with lookup tables (`channels_by_id`, `feeds_by_stream_id`, ...) |
| `m3u.py` | Tolerant M3U / `#EXTINF` / `#EXTVLCOPT` parser |
| `models.py` | `Stream` (all behaviour of one link), `Playlist` (renders M3U text), `IssueData` (form fields) |
| `parser.py` | Reads playlist files from a `Storage` into `Stream` objects |
| `storage.py` | Directory-rooted file access that preserves CRLF |
| `generators.py` | `Generators` class - one method per public playlist family, plus `prepare_streams` |
| `tables.py` | Builds the HTML/markdown fragments and expands `#include` in the readme template |
| `lint.py` | Syntax rules for internal playlists |
| `tester.py` | Live link probe with media-signature sniffing |
| `streaminfo.py` | Reads HLS / DASH manifests to detect quality |
| `github.py` | Issue-form parsing and a minimal REST + GraphQL client |
| `utils.py` | URL validation and normalisation, sorting, grouping |

## Key design decisions

- **No third-party runtime dependencies.** HTTP uses `urllib`, concurrency uses `concurrent.futures`, XML uses `xml.etree`.
- **A global `api.data`.** Like the original, models look related records up in one process-wide database. Tests load a fixture database into it.
- **Lossless playlists.** Internal playlists are parsed and re-rendered byte-for-byte (CRLF, attribute order, `#EXTVLCOPT` lines), so `format` produces minimal diffs.
- **Stable multi-key sorting.** `utils.order_by` mirrors lodash's `orderBy`, which is what makes the "best link first" ordering work.

## How "best link per channel" works

`generators.prepare_streams`:

1. marks each stream whose channel name is unique across countries (`has_unique_name`);
2. sorts by channel name, main-feed first, feed name, then un-geo-blocked, 24/7 and highest resolution first;
3. drops streams without a known channel *and* feed;
4. keeps only the first stream per stream ID.

The result feeds every public playlist except `raw/`, which is generated earlier from the unfiltered list.

## Line endings and encoding

Internal playlists are UTF-8 (no BOM) with **CRLF** line endings, as required by the project rules. `Storage` opens files with
`newline=""` so Python never translates them. When you read generated files in your own scripts, do the same.
