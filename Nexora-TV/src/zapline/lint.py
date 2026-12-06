"""Syntax linter for internal playlists (a self-contained replacement for m3u-linter)."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class LintProblem:
    line: int
    rule: str
    message: str


def lint_text(content: str) -> list[LintProblem]:
    problems: list[LintProblem] = []
    add = lambda n, rule, msg: problems.append(LintProblem(n, rule, msg))
    lines = content.replace("\r\n", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()  # a single trailing newline is fine

    if not lines or not lines[0].startswith("#EXTM3U"):
        add(1, "require-header", "File must start with #EXTM3U")

    pending: int | None = None  # line number of an #EXTINF still waiting for its URL
    for number, line in enumerate(lines, start=1):
        if line.strip() == "":
            add(number, "no-empty-lines", "Empty line")
            continue
        if line.startswith("#EXTINF:"):
            if pending is not None:
                add(pending, "require-link", "#EXTINF is not followed by a stream URL")
            pending = number
            attrs_removed = re.sub(r'[\w\-]+="[^"]*"', "", line)
            if re.search(r"[\w\-]+=(?!\")", attrs_removed.split(",", 1)[0]):
                add(number, "attribute-quotes", "Attribute values must be wrapped in double quotes")
            if "," not in attrs_removed:
                add(number, "require-title", "Missing title after the comma")
                continue
            before, _, title = attrs_removed.partition(",")
            if title.strip() == "":
                add(number, "require-title", "Title is empty")
            if title.startswith((" ", "\t")):
                add(number, "no-whitespace-before-title", "Whitespace before the title")
            if "," in title:
                add(number, "no-extra-comma", "The title contains an extra comma")
            if "  " in before.strip():
                add(number, "no-multi-spaces", "Multiple consecutive spaces")
            if re.search(r"\S\(", title):
                add(number, "space-before-paren", "Missing space before '('")
        elif line.startswith("#"):
            continue
        else:
            if pending is None:
                add(number, "require-info", "Stream URL without a preceding #EXTINF")
            pending = None
    if pending is not None:
        add(pending, "require-link", "#EXTINF is not followed by a stream URL")
    return problems
