"""Detect a stream's best resolution by reading its HLS or DASH manifest."""
from __future__ import annotations

import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass


@dataclass
class StreamInfo:
    width: int
    height: int
    bandwidth: int
    frame_rate: float | None = None
    codecs: str | None = None


def parse_hls_master(text: str) -> StreamInfo | None:
    """Return the highest-bandwidth variant that declares a RESOLUTION."""
    best: StreamInfo | None = None
    for line in text.replace("\r", "").split("\n"):
        if not line.startswith("#EXT-X-STREAM-INF:"):
            continue
        attrs = dict(re.findall(r'([A-Z0-9\-]+)=("[^"]*"|[^,]*)', line.split(":", 1)[1]))
        res = re.match(r"(\d+)x(\d+)", attrs.get("RESOLUTION", ""))
        if not res:
            continue
        info = StreamInfo(
            width=int(res.group(1)),
            height=int(res.group(2)),
            bandwidth=int(attrs.get("BANDWIDTH", "0") or 0),
            frame_rate=float(attrs["FRAME-RATE"]) if attrs.get("FRAME-RATE") else None,
            codecs=attrs.get("CODECS", "").strip('"') or None,
        )
        if best is None or info.bandwidth > best.bandwidth:
            best = info
    return best


def parse_dash_manifest(text: str) -> StreamInfo | None:
    """Return the highest-bandwidth video Representation of an MPD manifest."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None
    best: StreamInfo | None = None
    for rep in root.iter():
        if not rep.tag.endswith("Representation"):
            continue
        if not rep.get("height") or not rep.get("width"):
            continue
        info = StreamInfo(
            width=int(rep.get("width")),
            height=int(rep.get("height")),
            bandwidth=int(rep.get("bandwidth", "0") or 0),
            codecs=rep.get("codecs"),
        )
        if best is None or info.bandwidth > best.bandwidth:
            best = info
    return best


def parse_stream_info(url: str, text: str) -> StreamInfo | None:
    if ".m3u8" in url:
        return parse_hls_master(text)
    if ".mpd" in url:
        return parse_dash_manifest(text)
    return None


def get_stream_info(url: str, user_agent: str | None = None, referrer: str | None = None,
                    timeout_ms: int = 1000, proxy: str | None = None) -> StreamInfo | None:
    """Fetch a manifest and parse it; any network failure yields ``None``."""
    if ".m3u8" not in url and ".mpd" not in url:
        return None
    try:
        headers = {"User-Agent": user_agent or "Mozilla/5.0"}
        if referrer:
            headers["Referer"] = referrer
        opener = urllib.request.build_opener()
        if proxy:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
        with opener.open(urllib.request.Request(url, headers=headers), timeout=timeout_ms / 1000) as resp:
            text = resp.read(2_000_000).decode("utf8", errors="replace")
    except Exception:  # noqa: BLE001
        return None
    return parse_stream_info(url, text)
