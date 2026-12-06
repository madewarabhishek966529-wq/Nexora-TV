"""Builds the markdown fragments that are stitched into PLAYLISTS.md."""
from __future__ import annotations

import json
import os

from . import api, constants
from .constants import EOL, PUBLIC_BASE_URL
from .storage import Storage


def read_log(logs_dir: str | None = None) -> list[dict]:
    path = os.path.join(logs_dir or constants.LOGS_DIR, "generators.log")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf8") as fh:
        return [json.loads(line) for line in fh.read().split("\n") if line.strip()]


def html_table(columns: list[tuple[str, dict]], rows: list[list[str]]) -> str:
    out = "<table>" + EOL + "  <thead>" + EOL + "    <tr>"
    out += "".join(f'<th align="left">{name}</th>' for name, _ in columns)
    out += "</tr>" + EOL + "  </thead>" + EOL + "  <tbody>" + EOL
    for row in rows:
        out += "    <tr>"
        for (_, opts), cell in zip(columns, row):
            align = f' align="{opts["align"]}"' if opts.get("align") else ""
            nowrap = " nowrap" if opts.get("nowrap") else ""
            out += f"<td{align}{nowrap}>{cell}</td>"
        out += "</tr>" + EOL
    return out + "  </tbody>" + EOL + "</table>"


def _link(filepath: str) -> str:
    return f"<code>{PUBLIC_BASE_URL}/{filepath}</code>"


def _count_table(log: list[dict], kind: str, label: str, names: dict[str, str]) -> str:
    items = []
    for entry in log:
        if entry["type"] != kind:
            continue
        stem = os.path.splitext(os.path.basename(entry["filepath"]))[0]
        if "undefined" in entry["filepath"]:
            items.append(("ZZ", "Undefined", entry))
        elif stem in names:
            items.append((names[stem], names[stem], entry))
    items.sort(key=lambda i: i[0])
    rows = [[name, str(e["count"]), _link(e["filepath"])] for _, name, e in items]
    columns = [(label, {}), ("Channels", {"align": "right"}), ("Playlist", {"nowrap": True})]
    return html_table(columns, rows)


def categories_table(log: list[dict]) -> str:
    return _count_table(log, "category", "Category", {c.id: c.name for c in api.data.categories})


def languages_table(log: list[dict]) -> str:
    return _count_table(log, "language", "Language", {l.code: l.name for l in api.data.languages})


def regions_list(log: list[dict]) -> str:
    counts = {e["filepath"] for e in log if e["type"] == "region"}
    regions = [r for r in api.data.regions if f"regions/{r.code.lower()}.m3u" in counts]
    regions.sort(key=lambda r: r.name)
    return EOL.join(f"- {r.name} <code>{PUBLIC_BASE_URL}/regions/{r.code.lower()}.m3u</code>" for r in regions)


def countries_list(log: list[dict]) -> str:
    by_path = {e["filepath"]: e for e in log}
    has = lambda p: p in by_path
    lines: list[tuple[str, str]] = []

    def entry(indent: int, name: str, filepath: str) -> str:
        return f"{'  ' * indent}- {name} <code>{PUBLIC_BASE_URL}/{filepath}</code>"

    for country in api.data.countries:
        cpath = f"countries/{country.code.lower()}.m3u"
        block: list[str] = []
        subs = [s for s in api.data.subdivisions if s.country == country.code]
        cities = [c for c in api.data.cities if c.country == country.code]
        if subs:
            for sub in sorted(subs, key=lambda s: s.name):
                spath = f"subdivisions/{sub.code.lower()}.m3u"
                sub_cities = [c for c in sorted(cities, key=lambda c: c.name)
                              if c.subdivision == sub.code and has(f"cities/{c.code.lower()}.m3u")]
                if has(spath) or sub_cities:
                    block.append(entry(1, sub.name, spath))
                    block += [entry(2, c.name, f"cities/{c.code.lower()}.m3u") for c in sub_cities]
        else:
            block += [entry(1, c.name, f"cities/{c.code.lower()}.m3u")
                      for c in sorted(cities, key=lambda c: c.name) if has(f"cities/{c.code.lower()}.m3u")]
        if has(cpath) or block:
            lines.append((country.name, EOL.join([entry(0, f"{country.flag} {country.name}", cpath)] + block)))
    if has("countries/int.m3u"):
        lines.append(("ZZ", entry(0, "🌐 International", "countries/int.m3u")))
    if has("countries/undefined.m3u"):
        lines.append(("ZZZ", entry(0, "Undefined", "countries/undefined.m3u")))
    lines.sort(key=lambda l: l[0])
    return EOL.join(text for _, text in lines)


def create_all(logs_dir: str | None = None, readme_dir: str | None = None) -> None:
    log = read_log(logs_dir)
    storage = Storage(readme_dir or constants.README_DIR)
    storage.save("_categories.md", categories_table(log))
    storage.save("_languages.md", languages_table(log))
    storage.save("_countries.md", countries_list(log))
    storage.save("_regions.md", regions_list(log))


def compile_markdown(template: str, build: str, base_dir: str = ".") -> None:
    """Expand ``#include "path"`` lines in *template* and write the result to *build*."""
    import re

    def expand(text: str) -> str:
        def repl(match: re.Match) -> str:
            try:
                with open(os.path.join(base_dir, match.group(1)), encoding="utf8", newline="") as fh:
                    return expand(fh.read())
            except OSError as exc:
                print(f"Warning: Could not include file {match.group(1)}: {exc}")
                return match.group(0)

        return re.sub(r'#include\s+"([^"]+)"', repl, text)

    with open(os.path.join(base_dir, template), encoding="utf8", newline="") as fh:
        content = expand(fh.read())
    with open(os.path.join(base_dir, build), "w", encoding="utf8", newline="") as fh:
        fh.write(content)
