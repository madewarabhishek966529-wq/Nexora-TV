# Porting notes (TypeScript → Python)

Zapline re-implements the `iptv-org/iptv` scripts. This page lists what maps 1-to-1, what was approximated and what was not ported.

## Verified equivalent

- **Playlist round trip:** parsing and re-rendering all 326 internal playlists (19,195 streams) from the original repository
  reproduces every file byte-for-byte (excluding the guide header line, which depends on database data).
- Stream-name parsing (`Title (720p) [Geo-blocked;Not 24/7]`), `#EXTINF` / `#EXTVLCOPT` handling, CRLF output.
- Sorting rules for `format` and for the public playlists; "best link per stream ID" selection.
- Geography logic (countries, subdivisions with parents, cities, regions, international) and the NSFW rule.
- `validate` messages and severities, issue/discussion bot messages and statuses.

## Approximated

| Area | Original | Zapline |
| ---- | -------- | ------- |
| Database models | `@iptv-org/sdk` | `records.py` + `models.Stream`. Where the SDK's behaviour was not visible, sensible rules were used: a stream without a feed resolves to its channel's main feed; logos prefer feed-specific, then channel-level ones; languages come from the feed. |
| URL normalisation | `normalize-url` | `utils.normalize_url`: lower-cased host, default ports and credentials dropped, `utm_*` removed, duplicate/trailing slashes removed, parameters sorted as written, `decodeURI` semantics. Exotic schemes (`udp://@…`) are left mostly untouched. |
| Playlist lint | `m3u-linter` | `lint.py` implements ten rules of the same names. `no-dash` is not implemented and `no-trailing-spaces` stays off, as in the original config. |
| Link probing | `mediainfo.js` | `tester.py` checks HTTP status and sniffs the first 2 MB (HLS/DASH manifest, MPEG-TS, MP4, FLV, Matroska, Ogg, ASF). A deep container inspection may classify a few streams differently. |
| Network error codes | axios (`AXIOS_*`) | Node-style names (`ENOTFOUND`, `ECONNREFUSED`, `ENETUNREACH`, `EPROTO`, `ECONNRESET`, `TIMEOUT`). |
| Manifest parsing | `hls-parser`, `mpd-parser` | `streaminfo.py` reads `EXT-X-STREAM-INF` and DASH `Representation` elements for the highest-bandwidth rendition. |
| `playlist test` display | live redrawn table | Progress counter, then one table per file. |
| GitHub access | Octokit | `urllib` against REST and GraphQL. |

## Behaviour changes (deliberate)

- `playlist update`: a rejected **edit** is now fully rolled back (the original reverted only additions).
- `issue validate`: pull requests are never treated as issues when listing.
- Output directory defaults to `dist/` instead of `.gh-pages/` (change with `ZAPLINE_PUBLIC_DIR`).
- Directories and URLs are configurable through `ZAPLINE_*` variables; the original hard-coded `iptv-org` URLs.

## Not ported

- `playlist:edit` (interactive stream-mapping utility built on `@inquirer/prompts`).
- `report:create` (issue report generator).
- `act:*` npm shortcuts - run `gh act` directly (see [workflows](workflows.md)).
- The channel search index of `api.ts` (`searchChannels`); no command used it.

## Verification limits

The test suite runs against a small fixture database and patched network calls. The sandbox used to build this port had no
access to the live channel database, so a full-size `generate` run against it should be your first integration check:

```sh
zapline api load && zapline playlist validate --log-level error && zapline playlist generate
```
