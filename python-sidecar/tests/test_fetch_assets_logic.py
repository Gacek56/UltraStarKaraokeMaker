"""Leitura e escrita do chart pelo fetch_assets.py (sem rede)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fetch_assets  # noqa: E402


def test_header_em_chart_windows_1252(tmp_path):
    txt = tmp_path / "x.txt"
    txt.write_bytes("#TITLE:Coração\n#ENCODING:CP1252\n: 0 1 1 lá\nE\n".encode("cp1252"))
    fetch_assets._upsert_header(txt, "COVER", "c.jpg")
    assert txt.read_text(encoding="utf-8") == "#TITLE:Coração\n#COVER:c.jpg\n: 0 1 1 lá\nE\n"


# ------------------------------------------------------------ mod. PL (0.2.2)

def _jpg(size, bars=0):
    import io

    from PIL import Image
    im = Image.new("RGB", size, (200, 80, 40))
    if bars:
        im.paste((0, 0, 0), (0, 0, size[0], bars))
        im.paste((0, 0, 0), (0, size[1] - bars, size[0], size[1]))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=95)
    return out.getvalue()


def test_youtube_id():
    for url in ("https://www.youtube.com/watch?v=0T21fPcpMmY&t=3", "https://youtu.be/0T21fPcpMmY?si=x",
                "https://m.youtube.com/shorts/0T21fPcpMmY"):
        assert fetch_assets.youtube_id(url) == "0T21fPcpMmY"
    assert fetch_assets.youtube_id("https://vimeo.com/1") is None


def test_thumbnail_loses_its_bars(tmp_path, monkeypatch):
    from PIL import Image

    def get(url):
        if "hqdefault" not in url:
            raise OSError("404")
        return _jpg((480, 360), bars=45)
    monkeypatch.setattr(fetch_assets, "_get", get)
    link = "https://youtu.be/0T21fPcpMmY"
    assert fetch_assets.save_thumbnail(link, tmp_path / "b.jpg", square=False)
    w, h = Image.open(tmp_path / "b.jpg").size
    assert w == 480 and abs(h - 270) <= 4
    assert fetch_assets.save_thumbnail(link, tmp_path / "c.jpg", square=True)
    w, h = Image.open(tmp_path / "c.jpg").size
    assert w == h and abs(h - 270) <= 4


def test_videos_closest_in_length_come_first(monkeypatch):
    rows = [{"id": str(i) * 11, "url": "u", "title": "t", "channel": "c", "duration": s}
            for i, s in enumerate((300, 176, None, 160, 172, 400, 180))]
    monkeypatch.setattr(fetch_assets, "search_videos", lambda q: rows)
    monkeypatch.setattr(fetch_assets, "_get", lambda url: b"x")
    r = fetch_assets.search("A", "T", {"video"}, 172)
    assert [v["duration"] for v in r["videos"]] == [172, 176, 180, 160, 300]
    assert all(v["preview"] for v in r["videos"]) and r["covers"] == []


def test_only_background_wanted_keeps_the_cover(tmp_path, monkeypatch):
    from types import SimpleNamespace
    txt = tmp_path / "A - T.txt"
    txt.write_text("#TITLE:T\n#ARTIST:A\n#COVER:A - T [CO].jpg\n#BPM:300\n#GAP:0\nE\n", encoding="utf-8")
    cover = tmp_path / "A - T [CO].jpg"
    cover.write_bytes(b"mine")

    def meta(out_cover_path, **_):
        out_cover_path.write_bytes(b"other")
        return SimpleNamespace(cover_path=out_cover_path, background_path=None)
    monkeypatch.setattr(fetch_assets, "fetch_metadata", meta)
    monkeypatch.setattr(fetch_assets, "_get", lambda url: _jpg((1280, 720)))
    result = {"cover": None, "bg": None, "video": None, "errors": []}
    fetch_assets._download(tmp_path, "A", "T", {"bg"}, "A - T", txt, result, "https://youtu.be/0T21fPcpMmY")
    assert cover.read_bytes() == b"mine" and result["bg"] == "A - T [BG].jpg" and result["errors"] == []


def test_chosen_video_is_the_source_of_the_video_only(tmp_path, monkeypatch):
    txt = tmp_path / "A - T.txt"
    txt.write_text("#TITLE:T\n#ARTIST:A\n#VIDEOGAP:2\n#BPM:300\n#GAP:0\nE\n", encoding="utf-8")
    asked = []

    def download(url, out):
        asked.append(url)
        out.mkdir()
        (out / "bgvideo.mp4").write_bytes(b"v")
        return out / "bgvideo.mp4", url
    monkeypatch.setattr(fetch_assets, "download_background_video", download)
    link = "https://www.youtube.com/watch?v=0T21fPcpMmY"
    result = {"cover": None, "bg": None, "video": None, "errors": []}
    fetch_assets._download(tmp_path, "A", "T", {"video"}, "A - T", txt, result, None, link, None)
    text = txt.read_text(encoding="utf-8")
    assert asked == [link] and result["video"] == "A - T.mp4"
    assert f"#VIDEOURL:{link}" in text and "VIDEOGAP" not in text and "AUDIOURL" not in text
    assert sorted(p.name for p in tmp_path.iterdir()) == ["A - T.mp4", "A - T.txt"]
