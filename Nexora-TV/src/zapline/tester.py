"""Checks whether a stream URL is alive and actually carries media."""
from __future__ import annotations

import errno
import re
import socket
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass

from .models import Stream

MAX_BYTES = 2_000_000

# Status codes that count as hard errors (a dead link) rather than warnings.
ERROR_STATUS_CODES = {
    "ECONNREFUSED", "ENOTFOUND", "ENETUNREACH", "EPROTO",
    "HTTP_404_", "HTTP_404_NOT_FOUND", "HTTP_404_UNKNOWN_ERROR", "HTTP_410_GONE",
}


@dataclass
class TestResult:
    ok: bool
    code: str

    __test__ = False  # keep pytest from collecting this class


def looks_like_media(data: bytes) -> bool:
    """Cheap container sniffing: playlists, MPEG-TS, MP4, FLV, Matroska, Ogg, ASF."""
    head = data.lstrip(b"\xef\xbb\xbf \r\n\t")[:2048]
    if head.startswith(b"#EXTM3U") or head.lstrip().startswith(b"<MPD") or b"<MPD" in head[:512]:
        return True
    if len(data) >= 189 and data[0] == 0x47 and data[188] == 0x47:
        return True
    if data[4:8] in (b"ftyp", b"moov", b"styp", b"moof"):
        return True
    return data[:3] == b"FLV" or data[:4] in (b"\x1aE\xdf\xa3", b"OggS", b"RIFF") or data[:2] == b"\x30\x26"


def error_code(exc: BaseException) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        text = re.sub(r"\s+", "_", (exc.reason or "UNKNOWN_ERROR").upper() if isinstance(exc.reason, str) else "UNKNOWN_ERROR", count=1)
        return f"HTTP_{exc.code}_{text}"
    if isinstance(exc, urllib.error.URLError) and exc.reason is not None and not isinstance(exc.reason, str):
        return error_code(exc.reason)
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "TIMEOUT"
    if isinstance(exc, socket.gaierror):
        return "ENOTFOUND"
    if isinstance(exc, ConnectionRefusedError):
        return "ECONNREFUSED"
    if isinstance(exc, ssl.SSLError):
        return "EPROTO"
    if isinstance(exc, ConnectionResetError):
        return "ECONNRESET"
    if isinstance(exc, OSError) and exc.errno == errno.ENETUNREACH:
        return "ENETUNREACH"
    return "UNKNOWN_ERROR"


class StreamTester:
    def __init__(self, timeout_ms: int = 30000, proxy: str | None = None) -> None:
        self.timeout = timeout_ms / 1000
        handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
        self.opener = urllib.request.build_opener(*handlers)

    def test(self, stream: Stream) -> TestResult:
        headers = {"User-Agent": stream.user_agent or "Mozilla/5.0"}
        if stream.referrer:
            headers["Referer"] = stream.referrer
        try:
            req = urllib.request.Request(stream.url, headers=headers)
            with self.opener.open(req, timeout=self.timeout) as resp:
                body = resp.read(MAX_BYTES)
        except Exception as exc:  # noqa: BLE001
            return TestResult(False, error_code(exc))
        return TestResult(True, "OK") if looks_like_media(body) else TestResult(False, "NO_VIDEO")
