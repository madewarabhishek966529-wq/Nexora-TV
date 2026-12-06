"""Small helpers: URL handling, sorting, grouping, text utilities."""
from __future__ import annotations

import re
from collections.abc import Callable, Hashable, Iterable, Sequence
from typing import Any, TypeVar
from urllib.parse import parse_qsl, unquote, urlsplit, urlunsplit

T = TypeVar("T")

ALLOWED_SCHEMES = ("http", "https", "mms", "mmsh", "rtsp", "rtmp", "srt", "rtp", "udp")
FORBIDDEN_DOMAINS = ("iptv-org.github.io",)
# Characters that decodeURI() refuses to decode because doing so would change the URL.
_RESERVED_ESCAPES = {"%3B", "%2F", "%3F", "%3A", "%40", "%26", "%3D", "%2B", "%24", "%2C", "%23"}
_PLACEHOLDER = "\ue000"


# ----------------------------------------------------------------- URL checks
def is_uri(value: str) -> bool:
    """True if *value* is a URL with one of the supported streaming protocols."""
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return parts.scheme.lower() in ALLOWED_SCHEMES and bool(parts.netloc or parts.path)


def has_valid_domain(value: str) -> bool:
    try:
        host = (urlsplit(value).hostname or "").lower()
    except ValueError:
        return False
    if not host:
        return False
    return not any(host == d or host.endswith("." + d) for d in FORBIDDEN_DOMAINS)


# ------------------------------------------------------------ URL normalising
def _decode_uri(text: str) -> str:
    """Python equivalent of JavaScript's decodeURI (keeps reserved escapes)."""
    def protect(match: re.Match) -> str:
        token = match.group(0).upper()
        return _PLACEHOLDER + token[1:] if token in _RESERVED_ESCAPES else match.group(0)

    protected = re.sub(r"%[0-9A-Fa-f]{2}", protect, text)
    try:
        decoded = unquote(protected, errors="strict")
    except UnicodeDecodeError:
        decoded = protected
    return re.sub(_PLACEHOLDER + r"([0-9A-F]{2})", r"%\1", decoded)


def _sort_query(query: str) -> str:
    """Sort query parameters by name while keeping each one exactly as written."""
    params = [p for p in query.split("&") if p]
    keyed = [(next(iter(parse_qsl(p, keep_blank_values=True)), ("", ""))[0], p) for p in params]
    keyed.sort(key=lambda kv: kv[0])
    return "&".join(p for _, p in keyed)


def normalize_url(url: str) -> str:
    """Normalise a stream URL.

    Lower-cases the host, drops default ports and credentials, removes ``utm_*``
    parameters, empty queries and trailing slashes, sorts query parameters and
    decodes harmless percent-escapes.
    """
    raw = url.strip()
    try:
        parts = urlsplit(raw.replace("%25", _PLACEHOLDER))
        if not parts.scheme or not (parts.netloc or parts.path):
            raise ValueError("not an absolute URL")
        scheme = parts.scheme.lower()

        if scheme in ("http", "https"):
            host = (parts.hostname or "").rstrip(".").lower()
            if ":" in host:  # IPv6 literal
                host = f"[{host}]"
            port = parts.port
            if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
                host = f"{host}:{port}"
            path = re.sub(r"/{2,}", "/", parts.path)
            if path.endswith("/"):
                path = path.rstrip("/")
        else:
            host = parts.netloc
            path = parts.path.rstrip("/") if parts.path != "/" else ""

        query = "&".join(p for p in parts.query.split("&") if p and not re.match(r"(?i)utm_\w+", p))
        query = _sort_query(query)
        fragment = "" if parts.fragment.startswith(":~:") else parts.fragment
        normalized = urlunsplit((scheme, host, path, query, fragment))
    except Exception:
        return re.sub(r"\s", "+", url)

    decoded = _decode_uri(normalized).replace(_PLACEHOLDER, "%25")
    if "?" not in decoded:
        return re.sub(r"\s", "%20", decoded)
    head, tail = decoded.split("?", 1)
    return re.sub(r"\s", "%20", head) + "?" + re.sub(r"\s", "+", tail)


# ------------------------------------------------------------- collections
def uniq_by(items: Iterable[T], key: Callable[[T], Hashable]) -> list[T]:
    seen: set = set()
    out: list[T] = []
    for item in items:
        k = key(item)
        if k in seen:
            continue
        seen.add(k)
        out.append(item)
    return out


def group_by(items: Iterable[T], key: Callable[[T], Hashable]) -> dict[Any, list[T]]:
    groups: dict[Any, list[T]] = {}
    for item in items:
        groups.setdefault(key(item), []).append(item)
    return groups


def order_by(items: Iterable[T], keys: Sequence[Callable[[T], Any]], orders: Sequence[str]) -> list[T]:
    """Stable multi-key sort (like lodash ``orderBy``); ``orders`` holds 'asc'/'desc'."""
    result = list(items)
    for key, order in reversed(list(zip(keys, orders))):
        result.sort(key=lambda x, k=key: _sortable(k(x)), reverse=(order == "desc"))
    return result


def _sortable(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, bool):
        return int(value)
    return value


def truncate(text: str, limit: int = 100) -> str:
    if not text or len(text) < limit:
        return text
    return text[: limit - 3] + "..."


def storage_path(filepath: str, root_dir: str) -> str:
    """Return *filepath* relative to *root_dir* (posix style), refusing path escapes."""
    import os

    root = os.path.abspath(root_dir)
    from_cwd = os.path.abspath(filepath)
    inside = lambda t: os.path.commonpath([root, t]) == root and t != root
    target = from_cwd if inside(from_cwd) else os.path.abspath(os.path.join(root, filepath))
    if not inside(target):
        raise ValueError(f'Filepath "{filepath}" is outside the storage directory')
    return os.path.relpath(target, root).replace(os.sep, "/")
