# Channel database

Zapline does not own channel metadata. It reads a set of JSON files (by default from the public
`https://iptv-org.github.io/api`) into `ZAPLINE_DATA_DIR`. Point `ZAPLINE_API_URL` at your own mirror to use a different source.

| File | Fields used by Zapline |
| ---- | ---------------------- |
| `channels.json` | `id`, `name`, `country`, `categories[]`, `is_nsfw` |
| `feeds.json` | `channel`, `id`, `name`, `is_main`, `broadcast_area[]`, `languages[]` |
| `categories.json` | `id`, `name` |
| `languages.json` | `code`, `name` |
| `countries.json` | `code`, `name`, `flag` |
| `subdivisions.json` | `code`, `country`, `name`, `parent` |
| `cities.json` | `code`, `name`, `country`, `subdivision` |
| `regions.json` | `code`, `name`, `countries[]` |
| `logos.json` | `channel`, `feed`, `url`, `width`, `height`, `format`, `in_use` |
| `guides.json` | `channel`, `feed`, `sources[]` (`url`, `format`: `XML` or `GZIP`) |
| `blocklist.json` | `channel`, `reason` (`dmca` / `nsfw`), `ref` |

Unknown extra fields are ignored; missing files are treated as empty.

## Broadcast area codes

A feed's `broadcast_area` is a list of prefixed codes:

| Prefix | Meaning | Example |
| ------ | ------- | ------- |
| `c/` | country | `c/US` |
| `s/` | subdivision | `s/US-CA` |
| `ct/` | city | `ct/USLAX` |
| `r/` | region | `r/EUR` |

These decide which `countries/`, `subdivisions/`, `cities/` and `regions/` playlists a stream appears in.
A stream is **international** if its area contains a region or more than one country.

## Lookup tables

After `api.load_data()` the global `zapline.api.data` exposes: `categories_by_id`, `countries_by_code`, `subdivisions_by_code`,
`cities_by_code`, `regions_by_code`, `languages_by_code`, `channels_by_id`, `feeds_by_stream_id`, `feeds_by_channel`,
`blocklist_by_channel`, `guides_by_stream_id` and `logos_by_channel`.

## Using a fixture database

`tests/fixtures/data/` contains a tiny database (6 channels, 7 feeds) that exercises NSFW, blocklist, multi-country and city
logic. Copy that folder and set `ZAPLINE_DATA_DIR` to experiment without downloading anything.
