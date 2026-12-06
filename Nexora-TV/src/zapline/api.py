"""Loads the channel database and exposes it through lookup tables."""
from __future__ import annotations

import json
import os
import shutil
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from . import constants
from .records import (
    BlocklistRecord,
    Category,
    Channel,
    City,
    Country,
    Feed,
    Guide,
    Language,
    Logo,
    Region,
    Subdivision,
    parse_records,
)
from .utils import group_by


@dataclass
class Data:
    categories: list[Category] = field(default_factory=list)
    countries: list[Country] = field(default_factory=list)
    subdivisions: list[Subdivision] = field(default_factory=list)
    cities: list[City] = field(default_factory=list)
    regions: list[Region] = field(default_factory=list)
    languages: list[Language] = field(default_factory=list)
    channels: list[Channel] = field(default_factory=list)
    feeds: list[Feed] = field(default_factory=list)
    logos: list[Logo] = field(default_factory=list)
    blocklist: list[BlocklistRecord] = field(default_factory=list)
    guides: list[Guide] = field(default_factory=list)

    categories_by_id: dict[str, Category] = field(default_factory=dict)
    countries_by_code: dict[str, Country] = field(default_factory=dict)
    subdivisions_by_code: dict[str, Subdivision] = field(default_factory=dict)
    cities_by_code: dict[str, City] = field(default_factory=dict)
    regions_by_code: dict[str, Region] = field(default_factory=dict)
    languages_by_code: dict[str, Language] = field(default_factory=dict)
    channels_by_id: dict[str, Channel] = field(default_factory=dict)
    feeds_by_stream_id: dict[str, Feed] = field(default_factory=dict)
    feeds_by_channel: dict[str, list[Feed]] = field(default_factory=dict)
    blocklist_by_channel: dict[str, list[BlocklistRecord]] = field(default_factory=dict)
    guides_by_stream_id: dict[str, list[Guide]] = field(default_factory=dict)
    logos_by_channel: dict[str, list[Logo]] = field(default_factory=dict)

    def index(self) -> Data:
        self.categories_by_id = {c.id: c for c in self.categories}
        self.countries_by_code = {c.code: c for c in self.countries}
        self.subdivisions_by_code = {s.code: s for s in self.subdivisions}
        self.cities_by_code = {c.code: c for c in self.cities}
        self.regions_by_code = {r.code: r for r in self.regions}
        self.languages_by_code = {l.code: l for l in self.languages}
        self.channels_by_id = {c.id: c for c in self.channels}
        self.feeds_by_stream_id = {f.get_stream_id(): f for f in self.feeds}
        self.feeds_by_channel = group_by(self.feeds, lambda f: f.channel)
        self.blocklist_by_channel = group_by(self.blocklist, lambda b: b.channel)
        self.guides_by_stream_id = group_by(
            [g for g in self.guides if g.sources], lambda g: g.get_stream_id()
        )
        self.logos_by_channel = group_by(self.logos, lambda l: l.channel)
        return self


# Global database used by the models, exactly like a module-level singleton.
data = Data()


def _read(data_dir: str, name: str) -> list[dict]:
    path = os.path.join(data_dir, f"{name}.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf8") as fh:
        return json.load(fh)


def load_data(data_dir: str | None = None) -> Data:
    """Load every JSON file from *data_dir* into the global :data:`data` object."""
    data_dir = data_dir or constants.DATA_DIR
    loaded = {
        "categories": parse_records(Category, _read(data_dir, "categories")),
        "countries": parse_records(Country, _read(data_dir, "countries")),
        "subdivisions": parse_records(Subdivision, _read(data_dir, "subdivisions")),
        "cities": parse_records(City, _read(data_dir, "cities")),
        "regions": parse_records(Region, _read(data_dir, "regions")),
        "languages": parse_records(Language, _read(data_dir, "languages")),
        "channels": parse_records(Channel, _read(data_dir, "channels")),
        "feeds": parse_records(Feed, _read(data_dir, "feeds")),
        "logos": parse_records(Logo, _read(data_dir, "logos")),
        "blocklist": parse_records(BlocklistRecord, _read(data_dir, "blocklist")),
        "guides": parse_records(Guide, _read(data_dir, "guides")),
    }
    for key, value in loaded.items():
        setattr(data, key, value)
    return data.index()


def _fmt_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def download_data(data_dir: str | None = None, base_url: str | None = None) -> None:
    """Download every database file in parallel, printing one line per file."""
    data_dir = data_dir or constants.DATA_DIR
    base_url = (base_url or constants.API_BASE_URL).rstrip("/")
    os.makedirs(data_dir, exist_ok=True)

    def fetch(name: str) -> tuple[str, str]:
        url = f"{base_url}/{name}.json"
        target = os.path.join(data_dir, f"{name}.json")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "zapline"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(target + ".part", "wb") as out:
                shutil.copyfileobj(resp, out)
            os.replace(target + ".part", target)
            return name, f"ok    {_fmt_bytes(os.path.getsize(target))}"
        except Exception as exc:  # noqa: BLE001
            return name, f"FAILED ({exc})"

    with ThreadPoolExecutor(max_workers=6) as pool:
        for name, status in pool.map(fetch, constants.DATA_FILES):
            print(f"{(name + '.json').ljust(20)} {status}", file=sys.stderr)
