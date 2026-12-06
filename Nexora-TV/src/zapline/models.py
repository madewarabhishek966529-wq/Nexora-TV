"""Domain models: :class:`Stream` and :class:`Playlist`."""
from __future__ import annotations

import copy
import os
import re
from dataclasses import dataclass, field
from typing import Any

from . import api
from .m3u import PlaylistItem
from .records import Category, Channel, City, Country, Feed, Guide, Language, Logo, Region, Subdivision
from .utils import is_uri, normalize_url, order_by, uniq_by

LOGO_FORMAT_LEVEL = {"SVG": 0, "PNG": 3, "APNG": 1, "WebP": 1, "AVIF": 1, "JPEG": 2, "GIF": 1}


@dataclass
class IssueData:
    """Key/value form fields parsed from a GitHub issue body (see :func:`parse_issue_body`)."""

    values: dict[str, str] = field(default_factory=dict)

    def has(self, key: str) -> bool:
        return key in self.values

    def missing(self, key: str | list[str]) -> bool:
        keys = key if isinstance(key, list) else [key]
        return all(k not in self.values for k in keys)

    def is_deleted(self, key: str) -> bool:
        return self.values.get(key) == "~"

    def get_boolean(self, key: str) -> bool | None:
        value = self.values.get(key)
        if value is None or value == "":
            return None
        return value == "TRUE"

    def get_string(self, key: str) -> str | None:
        return self.values.get(key)

    def get_array(self, key: str) -> list[str] | None:
        if key not in self.values:
            return None
        value = self.values[key]
        return [] if not value or self.is_deleted(key) else value.split("\r\n")


class Stream:
    """A single playable link plus everything we know about it."""

    def __init__(
        self,
        channel: str | None = None,
        feed: str | None = None,
        title: str = "",
        url: str = "",
        quality: str | None = None,
        user_agent: str | None = None,
        referrer: str | None = None,
    ) -> None:
        self.channel = channel
        self.feed = feed
        self.title = title
        self.url = url
        self.quality = quality
        self.user_agent = user_agent
        self.referrer = referrer

        self.filepath: str | None = None
        self.line: int | None = None
        self.group_title = "Undefined"
        self.removed = False
        self.tvg_id: str | None = None
        self.status_code: str | None = None
        self.guides: list[Guide] = []
        self.is_not_247: bool | None = None
        self.is_geo_blocked: bool | None = None
        self.has_main_feed: bool | None = False
        self.has_unique_name = False
        self.channel_name: str | None = None
        self.feed_name: str | None = None
        self.country_name: str | None = None
        self.channel_unique_name: str | None = None

    # ------------------------------------------------------------ construction
    @staticmethod
    def parse_name(name: str) -> tuple[str, list[str], str]:
        """Split ``Title (720p) [Geo-blocked;Not 24/7]`` into title, labels and quality."""
        title = name
        m = re.search(r" \[(.*)\]$", title)
        labels = m.group(1) if m else ""
        title = re.sub(r" \[" + re.escape(labels) + r"\]$", "", title)
        m = re.search(r" \(([0-9]+[pi])\)$", title)
        quality = m.group(1) if m else ""
        title = re.sub(r" \(" + re.escape(quality) + r"\)$", "", title)
        return title, labels.split(";"), quality

    @classmethod
    def from_playlist_item(cls, item: PlaylistItem) -> Stream:
        if not item.name:
            raise ValueError(f'"name" property is required (line {item.line})')
        if not item.url:
            raise ValueError(f'"url" property is required (line {item.line})')

        tvg_id = item.tvg_id or ""
        channel_id, _, feed_id = tvg_id.partition("@")
        title, labels, quality = cls.parse_name(item.name)

        stream = cls(
            channel=channel_id or None,
            feed=feed_id or None,
            title=title,
            url=item.url,
            quality=quality or None,
            referrer=item.referrer,
            user_agent=item.user_agent,
        )
        stream.tvg_id = tvg_id
        stream.line = item.line
        stream.is_not_247 = "Not 24/7" in labels
        stream.is_geo_blocked = "Geo-blocked" in labels

        feed = stream.get_feed()
        stream.has_main_feed = feed.is_main if feed else None
        stream.feed_name = feed.name if feed else None

        channel = stream.get_channel()
        stream.channel_name = channel.name if channel else None
        country = channel and api.data.countries_by_code.get(channel.country)
        stream.country_name = country.name if country else None
        stream.channel_unique_name = f"{stream.channel_name} ({stream.country_name})" if channel else None
        return stream

    def clone(self) -> Stream:
        return copy.copy(self)

    # ----------------------------------------------------------------- lookups
    def get_id(self) -> str:
        if self.channel and self.feed:
            return f"{self.channel}@{self.feed}"
        return self.channel or ""

    def get_tvg_id(self) -> str:
        return self.tvg_id or self.get_id()

    def get_channel(self) -> Channel | None:
        return api.data.channels_by_id.get(self.channel) if self.channel else None

    def get_feed(self) -> Feed | None:
        if not self.channel:
            return None
        if self.feed:
            return api.data.feeds_by_stream_id.get(self.get_id())
        feeds = api.data.feeds_by_channel.get(self.channel, [])
        return next((f for f in feeds if f.is_main), None)

    def get_categories(self) -> list[Category]:
        channel = self.get_channel()
        if not channel:
            return []
        found = (api.data.categories_by_id.get(cid) for cid in channel.categories)
        return [c for c in found if c]

    def get_languages(self) -> list[Language]:
        feed = self.get_feed()
        if not feed:
            return []
        found = (api.data.languages_by_code.get(code) for code in feed.languages)
        return [l for l in found if l]

    def get_broadcast_area_codes(self) -> list[str]:
        feed = self.get_feed()
        return list(feed.broadcast_area) if feed else []

    def has_channel(self) -> bool:
        return bool(self.channel) and self.get_channel() is not None

    def has_feed(self) -> bool:
        return bool(self.feed) and self.get_feed() is not None

    def has_category(self, category: Category) -> bool:
        channel = self.get_channel()
        return bool(channel) and category.id in channel.categories

    def has_language(self, language: Language) -> bool:
        return any(l.code == language.code for l in self.get_languages())

    def is_sfw(self) -> bool:
        channel = self.get_channel()
        return True if not channel else not channel.is_nsfw

    def is_international(self) -> bool:
        codes = self.get_broadcast_area_codes()
        if any(c.startswith("r/") for c in codes) or ";".join(codes).find("r/") != -1:
            return True
        return len([c for c in codes if "c/" in c]) > 1

    # ------------------------------------------------------ broadcast geography
    def get_broadcast_countries(self) -> list[Country]:
        data, out = api.data, []
        feed = self.get_feed()
        if not feed:
            return out
        for kind, code in feed.locations():
            country = None
            if kind == "country":
                country = data.countries_by_code.get(code)
            elif kind == "subdivision":
                sub = data.subdivisions_by_code.get(code)
                country = data.countries_by_code.get(sub.country) if sub else None
            elif kind == "city":
                city = data.cities_by_code.get(code)
                country = data.countries_by_code.get(city.country) if city else None
            if country:
                out.append(country)
        return uniq_by(out, lambda c: c.code)

    def get_broadcast_subdivisions(self) -> list[Subdivision]:
        data, out = api.data, []
        feed = self.get_feed()
        if not feed:
            return out

        def add_with_parent(sub: Subdivision | None) -> None:
            if not sub:
                return
            out.append(sub)
            parent = data.subdivisions_by_code.get(sub.parent) if sub.parent else None
            if parent:
                out.append(parent)

        for kind, code in feed.locations():
            if kind == "subdivision":
                add_with_parent(data.subdivisions_by_code.get(code))
            elif kind == "city":
                city = data.cities_by_code.get(code)
                if city and city.subdivision:
                    add_with_parent(data.subdivisions_by_code.get(city.subdivision))
        return uniq_by(out, lambda s: s.code)

    def get_broadcast_cities(self) -> list[City]:
        feed = self.get_feed()
        if not feed:
            return []
        cities = (api.data.cities_by_code.get(code) for kind, code in feed.locations() if kind == "city")
        return uniq_by([c for c in cities if c], lambda c: c.code)

    def get_broadcast_regions(self) -> list[Region]:
        data, out = api.data, []
        feed = self.get_feed()
        if not feed:
            return out

        def regions_with_country(country_code: str) -> list[Region]:
            return [r for r in data.regions if country_code in r.countries]

        for kind, code in feed.locations():
            if kind == "region":
                region = data.regions_by_code.get(code)
                if not region:
                    continue
                out.append(region)
                out.extend(r for r in data.regions if set(r.countries) & set(region.countries))
            elif kind == "country":
                country = data.countries_by_code.get(code)
                if country:
                    out.extend(regions_with_country(country.code))
            elif kind == "subdivision":
                sub = data.subdivisions_by_code.get(code)
                if sub:
                    out.extend(regions_with_country(sub.country))
            elif kind == "city":
                city = data.cities_by_code.get(code)
                if city:
                    out.extend(regions_with_country(city.country))
        return uniq_by(out, lambda r: r.code)

    # ------------------------------------------------------------------ logos
    def get_logos(self) -> list[Logo]:
        if not self.channel:
            return []
        logos = api.data.logos_by_channel.get(self.channel, [])
        if self.feed:
            specific = [l for l in logos if l.feed == self.feed]
            logos = specific or [l for l in logos if not l.feed]
        else:
            logos = [l for l in logos if not l.feed] or list(logos)
        if not logos:
            return []
        in_use = [l for l in logos if l.in_use]
        if in_use:
            logos = in_use
        return order_by(
            logos,
            [lambda l: LOGO_FORMAT_LEVEL.get(l.format, 0) if l.format else 0,
             lambda l: abs(512 - l.width) + abs(512 - l.height)],
            ["desc", "asc"],
        )

    def get_tvg_logo(self) -> str:
        logos = self.get_logos()
        return logos[0].url if logos else ""

    # -------------------------------------------------------------- accessors
    def get_filepath(self) -> str:
        return self.filepath or ""

    def get_filename(self) -> str:
        return os.path.basename(self.get_filepath())

    def get_line(self) -> int:
        return self.line or -1

    def get_vertical_resolution(self) -> int:
        if not self.quality:
            return 0
        m = re.match(r"^(\d+)", self.quality)
        return int(m.group(1)) if m else 0

    def get_labels(self) -> list[str]:
        labels = []
        if self.is_not_247 is True:
            labels.append("Not 24/7")
        if self.is_geo_blocked is True:
            labels.append("Geo-blocked")
        return labels

    def set_guides(self, guides: list[Guide] | None) -> None:
        self.guides = list(guides or [])

    def get_guides(self) -> list[Guide]:
        return self.guides

    # ----------------------------------------------------------------- editing
    def validate(self) -> list[str]:
        errors = []
        if not is_uri(self.url):
            errors.append(f'The stream URL "{self.url}" is invalid')
        return errors

    def normalize_url(self) -> None:
        self.url = normalize_url(self.url)

    def update_tvg_id(self) -> Stream:
        if not self.channel:
            self.tvg_id = ""
        elif self.feed:
            self.tvg_id = f"{self.channel}@{self.feed}"
        else:
            self.tvg_id = self.channel
        return self

    def update_title(self) -> Stream:
        channel = self.get_channel()
        if not channel:
            return self
        feed = self.get_feed()
        self.title = channel.name
        if feed and not feed.is_main:
            self.title += f" {feed.name}"
        return self

    def update_filepath(self) -> Stream:
        if self.filepath:
            return self
        channel = self.get_channel()
        if channel:
            self.filepath = f"{channel.country.lower()}.m3u"
        return self

    def update_with_issue(self, issue: IssueData) -> Stream:
        if issue.is_deleted("stream_id"):
            self.channel = ""
            self.feed = ""
            self.update_tvg_id().update_title().update_filepath()
        elif issue.has("stream_id"):
            channel_id, _, feed_id = (issue.get_string("stream_id") or "").partition("@")
            if channel_id:
                self.channel = channel_id
                channel = self.get_channel()
                main = next((f for f in api.data.feeds_by_channel.get(channel_id, []) if f.is_main), None) if channel else None
                self.feed = feed_id or (main.id if main else None)
                self.update_tvg_id().update_title().update_filepath()

        live247 = issue.get_boolean("live_247")
        geo = issue.get_boolean("geo_blocked")
        if live247 is not None:
            self.is_not_247 = not live247
        if geo is not None:
            self.is_geo_blocked = geo

        def field_value(key: str) -> str | None:
            return "" if issue.is_deleted(key) else issue.get_string(key)

        quality, ua, ref = field_value("quality"), field_value("http_user_agent"), field_value("http_referrer")
        if quality is not None:
            self.quality = quality
        if ua is not None:
            self.user_agent = ua
        if ref is not None:
            self.referrer = ref
        return self

    # ------------------------------------------------------------- rendering
    def get_title(self, raw: bool = False) -> str:
        if raw:
            return self.title
        title = self.channel_name if self.has_unique_name else self.channel_unique_name
        title = title or self.title
        if self.feed_name and not self.has_main_feed:
            title += " " + self.feed_name
        return title

    def get_full_title(self, raw: bool = False) -> str:
        title = self.get_title(raw)
        if self.quality:
            title += f" ({self.quality})"
        labels = self.get_labels()
        if labels:
            title += f" [{';'.join(labels)}]"
        return title

    def to_string(self, public: bool = False, raw: bool = False) -> str:
        out = f'#EXTINF:-1 tvg-id="{self.get_tvg_id()}"'
        if public:
            out += f' tvg-logo="{self.get_tvg_logo()}"'
            if self.referrer:
                out += f' http-referrer="{self.referrer}"'
            if self.user_agent:
                out += f' http-user-agent="{self.user_agent}"'
            out += f' group-title="{self.group_title}"'
        out += f",{self.get_full_title(raw)}"
        if self.referrer:
            out += f"\r\n#EXTVLCOPT:http-referrer={self.referrer}"
        if self.user_agent:
            out += f"\r\n#EXTVLCOPT:http-user-agent={self.user_agent}"
        out += f"\r\n{self.url}"
        return out

    def to_object(self) -> dict[str, Any]:
        feed_id = self.feed
        if not feed_id:
            feed = self.get_feed()
            if feed:
                feed_id = feed.id
        return {
            "channel": self.channel or None,
            "feed": feed_id or None,
            "title": self.title,
            "url": self.url,
            "quality": self.quality or None,
            "labels": self.get_labels(),
            "user_agent": self.user_agent,
            "referrer": self.referrer,
        }


class Playlist:
    """An ordered list of streams that can be rendered as M3U text."""

    def __init__(self, streams: list[Stream], public: bool = False, raw: bool = False) -> None:
        self.streams = list(streams)
        self.public = public
        self.raw = raw

    def get_guide_urls(self) -> list[str]:
        rank = {"GZIP": 2, "XML": 1}
        urls: list[str] = []
        for stream in self.streams:
            for guide in stream.get_guides():
                sources = [s for s in guide.sources if s.format in rank]
                if sources:
                    best = order_by(sources, [lambda s: rank[s.format]], ["desc"])[0]
                    urls.append(best.url)
        return uniq_by(urls, lambda u: u)

    def to_string(self) -> str:
        out = "#EXTM3U"
        guide_urls = self.get_guide_urls()
        if guide_urls:
            out += f' x-tvg-url="{",".join(guide_urls)}"'
        out += "\r\n"
        for stream in self.streams:
            out += stream.to_string(public=self.public, raw=self.raw) + "\r\n"
        return out

    def __len__(self) -> int:
        return len(self.streams)
