"""Command line entry point: ``zapline <group> <command> [options]``."""
from __future__ import annotations

import argparse
import os
import sys

from . import __version__, commands


def build_parser() -> argparse.ArgumentParser:
    cpu = os.cpu_count() or 4
    parser = argparse.ArgumentParser(prog="zapline", description="Curate, validate and publish IPTV playlists.")
    parser.add_argument("--version", action="version", version=f"zapline {__version__}")
    groups = parser.add_subparsers(dest="group", required=True)

    def concurrency(p: argparse.ArgumentParser, timeout: int) -> None:
        p.add_argument("-p", "--parallel", type=int, default=cpu, help="streams to process concurrently")
        p.add_argument("-x", "--proxy", help="use the specified proxy")
        p.add_argument("-t", "--timeout", type=int, default=timeout, help="request timeout in milliseconds")

    api = groups.add_parser("api", help="channel database").add_subparsers(dest="command", required=True)
    api.add_parser("load", help="download the latest channel database")

    pl = groups.add_parser("playlist", help="internal and public playlists").add_subparsers(dest="command", required=True)
    p = pl.add_parser("format", help="normalise, deduplicate and sort internal playlists")
    p.add_argument("files", nargs="*"); concurrency(p, 1000)
    p = pl.add_parser("validate", help="check IDs and links in internal playlists")
    p.add_argument("files", nargs="*"); p.add_argument("--log-level", choices=["error", "warning"])
    p = pl.add_parser("lint", help="check playlist syntax"); p.add_argument("files", nargs="*")
    p = pl.add_parser("test", help="check that every link works")
    p.add_argument("files", nargs="*"); concurrency(p, 30000)
    p.add_argument("--fix", action="store_true", help="remove broken links from the files")
    pl.add_parser("generate", help="build all public playlists")
    pl.add_parser("export", help="write .api/streams.json")
    pl.add_parser("update", help="apply approved GitHub issues to the playlists")

    rd = groups.add_parser("readme", help="documentation").add_subparsers(dest="command", required=True)
    rd.add_parser("update", help="regenerate PLAYLISTS.md")

    iss = groups.add_parser("issue", help="issue bot").add_subparsers(dest="command", required=True)
    p = iss.add_parser("validate", help="validate a request issue")
    p.add_argument("--body", required=True); p.add_argument("--labels", default="")

    dis = groups.add_parser("discussion", help="discussion bot").add_subparsers(dest="command", required=True)
    p = dis.add_parser("validate", help="validate a channel search discussion")
    p.add_argument("--number", type=int, required=True); p.add_argument("--body", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    key = (args.group, args.command)
    try:
        if key == ("api", "load"):
            return commands.api_load()
        if key == ("playlist", "format"):
            return commands.playlist_format(args.files, args.parallel, args.proxy, args.timeout)
        if key == ("playlist", "validate"):
            return commands.playlist_validate(args.files, args.log_level)
        if key == ("playlist", "lint"):
            return commands.playlist_lint(args.files)
        if key == ("playlist", "test"):
            return commands.playlist_test(args.files, args.parallel, args.proxy, args.timeout, args.fix)
        if key == ("playlist", "generate"):
            return commands.playlist_generate()
        if key == ("playlist", "export"):
            return commands.playlist_export()
        if key == ("playlist", "update"):
            return commands.playlist_update()
        if key == ("readme", "update"):
            return commands.readme_update()
        if key == ("issue", "validate"):
            return commands.issue_validate(args.body, args.labels)
        if key == ("discussion", "validate"):
            return commands.discussion_validate(args.number, args.body)
    except KeyboardInterrupt:
        return 130
    return 2


if __name__ == "__main__":
    sys.exit(main())
