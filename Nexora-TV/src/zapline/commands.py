"""Implementation of every Zapline CLI command."""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from . import api, constants, tables
from .constants import API_DIR, LOGS_DIR, PUBLIC_DIR, README_DIR, ROOT_DIR, STREAMS_DIR
from .generators import Generators, prepare_streams
from .github import Issue, load_discussions, load_issues, parse_issue_body
from .lint import lint_text
from .models import Playlist, Stream
from .parser import PlaylistParser
from .storage import Storage
from .streaminfo import get_stream_info
from .tester import ERROR_STATUS_CODES, StreamTester
from .utils import group_by, has_valid_domain, is_uri, order_by, storage_path, truncate, uniq_by

# ------------------------------------------------------------------ console
_COLORS = {"red": 31, "green": 32, "yellow": 33, "gray": 90, "white": 37}


def color(text: str, name: str) -> str:
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return text
    return f"\033[{_COLORS[name]}m{text}\033[0m"


def underline(text: str) -> str:
    return f"\033[4m{text}\033[0m" if sys.stdout.isatty() and not os.environ.get("NO_COLOR") else text


def info(message: str) -> None:
    print(message, flush=True)


def _load_streams(storage: Storage, files: list[str]) -> list[Stream]:
    streams = PlaylistParser(storage).parse(files)
    for stream in streams:
        stream.set_guides(api.data.guides_by_stream_id.get(stream.get_id()))
    return streams


# ------------------------------------------------------------------ api:load
def api_load() -> int:
    api.download_data()
    return 0


# ----------------------------------------------------------- playlist:format
def playlist_format(files: list[str], parallel: int, proxy: str | None, timeout: int) -> int:
    info("loading data from api...")
    api.load_data()

    info("loading streams...")
    storage = Storage(STREAMS_DIR)
    selected = [storage_path(f, STREAMS_DIR) for f in files] if files else storage.list("**/*.m3u")
    streams = _load_streams(storage, selected)
    info(f"found {len(streams)} streams")

    info("normalizing links...")
    for stream in streams:
        stream.normalize_url()

    info("removing duplicates...")
    filepaths = uniq_by([s.get_filepath() for s in streams], lambda p: p)
    streams = uniq_by(streams, lambda s: s.url)

    info("removing wrong id...")
    for stream in streams:
        if not stream.get_channel():
            stream.tvg_id = ""
            stream.channel = ""
            stream.feed = ""

    info("adding the missing feed id...")
    for stream in streams:
        feed = stream.get_feed()
        if feed:
            stream.feed = feed.id
            stream.tvg_id = stream.get_id()

    info("adding the missing quality...")

    def detect(stream: Stream) -> None:
        if stream.quality:
            return
        result = get_stream_info(stream.url, stream.user_agent, stream.referrer, timeout, proxy)
        if result and result.height:
            stream.quality = f"{result.height}p"

    with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
        list(pool.map(detect, streams))

    info("sorting links...")
    streams = sort_internal(streams)

    info("saving...")
    grouped = group_by(streams, lambda s: s.get_filepath())
    for filepath in filepaths:
        storage.save(filepath, Playlist(grouped.get(filepath, []), public=False, raw=True).to_string())
    return 0


def sort_internal(streams: list[Stream]) -> list[Stream]:
    """Order used by ``playlist format``: title, geo-blocked, not-24/7, quality, then URL."""
    return order_by(
        streams,
        [lambda s: s.title, lambda s: -1 if s.is_geo_blocked else 0,
         lambda s: -1 if s.is_not_247 else 0, lambda s: s.get_vertical_resolution(), lambda s: s.url],
        ["asc", "desc", "desc", "desc", "asc"],
    )


# --------------------------------------------------------- playlist:validate
def playlist_validate(files: list[str], log_level: str | None) -> int:
    root = Storage(ROOT_DIR)
    parser = PlaylistParser(root)

    info("loading data from api...")
    api.load_data()

    info("loading streams...")
    selected_files = [storage_path(f, ROOT_DIR) for f in files] if files else root.list("streams/**/*.m3u")
    selected = parser.parse(selected_files)
    info(f"found {len(selected)} streams")

    info("creating buffer...")
    buffer: dict[str, Stream] = {}
    for stream in parser.parse(root.list("streams/**/*.m3u")):
        if not stream.filepath or stream.filepath not in selected_files:
            buffer[stream.url] = stream

    errors = warnings = 0
    for filepath, streams in group_by(selected, lambda s: s.get_filepath()).items():
        log: list[tuple[str, int, str]] = []
        for stream in streams:
            line = stream.get_line()
            if not stream.channel:
                log.append(("warning", line, f'"{stream.url}" is missing a channel ID'))
            else:
                if stream.channel not in api.data.channels_by_id:
                    log.append(("warning", line, f'"{stream.tvg_id}" is not in the database'))
                if not stream.feed:
                    log.append(("warning", line, f'"{stream.url}" is missing a feed ID'))
                elif stream.get_id() not in api.data.feeds_by_stream_id:
                    log.append(("warning", line,
                                f'There is no feed with the ID "{stream.feed}" in the database for the "{stream.channel}" channel'))

            if stream.url and stream.url in buffer:
                origin = buffer[stream.url]
                log.append(("error", line, f'"{stream.url}" is already in the "{origin.filepath}"'))
            else:
                buffer[stream.url] = stream

            if not is_uri(stream.url):
                log.append(("error", line, f'"{stream.url}" is not a valid URL'))

            for record in api.data.blocklist_by_channel.get(stream.channel or "", []):
                if record.reason == "dmca":
                    log.append(("error", line, f'"{record.channel}" is on the blocklist due to claims of copyright holders ({record.ref})'))
                elif record.reason == "nsfw":
                    log.append(("error", line, f'"{record.channel}" is on the blocklist due to NSFW content ({record.ref})'))

        if log_level == "error":
            log = [i for i in log if i[0] == "error"]
        elif log_level == "warning":
            log = [i for i in log if i[0] in ("warning", "error")]

        if log:
            print(f"\n{underline(filepath)}")
            for kind, line, message in log:
                label = color(kind.ljust(9), "red" if kind == "error" else "yellow")
                print(f" {color(str(line).ljust(6), 'gray')}{label}{message}")
                errors += kind == "error"
                warnings += kind == "warning"

    if errors or warnings:
        print(color(f"\n{errors + warnings} problems ({errors} errors, {warnings} warnings)", "red"))
        if errors:
            return 1
    return 0


# ---------------------------------------------------------- playlist:generate
def playlist_generate() -> int:
    info("loading data from api...")
    api.load_data()

    info("loading streams...")
    storage = Storage(STREAMS_DIR)
    streams = _load_streams(storage, storage.list("**/*.m3u"))
    info(f"found {len(streams)} streams")

    out = Generators(streams, Storage(PUBLIC_DIR))
    info("generating raw/...")
    out.raw()

    info("create unique names, sorting and filtering streams...")
    out.streams = prepare_streams(streams)

    for label, func in [
        ("categories/", out.categories), ("languages/", out.languages), ("countries/", out.countries),
        ("subdivisions/", out.subdivisions), ("cities/", out.cities), ("regions/", out.regions),
        ("sources/", out.sources), ("index.m3u", out.index), ("index.category.m3u", out.index_category),
        ("index.country.m3u", out.index_country), ("index.language.m3u", out.index_language),
    ]:
        info(f"generating {label}...")
        func()

    info("saving generators.log...")
    Storage(LOGS_DIR).save("generators.log", "".join(out.log_lines))
    return 0


# ------------------------------------------------------------ playlist:export
def playlist_export() -> int:
    info("loading data from api...")
    api.load_data()
    info("loading streams...")
    storage = Storage(STREAMS_DIR)
    streams = PlaylistParser(storage).parse(storage.list("**/*.m3u"))
    objects = [s.to_object() for s in sorted(streams, key=lambda s: s.get_id())]
    info(f"found {len(objects)} streams")
    info("saving to .api/streams.json...")
    Storage(API_DIR).save("streams.json", json.dumps(objects, ensure_ascii=False))
    return 0


# -------------------------------------------------------------- playlist:lint
def playlist_lint(files: list[str]) -> int:
    root = Storage(ROOT_DIR)
    selected = [storage_path(f, ROOT_DIR) for f in files] if files else root.list("streams/*.m3u")
    total = 0
    for filepath in selected:
        problems = lint_text(root.load(filepath))
        if problems:
            print(f"\n{underline(filepath)}")
            for p in problems:
                print(f" {str(p.line).ljust(6)}{color('error'.ljust(9), 'red')}{p.message}  ({p.rule})")
            total += len(problems)
    if total:
        print(color(f"\n{total} problems", "red"))
        return 1
    print(f"{len(selected)} file(s) checked, no problems found")
    return 0


# -------------------------------------------------------------- playlist:test
def _is_offline() -> bool:
    try:
        socket.gethostbyname("example.com")
        return False
    except OSError:
        return True


def _status_color(stream: Stream) -> str:
    if not stream.status_code:
        return "gray"
    if stream.status_code == "LOADING...":
        return "white"
    if stream.status_code == "OK":
        return "green"
    if stream.status_code in ERROR_STATUS_CODES and not stream.get_labels():
        return "red"
    return "yellow"


def _is_broken(stream: Stream) -> bool:
    return bool(stream.status_code) and not stream.get_labels() and stream.status_code in ERROR_STATUS_CODES


def render_table(streams: list[Stream]) -> str:
    cols = [("", 3), ("tvg-id", 25), ("url", 100), ("labels", 13), ("status", 25)]
    border = lambda l, m, r: l + m.join("─" * (w + 2) for _, w in cols) + r
    lines = [border("┌", "┬", "┐"),
             "│" + "│".join(f" {name.ljust(w)} " for name, w in cols) + "│",
             border("├", "┼", "┤")]
    for i, s in enumerate(streams):
        cells = [str(i), truncate(s.get_tvg_id(), 25), truncate(s.url, 100),
                 ";".join(s.get_labels()), s.status_code or "PENDING"]
        shade = _status_color(s)
        row = "│".join(color(f" {c[:w].ljust(w)} ", shade) for c, (_, w) in zip(cells, cols))
        lines.append("│" + row + "│")
    lines.append(border("└", "┴", "┘"))
    return "\n".join(lines)


def playlist_test(files: list[str], parallel: int, proxy: str | None, timeout: int, fix: bool) -> int:
    if _is_offline():
        print(color("Internet connection is required for the script to work", "red"))
        return 1

    info("loading data from api...")
    api.load_data()

    info("loading streams...")
    root = Storage(ROOT_DIR)
    selected = files or root.list(f"{os.path.relpath(STREAMS_DIR, ROOT_DIR)}/*.m3u")
    streams = _load_streams(root, selected)
    info(f"found {len(streams)} streams")

    tester = StreamTester(timeout, proxy)
    counts = {"errors": 0, "warnings": 0, "done": 0}
    lock = threading.Lock()

    def run(stream: Stream) -> None:
        stream.status_code = "LOADING..."
        stream.status_code = tester.test(stream).code
        with lock:
            counts["done"] += 1
            if stream.status_code != "OK":
                if stream.status_code in ERROR_STATUS_CODES and not stream.get_labels():
                    counts["errors"] += 1
                else:
                    counts["warnings"] += 1
            print(f"\r[{counts['done']}/{len(streams)}]", end="", file=sys.stderr, flush=True)

    with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
        list(pool.map(run, streams))
    print(file=sys.stderr)

    if fix:
        for filepath, group in group_by(streams, lambda s: s.filepath).items():
            keep = [s for s in group if not _is_broken(s)]
            root.save(filepath, Playlist(keep, public=False, raw=True).to_string())

    for filepath, group in group_by(streams, lambda s: s.filepath).items():
        print(f"\n{underline(filepath)}")
        print(render_table(group))

    if counts["errors"] or counts["warnings"]:
        print(color(f"\n{counts['errors'] + counts['warnings']} problems "
                    f"({counts['errors']} errors, {counts['warnings']} warnings)", "red"))
        if counts["errors"]:
            return 1
    return 0


# ------------------------------------------------------------- playlist:update
def playlist_update() -> int:
    processed: list[Issue] = []
    skipped: list[Issue] = []

    def log(issue: Issue, kind: str, level: str, message: str) -> None:
        print(f"[#{issue.number}] {kind}: └── {level}: {message}")

    info("loading data from api...")
    api.load_data()
    info("loading issues...")
    issues = load_issues()
    info("loading streams...")
    storage = Storage(STREAMS_DIR)
    streams = _load_streams(storage, storage.list("**/*.m3u"))

    def find(url: str) -> Stream | None:
        return next((s for s in streams if s.url == url), None)

    def add_stream(issue: Issue) -> None:
        kind, data = "streams/add", issue.data
        print(f"[#{issue.number}] {kind}: Issue #{issue.number}")
        if data.missing("stream_id"):
            log(issue, kind, "ERROR", 'The request is missing the "Stream ID"'); skipped.append(issue); return
        url = data.get_string("stream_url")
        if not url:
            log(issue, kind, "ERROR", 'The request is missing the "Stream URL"'); skipped.append(issue); return
        if find(url):
            log(issue, kind, "ERROR", f'The stream with the URL "{url}" is already included in the playlists')
            skipped.append(issue); return
        channel_id, _, feed_id = (data.get_string("stream_id") or "").partition("@")
        channel = api.data.channels_by_id.get(channel_id)
        if not channel:
            log(issue, kind, "ERROR", f'There is no channel with the ID "{channel_id}" in the database')
            skipped.append(issue); return
        records = api.data.blocklist_by_channel.get(channel_id)
        if records:
            for r in records:
                if r.reason == "dmca":
                    log(issue, kind, "ERROR", f"The channel has been added to our blocklist due to the claims of the copyright holder: {r.ref}")
                elif r.reason == "nsfw":
                    log(issue, kind, "ERROR", f"The channel has been added to our blocklist due to NSFW content: {r.ref}")
            skipped.append(issue); return

        user_agent = data.get_string("http_user_agent") or None
        referrer = data.get_string("http_referrer") or None
        quality = data.get_string("quality") or None
        if not quality:
            detected = get_stream_info(url, user_agent, referrer)
            if detected and detected.height:
                quality = f"{detected.height}p"

        stream = Stream(channel=channel_id, feed=feed_id or None, title=channel.name, url=url,
                        user_agent=user_agent, referrer=referrer, quality=quality)
        live247, geo = data.get_boolean("live_247"), data.get_boolean("geo_blocked")
        stream.is_not_247 = False if live247 is None else not live247
        stream.is_geo_blocked = geo is True
        stream.update_title().update_filepath()
        stream.set_guides(api.data.guides_by_stream_id.get(stream.get_id()))

        errors = stream.validate()
        if errors:
            for e in errors:
                log(issue, kind, "ERROR", e)
            skipped.append(issue)
            log(issue, kind, "INFO", "All changes have been reverted")
            return
        streams.append(stream)
        log(issue, kind, "INFO", "The stream has been added to playlists")
        processed.append(issue)

    def edit_stream(issue: Issue) -> None:
        kind, data = "streams/edit", issue.data
        print(f"[#{issue.number}] {kind}: Issue #{issue.number}")
        url = data.get_string("stream_url")
        if not url:
            log(issue, kind, "ERROR", 'The request is missing the "Stream URL"'); skipped.append(issue); return
        stream = find(url)
        if not stream:
            log(issue, kind, "ERROR", f'The stream with the URL "{url}" is missing from the playlists')
            skipped.append(issue); return
        backup = dict(stream.__dict__)
        stream.update_with_issue(data)
        stream.set_guides(api.data.guides_by_stream_id.get(stream.get_id()))
        errors = stream.validate()
        if errors:
            for e in errors:
                log(issue, kind, "ERROR", e)
            stream.__dict__.clear(); stream.__dict__.update(backup)
            skipped.append(issue)
            log(issue, kind, "INFO", "All changes have been reverted")
            return
        log(issue, kind, "INFO", "The stream description has been updated")
        processed.append(issue)

    def remove_stream(issue: Issue) -> None:
        kind, data = "streams/remove", issue.data
        print(f"[#{issue.number}] {kind}: Issue #{issue.number}")
        if data.missing("stream_url"):
            log(issue, kind, "ERROR", 'The request is missing the "Stream URL"'); skipped.append(issue); return
        changed = False
        for link in (data.get_string("stream_url") or "").splitlines():
            if not link.strip():
                continue
            found = find(link.strip())
            if found:
                found.removed = True
                changed = True
                log(issue, kind, "INFO", f'The stream with the URL "{link}" has been removed from the playlists')
            else:
                log(issue, kind, "ERROR", f'The stream with the URL "{link}" is missing from the playlists')
        if changed:
            processed.append(issue)
        else:
            log(issue, kind, "ERROR", "None of the URLs specified in the request were found in the playlists")
            skipped.append(issue)

    info("processing issues...")
    for issue in [i for i in issues if "approved" in i.labels]:
        if "streams:remove" in issue.labels:
            remove_stream(issue)
        elif "streams:edit" in issue.labels:
            edit_stream(issue)
        elif "streams:add" in issue.labels:
            add_stream(issue)

    info("saving streams...")
    for filepath, group in group_by(streams, lambda s: s.get_filepath()).items():
        keep = [s for s in group if not s.removed]
        storage.save(filepath, Playlist(keep, public=False, raw=True).to_string())

    info("saving logs...")
    Storage(LOGS_DIR).save("playlist_update.log", ", ".join(f"closes #{i.number}" for i in processed))
    info(f"skipped {len(skipped)} issue(s): {', '.join('#%d' % i.number for i in skipped)}")
    info(f"processed {len(processed)} issue(s): {', '.join('#%d' % i.number for i in processed)}")
    return 0


# -------------------------------------------------------------- readme:update
def readme_update() -> int:
    info("loading data from api...")
    api.load_data()
    info("creating category, language, countries and region tables...")
    tables.create_all(LOGS_DIR, README_DIR)
    info("updating PLAYLISTS.md...")
    tables.compile_markdown(f"{README_DIR}/template.md", f"{ROOT_DIR}/PLAYLISTS.md".replace("//", "/"))
    return 0


# ----------------------------------------------------- issue / discussion bots
def _validate_stream_id(stream_id: str) -> list[str]:
    errors: list[str] = []
    channel_id, _, feed_id = stream_id.partition("@")
    if not channel_id:
        return ["The request is missing the channel ID"]
    if channel_id not in api.data.channels_by_id:
        return [f'There is no channel with the ID "{channel_id}" in the database']
    for r in api.data.blocklist_by_channel.get(channel_id, []):
        if r.reason == "dmca":
            errors.append(f'The channel "{channel_id}" has been added to our blocklist due to the claims of the copyright holder: {r.ref}')
        elif r.reason == "nsfw":
            errors.append(f'The channel "{channel_id}" has been added to our blocklist due to NSFW content: {r.ref}')
    if not feed_id:
        errors.append("The request is missing the feed ID")
    elif stream_id not in api.data.feeds_by_stream_id:
        errors.append(f'There is no feed with the ID "{feed_id}" for the "{channel_id}" channel in the database')
    return errors


def issue_validate(body: str, labels: str) -> int:
    info("loading data from api...")
    api.load_data()
    info("loading streams...")
    storage = Storage(STREAMS_DIR)
    streams = PlaylistParser(storage).parse(storage.list("**/*.m3u"))
    urls = {s.url for s in streams}

    data = parse_issue_body(body)
    errors: list[str] = []

    def finish() -> int:
        if errors:
            message = "The request contains error(s):" + "".join(f"\r\n- {e}" for e in errors)
            Storage(LOGS_DIR).save("errors.txt", message)
            return 1
        return 0

    if "streams:add" in labels:
        stream_id = data.get_string("stream_id")
        if not stream_id:
            errors.append('The request is missing the "Stream ID"')
        else:
            errors += _validate_stream_id(stream_id)
        url = data.get_string("stream_url")
        if not url:
            errors.append('The request is missing the "Stream URL"')
        else:
            if not is_uri(url) or not has_valid_domain(url):
                errors.append(f'The stream URL "{url}" is invalid')
            if url in urls:
                errors.append(f'The stream with the URL "{url}" is already included in the playlists')
    elif "streams:remove" in labels:
        links = data.get_string("stream_url") or ""
        if not links:
            errors.append('The request is missing the "Stream URL"')
        for link in links.splitlines():
            if link.strip() and link.strip() not in urls:
                errors.append(f'The stream with the URL "{link}" is missing from the playlists')
    elif "streams:edit" in labels:
        url = data.get_string("stream_url")
        if not url:
            errors.append('The request is missing the "Stream URL"')
        elif url not in urls:
            errors.append(f'The stream with the URL "{url}" is missing from the playlists')
        if not data.is_deleted("stream_id") and data.get_string("stream_id"):
            errors += _validate_stream_id(data.get_string("stream_id") or "")
        if data.missing(["stream_id", "quality", "live_247", "geo_blocked", "http_user_agent", "http_referrer"]):
            errors.append("The request does not contain any changes")
    return finish()


def discussion_validate(number: int, body: str) -> int:
    info("loading discussions...")
    discussions = load_discussions()
    info("loading data from api...")
    api.load_data()
    info("loading streams...")
    storage = Storage(STREAMS_DIR)
    files = storage.list("**/*.m3u")
    streams = PlaylistParser(storage).parse(files)
    ids = {s.get_id() for s in streams}

    data = parse_issue_body(body, {"Stream ID": "stream_id", "Channel ID": "channel_id"}, map_yes_no=False)
    stream_id = data.get_string("stream_id") or data.get_string("channel_id") or ""
    channel_id, _, feed_id = stream_id.partition("@")

    seen: set[str] = set()
    original: int | None = None
    for d in discussions:
        if d.number < number and d.category == "Channel Search":
            existing = d.data.get_string("stream_id") or d.data.get_string("channel_id") or ""
            if existing:
                seen.add(existing)
                if existing == stream_id and original is None:
                    original = d.number

    status = "ok"
    if not channel_id or channel_id not in api.data.channels_by_id:
        status = "invalid_channel_id"
    elif not feed_id:
        status = "missing_feed_id"
    elif stream_id in seen:
        status = "duplicate_request"
    elif stream_id in ids:
        status = "fulfilled"

    repo = os.environ.get("GITHUB_REPOSITORY", f"{constants.OWNER}/{constants.REPO}")
    sha = os.environ.get("GITHUB_SHA", "master")
    comment, label, close = "", "check:passed", "false"
    if status == "fulfilled":
        for path in files:
            lines = storage.load(path).splitlines()
            idx = next((i for i, l in enumerate(lines) if f'tvg-id="{stream_id}"' in l), -1)
            if idx != -1:
                comment = (f'A link to the "{stream_id}" stream is already in the playlist: '
                           f"https://github.com/{repo}/blob/{sha}/streams/{path}#L{idx + 1}-L{idx + 2}")
                label, close = "check:failed", "true"
                break
    elif status == "duplicate_request":
        comment, label, close = f"Duplicate of #{original}.", "check:failed", "true"
    elif status == "invalid_channel_id":
        comment, label, close = f'There is no channel with the ID "{channel_id}" in the database.', "check:failed", "true"
    elif status == "missing_feed_id":
        comment, label, close = "The request is missing the feed ID.", "check:failed", "true"

    result = {"number": number, "streamId": stream_id, "status": status,
              "label": label, "comment": comment, "close": close}
    Storage(LOGS_DIR).save("result.json", json.dumps(result, indent=2))
    return 0 if status == "fulfilled" else 1
