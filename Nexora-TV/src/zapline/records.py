"""Typed records for the channel database (iptv-org/api compatible JSON)."""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any, TypeVar

R = TypeVar("R")


def _build(cls: type[R], raw: dict[str, Any]) -> R:
    names = {f.name for f in fields(cls)}  # type: ignore[arg-type]
    return cls(**{k: v for k, v in raw.items() if k in names})  # type: ignore[call-arg]


@dataclass
class Category:
    id: str
    name: str


@dataclass
class Language:
    code: str
    name: str


@dataclass
class Country:
    code: str
    name: str
    flag: str = ""
    languages: list[str] = field(default_factory=list)


@dataclass
class Subdivision:
    code: str
    country: str
    name: str
    parent: str | None = None


@dataclass
class City:
    code: str
    name: str
    country: str
    subdivision: str | None = None


@dataclass
class Region:
    code: str
    name: str
    countries: list[str] = field(default_factory=list)


@dataclass
class BlocklistRecord:
    channel: str
    reason: str
    ref: str = ""


@dataclass
class GuideSource:
    url: str
    format: str = "XML"


@dataclass
class Guide:
    channel: str | None = None
    feed: str | None = None
    sources: list[GuideSource] = field(default_factory=list)

    def get_stream_id(self) -> str:
        if self.channel and self.feed:
            return f"{self.channel}@{self.feed}"
        return self.channel or ""

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> Guide:
        sources = [_build(GuideSource, s) for s in raw.get("sources") or []]
        return cls(channel=raw.get("channel"), feed=raw.get("feed"), sources=sources)


@dataclass
class Logo:
    channel: str
    url: str
    feed: str | None = None
    width: int = 0
    height: int = 0
    format: str | None = None
    in_use: bool = False
    tags: list[str] = field(default_factory=list)


@dataclass
class Channel:
    id: str
    name: str
    country: str = ""
    categories: list[str] = field(default_factory=list)
    is_nsfw: bool = False
    alt_names: list[str] = field(default_factory=list)
    network: str | None = None
    owners: list[str] = field(default_factory=list)
    launched: str | None = None
    closed: str | None = None
    replaced_by: str | None = None
    website: str | None = None


@dataclass
class Feed:
    channel: str
    id: str
    name: str = ""
    is_main: bool = False
    broadcast_area: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    timezones: list[str] = field(default_factory=list)
    alt_names: list[str] = field(default_factory=list)
    format: str | None = None

    def get_stream_id(self) -> str:
        return f"{self.channel}@{self.id}"

    def locations(self) -> list[tuple[str, str]]:
        """Broadcast area as ``(type, code)`` pairs: country / subdivision / city / region."""
        kinds = {"c": "country", "s": "subdivision", "ct": "city", "r": "region"}
        out = []
        for entry in self.broadcast_area:
            prefix, _, code = entry.partition("/")
            if prefix in kinds and code:
                out.append((kinds[prefix], code))
        return out


def parse_records(cls: type[R], rows: list[dict[str, Any]]) -> list[R]:
    if cls is Guide:
        return [Guide.from_dict(r) for r in rows]  # type: ignore[return-value]
    return [_build(cls, r) for r in rows]
