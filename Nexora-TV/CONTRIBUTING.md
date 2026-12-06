# Contributing Guide

- [Introduction](#introduction)
- [How to…?](#how-to)
- [Project structure](#project-structure)
- [Code contributions](#code-contributions)

## Introduction

Zapline is more than a list of links: it is a small knowledge base of channels, streams and program guides. To keep the data
organised we follow strict structural rules and ask contributors to run the checks below before submitting.

## How to…?

### Add a new stream link

1. Open a request using the *Add stream* issue form; once approved, `zapline playlist update` adds it on the next run, **or**
2. edit the right file in `streams/` and open a pull request (see [Playlists](docs/playlists.md)).

Before posting, make sure that:

- the [stream ID](docs/stream-id.md) is valid;
- the channel is not on the blocklist;
- the link is not already in the playlists (`grep -r "the-url" streams/`);
- the link is stable and works ([Stream testing](docs/stream-testing.md));
- the link is not [geo-blocked](docs/geo-blocking.md) - or, if it is, the request says so;
- the link is not an [Xtream Codes](docs/xtream-codes.md) server ([why?](FAQ.md#why-dont-you-accept-links-to-xtream-codes-servers));
- the link is not [tokenized](docs/tokenized-links.md);
- the link goes straight to the broadcast, without unnecessary redirects.

Then verify locally:

```sh
zapline playlist lint streams/xx.m3u
zapline playlist validate streams/xx.m3u
```

> A request without a valid stream ID or a working link is closed immediately.

### Fix a stream description

Most of a stream's description (channel name, feed name, categories, languages, broadcast area, logo) comes from the channel
database through the stream ID. A wrong description therefore means either the stream has the wrong ID (file an *Edit stream*
request) or the database entry is wrong (fix it in the database repository).

### Report a broken stream

File a *Report stream* request. Make sure the link is still in the playlists and is truly broken rather than geo-blocked.
You can check locally with `zapline playlist test streams/xx.m3u`.

### Remove a channel

Use the *Copyright claim* form. Only channel owners and their official representatives can request removal.

## Project structure

- `.github/` - workflows, issue templates, discussion templates
- `.readme/` - `template.md` used to build `PLAYLISTS.md`, plus a preview image
- `docs/` - documentation
- `src/zapline/` - the Python package
- `streams/` - internal playlists
- `tests/` - pytest suite and fixtures

## Code contributions

```sh
pip install -e ".[dev]"
python -m pytest -q
ruff check .
```

- Keep the package dependency-free (standard library only).
- Add a test for every behaviour you change; `tests/fixtures/` holds a tiny database you can extend.
- Internal playlists must keep **CRLF** line endings and **UTF-8 without BOM**; the tools preserve them for you.
