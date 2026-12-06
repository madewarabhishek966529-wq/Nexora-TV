"""Reads internal playlists from a :class:`Storage` into :class:`Stream` objects."""
from __future__ import annotations

from . import m3u
from .models import Stream
from .storage import Storage


class PlaylistParser:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    def parse(self, files: list[str]) -> list[Stream]:
        streams: list[Stream] = []
        for filepath in files:
            if self.storage.exists(filepath):
                streams.extend(self.parse_file(filepath))
        return streams

    def parse_file(self, filepath: str) -> list[Stream]:
        parsed = m3u.parse(self.storage.load(filepath))
        streams = []
        for item in parsed.items:
            stream = Stream.from_playlist_item(item)
            stream.filepath = filepath
            streams.append(stream)
        return streams
