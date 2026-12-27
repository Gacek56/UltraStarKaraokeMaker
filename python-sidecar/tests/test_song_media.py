"""mod. PL: own pictures and videos, and the conversion to MP4 (song_media.py), with the real ffmpeg."""
import json
import subprocess

import pytest

import song_media as M
from pipeline.i18n import set_ui_lang

TXT = ("#TITLE:T\r\n#ARTIST:A\r\n#MP3:A - T.mp3\r\n#VIDEO:{video}\r\n#VIDEOGAP:1,5\r\n#VIDEOURL:https://x\r\n"
       "#BPM:300\r\n#GAP:0\r\n: 0 4 5 Dzi\r\nE\r\n")


@pytest.fixture(autouse=True)
def polish(monkeypatch):
    monkeypatch.setenv("USKMAKER_LANG", "pl")
    set_ui_lang("pl")
    yield
    set_ui_lang(None)


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def clip(path, *codec, size="320x180", seconds=4, noise=False):
    src = f"testsrc2=s={size}:r=25:d={seconds}" + (",noise=alls=40:allf=t" if noise else "")
    ff("-f", "lavfi", "-i", src, "-f", "lavfi", "-i", f"sine=440:d={seconds}", *codec, "-shortest", path)


def make(tmp_path, video):
    d = tmp_path / "A - T"
    d.mkdir()
    (d / "A - T.txt").write_text(TXT.format(video=video), encoding="utf-8", newline="")
    (d / "song_data.json").write_text(json.dumps({"video_filename": video, "video_gap": 1.5, "video_url": "https://x"}))
    return d


def run(capsys, *args):
    M.main([str(a) for a in args])
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    return lines[-1], [x["progress"] for x in lines[:-1]]


@pytest.fixture
def capsys(monkeypatch):
    """emit() writes to the real stdout, past the redirection."""
    import io
    import sys

    class Out:
        def __init__(self):
            self.buf = io.StringIO()
            monkeypatch.setattr(sys, "__stdout__", self.buf)

        def readouterr(self):
            text = self.buf.getvalue()
            self.buf.seek(0)
            self.buf.truncate()
            return type("R", (), {"out": text})
    return Out()


def frames_md5(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-f", "md5", "-"], capture_output=True, text=True)
    return r.stdout


def headers(d):
    return M.read_headers(d / "A - T.txt")


def test_h264_in_mkv_is_only_repackaged(tmp_path, capsys):
    d = make(tmp_path, "A - T.mkv")
    clip(d / "A - T.mkv", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")
    before = frames_md5(d / "A - T.mkv")
    r, _ = run(capsys, "convert", "--dir", d)
    assert r["lossless"] and r["file"] == "A - T.mp4" and r["org"] == "A - T [ORG].mkv"
    assert frames_md5(d / "A - T.mp4") == before == frames_md5(d / "A - T [ORG].mkv")
    h = headers(d)
    assert h["VIDEO"] == "A - T.mp4" and h["VIDEOGAP"] == "1,5" and h["VIDEOURL"] == "https://x"
    data = json.loads((d / "song_data.json").read_text())
    assert data["video_filename"] == "A - T.mp4" and data["video_gap"] == 1.5
    assert not (d / M.WORK_DIR).exists()


@pytest.mark.parametrize("codec", [("-c:v", "mpeg4", "-vtag", "xvid", "-q:v", "3"), ("-c:v", "mpeg4", "-b:v", "150k")],
                         ids=["good", "small"])
def test_old_avi_is_encoded_and_never_grows(tmp_path, capsys, codec):
    d = make(tmp_path, "A - T.avi")
    clip(d / "A - T.avi", *codec, "-c:a", "libmp3lame", noise=codec[-1] == "150k", seconds=6)
    before = (d / "A - T.avi").read_bytes()
    r, progress = run(capsys, "convert", "--dir", d)
    assert "error" not in r, r
    assert not r["lossless"] and r["sizeAfter"] <= r["sizeBefore"] == len(before)
    assert (d / "A - T.mp4").stat().st_size == r["sizeAfter"]
    assert (d / "A - T [ORG].avi").read_bytes() == before
    info = M.probe(d / "A - T.mp4")
    assert (info["codec"], info["width"], info["height"]) == ("h264", 320, 180)
    assert abs(info["duration"] - 6) < 0.5
    assert progress == sorted(progress) and progress


def test_odd_size(tmp_path, capsys):
    d = make(tmp_path, "A - T.avi")
    clip(d / "A - T.avi", "-c:v", "ffv1", "-c:a", "pcm_s16le", size="321x181")
    r, _ = run(capsys, "convert", "--dir", d)
    assert r.get("file") == "A - T.mp4", r


def test_denser_codec_asks_first(tmp_path, capsys):
    d = make(tmp_path, "A - T.mp4")
    clip(d / "A - T.mp4", "-c:v", "libx265", "-x265-params", "log-level=error", "-c:a", "aac", noise=True)
    before = {p.name: p.read_bytes() for p in d.iterdir()}
    r, _ = run(capsys, "convert", "--dir", d)
    assert r == {"needsConfirm": "H.265 (HEVC)"}
    assert {p.name: p.read_bytes() for p in d.iterdir()} == before
    r, _ = run(capsys, "convert", "--dir", d, "--allow-loss")
    assert r["file"] == "A - T.mp4" and r["org"] == "A - T [ORG].mp4" and r["sizeAfter"] <= r["sizeBefore"]
    assert M.probe(d / "A - T.mp4")["codec"] == "h264"


def test_a_failure_changes_nothing(tmp_path, capsys, monkeypatch):
    d = make(tmp_path, "A - T.avi")
    clip(d / "A - T.avi", "-c:v", "mpeg4", "-c:a", "libmp3lame")
    before = {p.name: p.read_bytes() for p in d.iterdir()}

    def boom(*a, **k):
        raise PermissionError("chart in use")
    monkeypatch.setattr(M, "_write", boom)
    r, _ = run(capsys, "convert", "--dir", d)
    assert r["error"]
    assert {p.name: p.read_bytes() for p in d.iterdir()} == before
    (d / "A - T.avi").write_bytes(b"broken")
    r, _ = run(capsys, "convert", "--dir", d)
    assert "uszkodzony" in r["error"]


def picture(path, color="red"):
    from PIL import Image
    Image.new("RGB", (40, 40), color).save(path)
    return path


def test_own_cover_keeps_the_previous_one(tmp_path, capsys):
    d = make(tmp_path, "A - T.avi")
    src = picture(tmp_path / "moja okładka.jpeg")
    r, _ = run(capsys, "set", "--dir", d, "--kind", "cover", "--source", src)
    assert r == {"file": "A - T [CO].jpg", "previous": None}
    first = (d / "A - T [CO].jpg").read_bytes()
    assert first == src.read_bytes()
    r, _ = run(capsys, "set", "--dir", d, "--kind", "cover", "--source", picture(tmp_path / "b.png", "blue"))
    assert r["file"] == "A - T [CO].png" and (d / r["previous"]).read_bytes() == first
    assert headers(d)["COVER"] == "A - T [CO].png"
    assert json.loads((d / "song_data.json").read_text())["cover_filename"] == "A - T [CO].png"
    # choosing the file already in use, or the kept one, works too
    assert run(capsys, "set", "--dir", d, "--kind", "cover", "--source", d / "A - T [CO].png")[0]["previous"] is None
    kept = d / r["previous"]
    r, _ = run(capsys, "set", "--dir", d, "--kind", "cover", "--source", kept)
    assert (d / r["file"]).read_bytes() == first and kept.exists()


def test_own_video_drops_the_old_link_and_offset(tmp_path, capsys):
    d = make(tmp_path, "A - T.avi")
    (d / "A - T.avi").write_bytes(b"old")
    clip(tmp_path / "nowe.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")
    r, _ = run(capsys, "set", "--dir", d, "--kind", "video", "--source", tmp_path / "nowe.mp4")
    assert r["file"] == "A - T.mp4" and (d / r["previous"]).read_bytes() == b"old"
    h = headers(d)
    assert h["VIDEO"] == "A - T.mp4" and "VIDEOURL" not in h and "VIDEOGAP" not in h


def test_wrong_files_are_refused(tmp_path, capsys):
    d = make(tmp_path, "A - T.avi")
    before = {p.name: p.read_bytes() for p in d.iterdir()}
    bad = tmp_path / "x.jpg"
    bad.write_bytes(b"no picture")
    assert "JPG lub PNG" in run(capsys, "set", "--dir", d, "--kind", "background", "--source", bad)[0]["error"]
    assert "nie jest wideo" in run(capsys, "set", "--dir", d, "--kind", "video", "--source", bad)[0]["error"]
    assert {p.name: p.read_bytes() for p in d.iterdir()} == before


# --------------------------------------------------------- 0.2.2: frames, delete

def test_unset_video_takes_its_link_and_offset(tmp_path, capsys):
    d = make(tmp_path, "v.mp4")
    before = (d / "A - T.txt").read_bytes()
    r, _ = run(capsys, "unset", "--dir", d, "--kind", "video")
    assert r == {"kind": "video"}
    after = (d / "A - T.txt").read_bytes()
    assert b"VIDEO" not in after
    # everything else stays exactly as it was
    assert after == b"".join(x for x in before.splitlines(True) if not x.startswith(b"#VIDEO"))
    data = json.loads((d / "song_data.json").read_text())
    assert not any(data.get(k) for k in ("video_filename", "video_gap", "video_url"))


def test_frames_step_one_by_one(tmp_path, capsys):
    from PIL import Image
    d = make(tmp_path, "v.mp4")
    clip(d / "v.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")
    r, _ = run(capsys, "frame", "--dir", d, "--kind", "cover", "--time", "2.01", "--bars")
    assert (r["width"], r["height"], r["bars"]) == (320, 180, [0, 0, 0, 0])
    assert abs(r["time"] - 2.0) < 0.001
    first = Image.open(r["file"]).tobytes()
    r2, _ = run(capsys, "frame", "--dir", d, "--kind", "cover", "--time", r["time"], "--step", "1")
    assert abs(r2["time"] - 2.04) < 0.001
    assert Image.open(r2["file"]).tobytes() != first
    r3, _ = run(capsys, "frame", "--dir", d, "--kind", "cover", "--time", r2["time"], "--step", "-1")
    assert r3["time"] == r["time"] and Image.open(r3["file"]).tobytes() == first
    end, _ = run(capsys, "frame", "--dir", d, "--kind", "cover", "--time", "99", "--step", "1")
    assert "time" in end or "error" in end


def test_black_bars_and_saving(tmp_path, capsys):
    from PIL import Image
    d = make(tmp_path, "v.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=s=480x360:r=25:d=4", "-vf", "pad=640:360:80:0", "-pix_fmt", "yuv420p", d / "v.mp4")
    r, _ = run(capsys, "frame", "--dir", d, "--kind", "background", "--time", "1", "--bars")
    left, top, right, bottom = r["bars"]
    assert abs(left - 0.125) < 0.01 and abs(right - 0.125) < 0.01 and top == bottom == 0
    s, _ = run(capsys, "save-frame", "--dir", d, "--kind", "background", "--time", r["time"], "--crop", "80,0,480,360")
    assert Image.open(d / s["file"]).size == (480, 360)
    assert f"#BACKGROUND:{s['file']}" in (d / "A - T.txt").read_text(encoding="utf-8")
    c, _ = run(capsys, "save-frame", "--dir", d, "--kind", "cover", "--time", r["time"], "--crop", "100,0,300,300")
    assert Image.open(d / c["file"]).size == (300, 300) and c["previous"] is None
    again, _ = run(capsys, "save-frame", "--dir", d, "--kind", "cover", "--time", "2", "--crop", "0,0,360,360")
    assert Image.open(d / again["previous"]).size == (300, 300)
