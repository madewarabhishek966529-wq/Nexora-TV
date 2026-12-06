"""Public playlist generators (categories, countries, languages, regions, indexes ...)."""
from __future__ import annotations

import json
from collections.abc import Callable

from . import api
from .constants import EOL, PUBLIC_DIR
from .models import Playlist, Stream
from .storage import Storage
from .utils import group_by, order_by


class Generators:
    """Runs every generator over a prepared list of streams and logs what was written."""

    def __init__(self, streams: list[Stream], storage: Storage | None = None) -> None:
        self.streams = streams
        self.storage = storage or Storage(PUBLIC_DIR)
        self.log_lines: list[str] = []

    # ------------------------------------------------------------------ helpers
    def _write(self, kind: str, filepath: str, streams: list[Stream], raw: bool = False) -> None:
        playlist = Playlist(streams, public=True, raw=raw)
        self.storage.save(filepath, playlist.to_string())
        self.log_lines.append(json.dumps({"type": kind, "filepath": filepath, "count": len(playlist)}) + EOL)

    @staticmethod
    def _category_group_title(stream: Stream) -> Stream:
        title = ";".join(sorted(c.name for c in stream.get_categories()))
        if title:
            stream.group_title = title
        return stream

    def _sfw(self) -> list[Stream]:
        return [s for s in self.streams if s.is_sfw()]

    def _grouped(self, streams: list[Stream], getter: Callable[[Stream], list]) -> dict[str, list[Stream]]:
        groups: dict[str, list[Stream]] = {}
        for stream in streams:
            for item in getter(stream):
                groups.setdefault(item.code, []).append(stream)
        return groups

    # -------------------------------------------------------------- generators
    def raw(self) -> None:
        for filename, streams in group_by(self.streams, lambda s: s.get_filename()).items():
            self._write("raw", f"raw/{filename}", [self._category_group_title(s) for s in streams], raw=True)

    def categories(self) -> None:
        streams = self._sfw()
        for category in api.data.categories:
            matching = [self._category_group_title(s) for s in streams if s.has_category(category)]
            self._write("category", f"categories/{category.id}.m3u", matching)
        self._write("category", "categories/undefined.m3u", [s for s in streams if not s.get_categories()])

    def languages(self) -> None:
        streams = self._sfw()
        seen = {}
        for stream in streams:
            for language in stream.get_languages():
                seen[language.code] = language
        for language in sorted(seen.values(), key=lambda l: l.name):
            matching = [s for s in streams if s.has_language(language)]
            if matching:
                self._write("language", f"languages/{language.code}.m3u", matching)
        undefined = [s for s in streams if not s.get_languages()]
        if undefined:
            self._write("language", "languages/undefined.m3u", undefined)

    def countries(self) -> None:
        streams = self._sfw()
        for code, group in self._grouped(streams, lambda s: s.get_broadcast_countries()).items():
            self._write("country", f"countries/{code.lower()}.m3u", group)
        self._write("country", "countries/int.m3u", [s for s in streams if s.is_international()])
        self._write("country", "countries/undefined.m3u", [s for s in streams if not s.get_broadcast_area_codes()])

    def subdivisions(self) -> None:
        for code, group in self._grouped(self._sfw(), lambda s: s.get_broadcast_subdivisions()).items():
            self._write("subdivision", f"subdivisions/{code.lower()}.m3u", group)

    def cities(self) -> None:
        for code, group in self._grouped(self._sfw(), lambda s: s.get_broadcast_cities()).items():
            self._write("city", f"cities/{code.lower()}.m3u", group)

    def regions(self) -> None:
        for code, group in self._grouped(self._sfw(), lambda s: s.get_broadcast_regions()).items():
            self._write("region", f"regions/{code.lower()}.m3u", group)

    def sources(self) -> None:
        for filename, streams in group_by(self._sfw(), lambda s: s.get_filename()).items():
            if filename:
                self._write("source", f"sources/{filename}", [self._category_group_title(s) for s in streams])

    def index(self) -> None:
        streams = [self._category_group_title(s) for s in self._sfw()]
        self._write("index", "index.m3u", streams)

    def _index_by(self, filepath: str, groups_of: Callable[[Stream], list[str]],
                  last: dict[str, str]) -> None:
        grouped: list[Stream] = []
        for stream in self._sfw():
            for title in groups_of(stream):
                clone = stream.clone()
                clone.group_title = title
                grouped.append(clone)
        grouped = order_by(grouped, [lambda s: last.get(s.group_title, s.group_title)], ["asc"])
        self._write("index", filepath, grouped)

    def index_category(self) -> None:
        self._index_by(
            "index.category.m3u",
            lambda s: [c.name for c in s.get_categories()] or ["Undefined"],
            {"Undefined": "ZZ"},
        )

    def index_country(self) -> None:
        def titles(stream: Stream) -> list[str]:
            if not stream.get_broadcast_area_codes():
                return ["Undefined"]
            out = [c.name for c in stream.get_broadcast_countries()]
            if stream.is_international():
                out.append("International")
            return out

        self._index_by("index.country.m3u", titles, {"International": "ZZ", "Undefined": "ZZZ"})

    def index_language(self) -> None:
        self._index_by(
            "index.language.m3u",
            lambda s: [l.name for l in s.get_languages()] or ["Undefined"],
            {"Undefined": "ZZ"},
        )


def prepare_streams(streams: list[Stream]) -> list[Stream]:
    """Mark streams whose channel name is unique worldwide and sort them best-first."""
    countries_by_channel: dict[str | None, set] = {}
    for stream in streams:
        countries_by_channel.setdefault(stream.channel_name, set()).add(stream.country_name)
    for stream in streams:
        stream.has_unique_name = len(countries_by_channel.get(stream.channel_name, ())) == 1

    ordered = order_by(
        streams,
        [
            lambda s: s.channel_unique_name,
            lambda s: 1 if s.has_main_feed else 0,
            lambda s: s.feed_name,
            lambda s: -1 if s.is_geo_blocked else 0,
            lambda s: -1 if s.is_not_247 else 0,
            lambda s: s.get_vertical_resolution(),
        ],
        ["asc", "desc", "asc", "desc", "desc", "desc"],
    )
    # Keep only linkable streams, one (the best) per stream ID.
    linkable = [s for s in ordered if s.has_channel() and s.has_feed()]
    seen: set[str] = set()
    out = []
    for stream in linkable:
        sid = stream.get_id()
        if sid in seen:
            continue
        seen.add(sid)
        out.append(stream)
    return out
