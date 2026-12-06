# Playlists

Zapline uses two kinds of playlists: **internal** and **public**.

## Internal

Located in [`streams/`](../streams). They hold every link currently known, grouped by country and by the service that
broadcasts it - purely for the convenience of moderating links.

In its simplest form:

```m3u
#EXTM3U
#EXTINF:-1 tvg-id="ExampleTV.us@SD",Example TV (720p)
https://example.com/playlist.m3u8
```

If a channel has a program guide in the database, the header also carries it:

```m3u
#EXTM3U x-tvg-url="https://example.com/guide.xml"
```

Because scripts process these files, a few rules apply:

- every file has the `.m3u` extension;
- the playlist begins with `#EXTM3U`;
- each link follows the [Stream Description Scheme](./stream-description-scheme.md);
- lines end with [CRLF](https://developer.mozilla.org/en-US/docs/Glossary/CRLF);
- the encoding is UTF-8 **without** BOM.

`zapline playlist lint` and `zapline playlist validate` enforce most of these rules.

## Public

Generated for end users by `zapline playlist generate` into `dist/`. Links are organised only by the channel's description in
the database: a channel whose broadcast area is `c/IT` lands in `countries/it.m3u`.

Unlike internal playlists, public playlists contain only the **best** link per channel/feed (by quality and labels); the
exception is `raw/`. If the link has a valid [stream ID](./stream-id.md), the logo, category, country and language are added:

```m3u
#EXTM3U x-tvg-url="https://example.com/guide.xml"
#EXTINF:-1 tvg-id="ExampleTV.us@SD" tvg-logo="https://example.com/logo.png" group-title="Movies",Example TV (720p)
https://example.com/playlist.m3u8
```

| Family | Path | Grouping |
| ------ | ---- | -------- |
| Everything | `index.m3u` | `group-title` = categories |
| By category | `index.category.m3u`, `categories/<id>.m3u` | category |
| By language | `index.language.m3u`, `languages/<code>.m3u` | language |
| By country | `index.country.m3u`, `countries/<cc>.m3u` (+ `int`, `undefined`) | broadcast country |
| By subdivision / city / region | `subdivisions/`, `cities/`, `regions/` | broadcast area |
| By source | `sources/<file>.m3u` | internal file |
| Raw | `raw/<file>.m3u` | internal file, unfiltered |
