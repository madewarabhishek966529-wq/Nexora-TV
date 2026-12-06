import json

from conftest import read
from zapline import api, commands
from zapline.generators import prepare_streams
from zapline.models import Playlist
from zapline.parser import PlaylistParser
from zapline.storage import Storage


def load(project):
    storage = Storage(str(project / "streams"))
    streams = PlaylistParser(storage).parse(storage.list("**/*.m3u"))
    for s in streams:
        s.set_guides(api.data.guides_by_stream_id.get(s.get_id()))
    return streams


def test_stream_lookups(db, project):
    streams = load(project)
    by_url = {s.url: s for s in streams}
    alpha = by_url["https://a.example/hd.m3u8"]
    assert alpha.get_id() == "AlphaNews.us@SD" and alpha.has_channel() and alpha.has_feed()
    assert [c.name for c in alpha.get_categories()] == ["News"]
    assert [c.code for c in alpha.get_broadcast_countries()] == ["US"]
    la = by_url["https://a.example/la.m3u8"]
    assert [c.code for c in la.get_broadcast_cities()] == ["USLAX"]
    assert [s.code for s in la.get_broadcast_subdivisions()] == ["US-CA"]
    assert [c.code for c in la.get_broadcast_countries()] == ["US"]
    assert alpha.get_tvg_logo() == "https://img.example/alpha.png"  # PNG beats SVG at equal "in use"
    unknown = by_url["https://nope.example/x.m3u8"]
    assert not unknown.has_channel() and unknown.referrer == "http://ref.example/"


def test_missing_feed_resolves_to_main_feed(db):
    from zapline.models import Stream

    stream = Stream(channel="AlphaNews.us", title="x", url="https://x")
    assert stream.get_feed().id == "SD"


def test_prepare_streams_dedupes_and_names(db, project):
    streams = prepare_streams(load(project))
    ids = [s.get_id() for s in streams]
    assert len(ids) == len(set(ids))
    best = next(s for s in streams if s.get_id() == "AlphaNews.us@SD")
    assert best.quality == "720p"  # not the geo-blocked 360p link
    beta_us = next(s for s in streams if s.channel == "BetaMovies.us")
    assert not beta_us.has_unique_name  # same name exists in two countries
    assert beta_us.get_title() == "Beta Movies (United States)"
    assert next(s for s in streams if s.channel == "AlphaNews.us").has_unique_name


def test_generate_writes_expected_files(project):
    commands.playlist_generate()
    dist = project / "dist"
    index = read(dist / "index.m3u")
    assert index.startswith('#EXTM3U x-tvg-url="https://epg.example/a.xml.gz"\r\n')  # GZIP preferred
    assert "Spicy" not in index and "Blocked" in index  # NSFW removed; blocklist is validate's job
    assert 'group-title="News"' in index and "Alpha News (720p)" in index
    assert (dist / "categories" / "news.m3u").exists() and (dist / "categories" / "undefined.m3u").exists()
    assert (dist / "countries" / "us.m3u").exists() and (dist / "countries" / "int.m3u").exists()
    assert (dist / "cities" / "uslax.m3u").exists() and (dist / "subdivisions" / "us-ca.m3u").exists()
    assert (dist / "regions" / "nam.m3u").exists() and (dist / "languages" / "eng.m3u").exists()
    assert (dist / "raw" / "us.m3u").exists() and (dist / "sources" / "us.m3u").exists()
    int_playlist = read(dist / "countries" / "int.m3u")
    assert "Beta Movies" in int_playlist  # two countries in the broadcast area
    log = [json.loads(l) for l in read(project / "logs" / "generators.log").split("\n") if l]
    assert {"type": "city", "filepath": "cities/uslax.m3u", "count": 1} in log
    cat_index = read(dist / "index.category.m3u")
    assert cat_index.index('group-title="Movies"') < cat_index.index('group-title="News"')


def test_readme_update_builds_playlists_md(project):
    commands.playlist_generate()
    (project / "readme").mkdir(exist_ok=True)
    (project / "readme" / "template.md").write_text('## Playlists\n#include "./readme/_categories.md"\n', encoding="utf8")
    assert commands.readme_update() == 0
    text = read(project / "PLAYLISTS.md")
    assert "<th align=\"left\">Category</th>" in text and "categories/news.m3u" in text
    assert "🇺🇸 United States" in read(project / "readme" / "_countries.md")


def test_validate_reports_blocklist_duplicates_and_unknown(project, capsys):
    (project / "streams" / "gb.m3u").write_text(
        '#EXTM3U\r\n#EXTINF:-1 tvg-id="BetaMovies.gb@SD",Beta\r\nhttps://a.example/hd.m3u8\r\n', encoding="utf8")
    code = commands.playlist_validate([], None)
    out = capsys.readouterr().out
    assert code == 1
    assert "is already in the" in out                     # duplicate URL across files
    assert "claims of copyright holders" in out           # blocklist
    assert "is not in the database" in out                # Nope.us


def test_format_normalizes_dedupes_and_sorts(project, monkeypatch):
    monkeypatch.setattr(commands, "get_stream_info", lambda *a, **k: None)
    commands.playlist_format([], 2, None, 1000)
    text = read(project / "streams" / "gb.m3u")
    assert "https://g.example/in.m3u8?a=1&b=2" in text    # utm removed, params sorted
    us = read(project / "streams" / "us.m3u")
    assert us.count("\r\nhttps://") == 7
    # the unknown channel loses its ID; known ones keep it
    assert '#EXTINF:-1 tvg-id="",Unknown' in us
    # "Alpha News" links are ordered: unflagged 720p before the geo-blocked 360p
    assert us.index("Alpha News (720p)") < us.index("[Geo-blocked]")


def test_export_writes_sorted_json(project):
    commands.playlist_export()
    rows = json.loads(read(project / "api" / "streams.json"))
    assert rows[0]["channel"] is None or rows[0]["channel"]
    assert [r["channel"] for r in rows if r["channel"]][:2] == ["AlphaNews.us", "AlphaNews.us"]
    assert set(rows[0]) == {"channel", "feed", "title", "url", "quality", "labels", "user_agent", "referrer"}


def test_issue_validate_and_update_flow(project, monkeypatch, capsys):
    from zapline.github import Issue, parse_issue_body

    body = "### Stream ID\r\n\r\nGamma.in@SD\r\n\r\n### Stream URL\r\n\r\nhttps://new.example/g.m3u8\r\n\r\n### Quality\r\n\r\n720p\r\n"
    assert commands.issue_validate(body, "streams:add") == 0

    bad = "### Stream ID\r\n\r\nBlocked.us@SD\r\n\r\n### Stream URL\r\n\r\nhttps://iptv-org.github.io/x.m3u8\r\n"
    assert commands.issue_validate(bad, "streams:add") == 1
    errors = read(project / "logs" / "errors.txt")
    assert "blocklist" in errors and "is invalid" in errors

    issues = [
        Issue(1, ["streams:add", "approved"], parse_issue_body(body)),
        Issue(2, ["streams:remove", "approved"], parse_issue_body("### Stream URL\r\n\r\nhttps://a.example/low.m3u8\r\n")),
        Issue(3, ["streams:edit", "approved"], parse_issue_body(
            "### Stream URL\r\n\r\nhttps://b.example/us.m3u8\r\n\r\n### Quality\r\n\r\n1080p\r\n\r\n### Geo-blocked\r\n\r\nYes\r\n")),
        Issue(4, ["streams:add"], parse_issue_body(body)),  # not approved: ignored
    ]
    monkeypatch.setattr(commands, "load_issues", lambda: issues)
    monkeypatch.setattr(commands, "get_stream_info", lambda *a, **k: None)
    commands.playlist_update()
    us = read(project / "streams" / "us.m3u")
    new = read(project / "streams" / "in.m3u")   # new streams go to <country>.m3u
    assert "https://new.example/g.m3u8" in new and "Gamma (720p)" in new
    assert "https://a.example/low.m3u8" not in us
    assert "Beta Movies (1080p) [Geo-blocked]" in us
    log = read(project / "logs" / "playlist_update.log")
    assert log == "closes #1, closes #2, closes #3"


def test_discussion_validate_statuses(project, monkeypatch):
    from zapline.github import Discussion, parse_issue_body

    prior = [Discussion(1, "Channel Search", parse_issue_body("### Stream ID\n\nGamma.in@SD", {"Stream ID": "stream_id"}))]
    monkeypatch.setattr(commands, "load_discussions", lambda: prior)

    def run(number, sid):
        code = commands.discussion_validate(number, f"### Stream ID\n\n{sid}")
        return code, json.loads(read(project / "logs" / "result.json"))["status"]

    assert run(2, "Gamma.in@SD") == (1, "duplicate_request")
    assert run(3, "Nope.zz@SD") == (1, "invalid_channel_id")
    assert run(4, "Alpha.us") [1] == "invalid_channel_id"
    assert run(5, "AlphaNews.us") == (1, "missing_feed_id")
    assert run(6, "AlphaNews.us@SD") == (0, "fulfilled")
    assert run(7, "BetaMovies.gb@SD")[1] == "fulfilled"


def test_tester_codes_and_fix(project, monkeypatch):
    from zapline import tester
    from zapline.tester import TestResult

    monkeypatch.setattr(commands, "_is_offline", lambda: False)
    results = {"https://a.example/hd.m3u8": "OK", "https://a.example/low.m3u8": "HTTP_404_NOT_FOUND",
               "https://b.example/us.m3u8": "ENOTFOUND"}
    monkeypatch.setattr(tester.StreamTester, "test",
                        lambda self, s: TestResult(results.get(s.url) == "OK", results.get(s.url, "OK")))
    code = commands.playlist_test(["streams/us.m3u"], 2, None, 1000, fix=True)
    us = read(project / "streams" / "us.m3u")
    assert code == 1
    assert "https://a.example/hd.m3u8" in us
    assert "https://b.example/us.m3u8" not in us          # error + no label -> removed
    assert "https://a.example/low.m3u8" in us             # Geo-blocked label protects it


def test_roundtrip_of_internal_playlist_is_lossless(db, project):
    storage = Storage(str(project / "streams"))
    for name in storage.list("*.m3u"):
        original = storage.load(name)
        out = Playlist(PlaylistParser(storage).parse([name]), raw=True).to_string()
        assert out.split("\r\n", 1)[1] == original.split("\r\n", 1)[1]
