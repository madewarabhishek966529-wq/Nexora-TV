"""A small, forgiving M3U / EXTINF parser."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_ATTR = re.compile(r'\s*([\w\-]+)="([^"]*)"')


@dataclass
class PlaylistItem:
    name: str = ""
    url: str = ""
    tvg_id: str = ""
    tvg_logo: str = ""
    group_title: str = ""
    referrer: str | None = None
    user_agent: str | None = None
    line: int = -1
    attrs: dict[str, str] = field(default_factory=dict)


@dataclass
class ParsedPlaylist:
    header_attrs: dict[str, str]
    items: list[PlaylistItem]


def _parse_attrs(text: str) -> tuple[dict[str, str], str]:
    """Consume ``key="value"`` pairs from *text*; return them and the remainder."""
    attrs: dict[str, str] = {}
    pos = 0
    while True:
        m = _ATTR.match(text, pos)
        if not m:
            break
        attrs[m.group(1)] = m.group(2)
        pos = m.end()
    return attrs, text[pos:]


def parse(content: str) -> ParsedPlaylist:
    """Parse M3U text. ``PlaylistItem.line`` is the 1-based line of the ``#EXTINF`` tag."""
    lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    header: dict[str, str] = {}
    items: list[PlaylistItem] = []
    current: PlaylistItem | None = None

    for index, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXTM3U"):
            header, _ = _parse_attrs(line[len("#EXTM3U"):])
        elif line.startswith("#EXTINF:"):
            body = line[len("#EXTINF:"):]
            m = re.match(r"\s*(-?\d+(?:\.\d+)?)", body)
            rest = body[m.end():] if m else body
            attrs, remainder = _parse_attrs(rest)
            remainder = remainder.lstrip()
            name = remainder[1:] if remainder.startswith(",") else remainder.split(",", 1)[-1] if "," in remainder else ""
            current = PlaylistItem(
                name=name.strip(),
                tvg_id=attrs.get("tvg-id", ""),
                tvg_logo=attrs.get("tvg-logo", ""),
                group_title=attrs.get("group-title", ""),
                referrer=attrs.get("http-referrer"),
                user_agent=attrs.get("http-user-agent"),
                line=index + 1,
                attrs=attrs,
            )
        elif line.startswith("#EXTVLCOPT:") and current is not None:
            key, _, value = line[len("#EXTVLCOPT:"):].partition("=")
            if key == "http-referrer":
                current.referrer = value
            elif key == "http-user-agent":
                current.user_agent = value
        elif line.startswith("#"):
            continue
        elif current is not None:
            current.url = line
            items.append(current)
            current = None
    return ParsedPlaylist(header_attrs=header, items=items)
