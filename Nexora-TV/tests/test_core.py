from zapline import m3u
from zapline.github import parse_issue_body
from zapline.lint import lint_text
from zapline.models import Stream
from zapline.streaminfo import parse_dash_manifest, parse_hls_master
from zapline.tester import looks_like_media
from zapline.utils import has_valid_domain, is_uri, normalize_url, order_by, storage_path


def test_parse_m3u_reads_attrs_options_and_lines():
    text = ('#EXTM3U x-tvg-url="https://e/g.xml"\r\n'
            '#EXTINF:-1 tvg-id="A.us@SD" group-title="News",A (720p)\r\n'
            '#EXTVLCOPT:http-referrer=http://r/\r\n'
            '#EXTVLCOPT:http-user-agent=UA/1=2\r\n'
            'https://x/y.m3u8\r\n')
    parsed = m3u.parse(text)
    assert parsed.header_attrs == {"x-tvg-url": "https://e/g.xml"}
    item = parsed.items[0]
    assert (item.tvg_id, item.name, item.url, item.line) == ("A.us@SD", "A (720p)", "https://x/y.m3u8", 2)
    assert item.referrer == "http://r/" and item.user_agent == "UA/1=2"


def test_parse_name_splits_title_quality_labels():
    assert Stream.parse_name("Foo Bar (1080p) [Geo-blocked;Not 24/7]") == ("Foo Bar", ["Geo-blocked", "Not 24/7"], "1080p")
    assert Stream.parse_name("Plain") == ("Plain", [""], "")
    assert Stream.parse_name("Odd (576i)")[2] == "576i"


def test_uri_checks():
    assert is_uri("https://a.b/c.m3u8") and is_uri("rtmp://a/b") and is_uri("udp://@239.1.1.1:1234")
    assert not is_uri("ftp://a/b") and not is_uri("not a url")
    assert not has_valid_domain("https://iptv-org.github.io/x.m3u8")
    assert has_valid_domain("https://example.com/x.m3u8")


def test_normalize_url():
    assert normalize_url("HTTPS://Example.COM:443/a//b/?utm_source=x&b=2&a=1") == "https://example.com/a/b?a=1&b=2"
    assert normalize_url("http://example.com/") == "http://example.com"
    assert normalize_url("https://e.com/a%20b/c%2Fd") == "https://e.com/a b/c%2Fd".replace(" ", "%20")
    assert normalize_url("https://e.com/p?q=a%26b&a=1") == "https://e.com/p?a=1&q=a%26b"
    assert normalize_url("https://e.com/100%25.m3u8") == "https://e.com/100%25.m3u8"
    assert normalize_url("https://e.com/x?name=a b") == "https://e.com/x?name=a+b"


def test_order_by_is_multi_key_and_stable():
    rows = [("b", 1), ("a", 2), ("a", 1), ("b", 2)]
    assert order_by(rows, [lambda r: r[0], lambda r: r[1]], ["asc", "desc"]) == [("a", 2), ("a", 1), ("b", 2), ("b", 1)]


def test_storage_path_rejects_escape(tmp_path):
    (tmp_path / "streams").mkdir()
    assert storage_path("us.m3u", str(tmp_path / "streams")) == "us.m3u"
    import pytest
    with pytest.raises(ValueError):
        storage_path("../x.m3u", str(tmp_path / "streams"))


def test_parse_issue_body_maps_fields_and_yes_no():
    body = ("### Stream ID\r\n\r\nAlpha.us@SD\r\n\r\n### Stream URL\r\n\r\nhttps://a/b.m3u8\r\n\r\n"
            "### Live 24/7\r\n\r\nNo\r\n\r\n### Quality\r\n\r\n_No response_\r\n\r\n### Whatever\r\n\r\nignored")
    data = parse_issue_body(body)
    assert data.get_string("stream_id") == "Alpha.us@SD"
    assert data.get_boolean("live_247") is False
    assert data.get_string("quality") == ""
    assert not data.has("whatever") and data.missing(["geo_blocked"])


def test_lint_flags_common_mistakes():
    good = '#EXTM3U\r\n#EXTINF:-1 tvg-id="A.us",A (720p)\r\nhttps://x\r\n'
    assert lint_text(good) == []
    bad = '#EXTINF:-1 tvg-id=A.us, A(720p),x\r\n\r\nhttps://x\r\nhttps://y\r\n'
    rules = {p.rule for p in lint_text(bad)}
    assert {"require-header", "attribute-quotes", "no-whitespace-before-title", "space-before-paren",
            "no-extra-comma", "no-empty-lines", "require-info"} <= rules


def test_hls_and_dash_info():
    hls = ("#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=800000,RESOLUTION=640x360\nlow.m3u8\n"
           '#EXT-X-STREAM-INF:BANDWIDTH=2800000,RESOLUTION=1280x720,CODECS="avc1.4d401f"\nhigh.m3u8\n')
    info = parse_hls_master(hls)
    assert (info.width, info.height, info.bandwidth, info.codecs) == (1280, 720, 2800000, "avc1.4d401f")
    mpd = ('<MPD xmlns="urn:mpeg:dash:schema:mpd:2011"><Period><AdaptationSet>'
           '<Representation bandwidth="500000" width="640" height="360"/>'
           '<Representation bandwidth="3000000" width="1920" height="1080"/></AdaptationSet></Period></MPD>')
    assert parse_dash_manifest(mpd).height == 1080
    assert parse_hls_master("#EXTM3U\n#EXTINF:10,\nseg.ts") is None


def test_media_sniffing():
    assert looks_like_media(b"#EXTM3U\n#EXT-X-VERSION:3")
    assert looks_like_media(b"\x47" + b"\0" * 187 + b"\x47" + b"\0" * 10)
    assert looks_like_media(b"\0\0\0\x18ftypmp42")
    assert not looks_like_media(b"<html><body>Not found</body></html>")
