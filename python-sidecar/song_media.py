#!/usr/bin/env python3
"""
song_media.py - cover, background and video of a finished song (mod. PL).

  set      puts a file of the user in the song: copied to its folder, written
           in the chart; the file it replaces stays there with a date.
  unset    forgets one of them (the file itself goes to the recycle bin in
           media.rs, before this).
  frame    a still of the video in full size, for the preview; --step moves by
           single frames from --time.
  save-frame  that still, cropped, as the cover or the background.
  convert  turns a video the program cannot play into MP4 (H.264): repackaged
           without any loss when the picture already is H.264, encoded again
           otherwise, never larger than the original, which stays as "[ORG]".

Prints JSON lines: {"progress": 0-100} while converting, then the result or
{"error": "..."}. Nothing in the song changes before the new file is ready.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from pipeline.audio_files import ORG, org_files  # noqa: E402
from pipeline.i18n import set_ui_lang, t  # noqa: E402
from pipeline.proc_utils import ensure_ffmpeg_on_path, ffmpeg_exe, ffprobe_exe  # noqa: E402
from song_audio import (  # noqa: E402
    UserError, find_chart, game_file_name, read_headers, update_headers, update_song_json,
)

WORK_DIR = "_video_work"  # same name in media.rs, which removes it after a cancel
IMAGE_EXTS = (".jpg", ".jpeg", ".png")
VIDEO_EXTS = (".mp4", ".m4v", ".mkv", ".webm", ".avi", ".mov", ".mpg", ".mpeg", ".wmv", ".flv", ".divx")
# kind -> (chart header, song_data.json field, mark in the file name, link header, link field)
KINDS = {
    "cover": ("COVER", "cover_filename", " [CO]", "COVERURL", "cover_url"),
    "background": ("BACKGROUND", "background_filename", " [BG]", None, None),
    "video": ("VIDEO", "video_filename", "", "VIDEOURL", "video_url"),
}
# These store a picture in fewer bytes than H.264 does: at the same size the
# copy is a little worse, so the user is asked first.
DENSER_CODECS = {"hevc": "H.265 (HEVC)", "av1": "AV1", "vp9": "VP9", "vvc": "H.266 (VVC)"}
CRF = 18  # visually the same as the source
DURATION_TOLERANCE_S = 0.5
STALL_S = 180
NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}


def emit(data: dict) -> None:
    print(json.dumps(data, ensure_ascii=False), file=sys.__stdout__, flush=True)


def _dated(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    new, n = path.with_name(f"{path.stem} {stamp}{path.suffix}"), 2
    while new.exists():
        new = path.with_name(f"{path.stem} {stamp}_{n}{path.suffix}")
        n += 1
    return new


def _rename(src: Path, dest: Path) -> None:
    try:
        os.replace(src, dest)
    except PermissionError:
        raise UserError(t("audio.locked", file=src.name))


def _chart(d: Path) -> Path:
    chart = find_chart(d)
    if chart is None:
        raise UserError(t("audio.no_chart", path=d))
    return chart


def _write(d: Path, chart: Path, kind: str, name: str, *, new_source: bool, gap: float | None = None) -> None:
    header, field, _, url_header, url_field = KINDS[kind]
    headers: dict = {header: name}
    fields: dict = {field: name}
    if new_source:
        # link and offset belonged to the previous file
        if url_header:
            headers[url_header] = None
            fields[url_field] = None
        if kind == "video":
            headers["VIDEOGAP"] = None if gap is None else f"{gap:g}"
            fields["video_gap"] = gap
    update_headers(chart, headers)
    update_song_json(d, fields)


# -------------------------------------------------------------------------- set

def _check_image(path: Path) -> None:
    from PIL import Image
    try:
        with Image.open(path) as im:
            ok = im.format in ("JPEG", "PNG")
            im.verify()
    except Exception:
        ok = False
    if not ok:
        raise UserError(t("media.bad_image", file=path.name))


def _video_offset(d: Path, chart: Path, video: Path) -> float | None:
    """Where the music of the video starts in the song; None = unknown (0)."""
    game = game_file_name(d, chart)
    audio = next(iter(org_files(d)), d / game if game else None)
    if audio is None or not audio.is_file():
        return None
    try:
        from pipeline.video_sync import estimate_video_offset
        gap = estimate_video_offset(audio, video, work_dir=d / WORK_DIR)
        return round(gap, 3) if gap else None
    except Exception:
        traceback.print_exc()
        return None


def set_media(d: Path, kind: str, source: Path) -> dict:
    chart = _chart(d)
    if not source.is_file():
        raise UserError(t("audio.no_source", path=source))
    ext = source.suffix.lower()
    if kind == "video":
        if ext not in VIDEO_EXTS or probe(source) is None:
            raise UserError(t("media.bad_video", file=source.name))
    else:
        if ext not in IMAGE_EXTS:
            raise UserError(t("media.bad_image", file=source.name))
        _check_image(source)
        ext = ".jpg" if ext == ".jpeg" else ext

    old_name = read_headers(chart).get(KINDS[kind][0])
    old = d / old_name if old_name else None
    if old and old.is_file() and old.resolve() == source.resolve():
        return {"file": old.name, "previous": None}

    dest = d / f"{chart.stem}{KINDS[kind][2]}{ext}"
    work = d / WORK_DIR
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    try:
        part = work / dest.name
        shutil.copyfile(source, part)
        gap = _video_offset(d, chart, part) if kind == "video" else None
        previous = None
        moved: list[tuple[Path, Path]] = []
        try:
            # the file in use, and any other one that already has the new name
            for p in dict.fromkeys(x for x in (old, dest) if x and x.is_file()):
                if p.resolve() == source.resolve():
                    continue
                kept = _dated(p)
                _rename(p, kept)
                moved.append((kept, p))
                previous = previous or kept.name
            if not dest.exists():  # it does when the chosen file has this very name
                _rename(part, dest)
            _write(d, chart, kind, dest.name, new_source=True, gap=gap)
        except Exception:
            for kept, p in moved:
                with contextlib.suppress(OSError):
                    os.replace(kept, p)
            raise
        return {"file": dest.name, "previous": previous}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def unset(d: Path, kind: str) -> dict:
    header, field, _, url_header, url_field = KINDS[kind]
    headers: dict = {header: None}
    fields: dict = {field: None}
    if url_header:
        headers[url_header] = None
        fields[url_field] = None
    if kind == "video":
        headers["VIDEOGAP"] = None
        fields["video_gap"] = None
    update_headers(_chart(d), headers)
    update_song_json(d, fields)
    return {"kind": kind}


# ----------------------------------------------------------------------- frames

def _song_video(d: Path) -> Path:
    name = read_headers(_chart(d)).get("VIDEO")
    src = d / name if name else None
    if src is None or not src.is_file():
        raise UserError(t("audio.no_source", path=src or d))
    return src


def frame_times(video: Path, around: float) -> tuple[list[float], float]:
    """Times of the frames near a moment (from 0), and the start of the file."""
    out = subprocess.run(
        [ffprobe_exe(), "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time:format=start_time",
         "-read_intervals", f"{max(0.0, around - 3):.3f}%{around + 3:.3f}", "-of", "json", str(video)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, **NO_WINDOW)
    data = json.loads(out.stdout or "{}")
    try:
        start = float(data.get("format", {}).get("start_time", 0))
    except ValueError:
        start = 0.0
    times = sorted({float(p["pts_time"]) - start for p in data.get("packets", []) if "pts_time" in p})
    return times, start


def pick_frame(times: list[float], time: float, step: int) -> float:
    """The frame on the screen at `time` (the last one that already started)."""
    if not times:
        return max(0.0, time)
    now = max((i for i, x in enumerate(times) if x <= time + 0.002), default=0)
    return times[min(len(times) - 1, max(0, now + step))]


def grab(video: Path, time: float, dest: Path, width: int | None = None) -> None:
    # half a millisecond early: the first frame at or after it is the one
    args = ["-ss", f"{max(0.0, time - 0.0005):.4f}", "-i", str(video), "-map", "0:v:0", "-frames:v", "1"]
    if width:
        args += ["-vf", f"scale={width}:-2"]
    subprocess.run([ffmpeg_exe(), "-y", "-v", "error", "-nostdin", *args, "-q:v", "1", str(dest)],
                   capture_output=True, timeout=120, **NO_WINDOW)
    if not dest.is_file():
        raise UserError(t("media.no_frame"))


def dark_bars(images: list) -> list[float]:
    """Black bars common to all pictures: left, top, right, bottom as shares."""
    import numpy as np
    bars = None
    for im in images:
        a = np.asarray(im.convert("L"))
        if a.max() < 40:
            continue  # a black picture says nothing
        lit_rows = np.flatnonzero(np.percentile(a, 98, axis=1) > 24)
        lit_cols = np.flatnonzero(np.percentile(a, 98, axis=0) > 24)
        if not lit_rows.size or not lit_cols.size:
            continue
        h, w = a.shape
        found = [lit_cols[0] / w, lit_rows[0] / h, 1 - (lit_cols[-1] + 1) / w, 1 - (lit_rows[-1] + 1) / h]
        bars = found if bars is None else [min(x, y) for x, y in zip(bars, found)]
    return [round(float(b), 4) if b > 0.01 else 0.0 for b in bars or [0, 0, 0, 0]]


def frame(d: Path, time: float, step: int, bars: bool) -> dict:
    from PIL import Image
    video = _song_video(d)
    times, _ = frame_times(video, time)
    at = pick_frame(times, time, step)
    folder = Path(tempfile.gettempdir()) / "uskmaker-frame"
    folder.mkdir(exist_ok=True)
    dest = folder / "frame.jpg"
    dest.unlink(missing_ok=True)
    grab(video, at, dest)
    result = {"file": str(dest), "time": at}
    with Image.open(dest) as im:
        result["width"], result["height"] = im.size
        if bars:
            samples = [im.copy()]
            length = (probe(video) or {}).get("duration") or 0
            for i, share in enumerate((0.2, 0.4, 0.6, 0.8)):
                part = folder / f"sample{i}.jpg"
                with contextlib.suppress(UserError, OSError):
                    grab(video, length * share, part, width=480)
                    with Image.open(part) as sample:
                        samples.append(sample.copy())
            result["bars"] = dark_bars(samples)
    return result


def save_frame(d: Path, kind: str, time: float, crop: list[int]) -> dict:
    from PIL import Image
    video = _song_video(d)
    with tempfile.TemporaryDirectory() as tmp:
        full = Path(tmp) / "full.png"
        grab(video, time, full)
        dest = Path(tmp) / "frame.jpg"
        with Image.open(full) as im:
            x, y, w, h = crop
            x, y = max(0, min(x, im.width - 1)), max(0, min(y, im.height - 1))
            box = (x, y, min(im.width, x + w), min(im.height, y + h))
            im.convert("RGB").crop(box).save(dest, "JPEG", quality=95)
        return set_media(d, kind, dest)


# ---------------------------------------------------------------------- convert

def probe(path: Path) -> dict | None:
    """Codec, pixel format, size and length of the picture; None = no video."""
    try:
        out = subprocess.run(
            [ffprobe_exe(), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, **NO_WINDOW)
        data = json.loads(out.stdout or "{}")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        return None
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)

    def number(value) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0
    return {
        "codec": video.get("codec_name", ""), "pix_fmt": video.get("pix_fmt", ""),
        "width": int(video.get("width", 0)), "height": int(video.get("height", 0)),
        "duration": number(data.get("format", {}).get("duration")) or number(video.get("duration")),
        "index": video["index"], "audio": audio.get("codec_name") if audio else None,
    }


def _ffmpeg(args: list[str], duration: float, span: tuple[float, float] | None, cwd: Path) -> bool:
    """Runs ffmpeg; reports `span` (from, to) percent while it goes."""
    cmd = [ffmpeg_exe(), "-y", "-hide_banner", "-nostdin", "-loglevel", "error", "-progress", "pipe:1", *args]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=sys.__stderr__, cwd=str(cwd),
                            text=True, encoding="utf-8", errors="replace", **NO_WINDOW)
    # ffmpeg can wait forever after an encoder error: no news for long = stop
    moved, position = time.monotonic(), ""
    done_reading = threading.Event()

    def watch() -> None:
        while not done_reading.wait(5):
            if time.monotonic() - moved > STALL_S:
                proc.kill()
    threading.Thread(target=watch, daemon=True).start()
    last = -1
    for line in proc.stdout:
        if line.startswith("out_time_us=") and line != position:
            moved, position = time.monotonic(), line
        m = re.match(r"out_time_us=(\d+)", line)
        if m and span and duration > 0:
            done = min(1.0, int(m.group(1)) / 1e6 / duration)
            percent = int(span[0] + (span[1] - span[0]) * done)
            if percent != last:
                last = percent
                emit({"progress": percent})
    done_reading.set()
    return proc.wait() == 0


def _good(path: Path, info: dict) -> bool:
    """The copy plays, is H.264 and lasts as long as the original."""
    new = probe(path) if path.is_file() else None
    if new is None or new["codec"] != "h264":
        return False
    if info["duration"] and abs(new["duration"] - info["duration"]) > DURATION_TOLERANCE_S:
        return False
    for where in (["-t", "3"], ["-sseof", "-3"]):
        r = subprocess.run([ffmpeg_exe(), "-v", "error", "-xerror", *where, "-i", str(path), "-map", "0:v:0", "-f", "null", "-"],
                           capture_output=True, **NO_WINDOW)
        if r.returncode != 0:
            return False
    return True


def convert(d: Path, allow_loss: bool) -> dict:
    chart = _chart(d)
    src = _song_video(d)
    info = probe(src)
    if info is None:
        raise UserError(t("media.broken_video", file=src.name))
    copy_picture = info["codec"] == "h264" and info["pix_fmt"] in ("yuv420p", "yuvj420p")
    if info["codec"] in DENSER_CODECS and not allow_loss:
        return {"needsConfirm": DENSER_CODECS[info["codec"]]}

    limit = src.stat().st_size
    work = d / WORK_DIR
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    try:
        out = work / "out.mp4"
        maps = ["-map", f"0:{info['index']}", "-map", "0:a:0?", "-map_metadata", "0"]
        audio_kbps = 128
        audio = ["-c:a", "copy"] if info["audio"] in ("aac", "mp3") else ["-c:a", "aac", "-b:a", f"{audio_kbps}k"]
        end = ["-movflags", "+faststart", "-f", "mp4"]
        lossless = False
        if copy_picture:
            lossless = (_ffmpeg(["-fflags", "+genpts", "-i", str(src), *maps, "-c:v", "copy", *audio, *end, str(out)],
                                info["duration"], (0, 90), work) and _good(out, info))
        if not lossless:
            # the same frame timing in both passes: with a different number of
            # frames x264 rejects the second one
            picture = ["-fps_mode", "vfr", "-c:v", "libx264", "-preset", "slow", "-pix_fmt", "yuv420p"]
            if info["width"] % 2 or info["height"] % 2:
                picture += ["-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2"]
            source = ["-fflags", "+genpts", "-i", str(src)]
            # -fs: no point in going on once it is larger than the original
            ok = _ffmpeg([*source, *maps, *picture, "-crf", str(CRF), *audio, "-fs", str(limit + 1), *end, str(out)],
                         info["duration"], (0, 45), work)
            if not (ok and out.stat().st_size <= limit and _good(out, info)):
                if not info["duration"]:
                    raise UserError(t("media.convert_failed", file=src.name))
                for share in (0.97, 0.90):
                    sound = 0 if info["audio"] is None else audio_kbps * 1000
                    if audio[1] == "copy":
                        sound = _audio_bitrate(src) or sound
                    rate = int(limit * 8 * share / info["duration"] - sound)
                    if rate < 50_000:
                        raise UserError(t("media.convert_failed", file=src.name))
                    pace = ["-b:v", str(rate), "-passlogfile", "pass"]
                    ok = (_ffmpeg([*source, "-map", f"0:{info['index']}", *picture, *pace, "-pass", "1", "-an", "-f", "mp4", "pass1.mp4"],
                                  info["duration"], (45, 68), work)
                          and _ffmpeg([*source, *maps, *picture, *pace, "-pass", "2", *audio, *end, str(out)],
                                      info["duration"], (68, 97), work))
                    if ok and out.stat().st_size <= limit and _good(out, info):
                        break
                else:
                    raise UserError(t("media.convert_failed", file=src.name))

        # Ready: only quick file operations from here on.
        stem = re.sub(rf"\s*{re.escape(ORG)}.*$", "", src.stem, flags=re.IGNORECASE)
        org = d / f"{stem} {ORG}{src.suffix}"
        if org.exists():
            org = _dated(org)
        new = d / f"{stem}.mp4"
        size = out.stat().st_size
        emit({"progress": 98})  # no cancelling while the files are swapped (MediaTiles.tsx)
        steps: list[tuple[Path, Path]] = []
        try:
            _rename(src, org)
            steps.append((org, src))
            if new.exists():  # an unrelated .mp4 with the name we need
                kept = _dated(new)
                _rename(new, kept)
                steps.append((kept, new))
            _rename(out, new)
            steps.append((new, out))
            _write(d, chart, "video", new.name, new_source=False)
        except Exception:
            for now, before in reversed(steps):
                with contextlib.suppress(OSError):
                    os.replace(now, before)
            raise
        return {"file": new.name, "org": org.name, "lossless": lossless, "sizeBefore": limit, "sizeAfter": size}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _audio_bitrate(path: Path) -> int | None:
    try:
        out = subprocess.run([ffprobe_exe(), "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=bit_rate",
                              "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True, timeout=60, **NO_WINDOW)
        return int(out.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def main(argv: list[str] | None = None) -> int:
    set_ui_lang(os.environ.get("USKMAKER_LANG"))
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["set", "unset", "frame", "save-frame", "convert"])
    ap.add_argument("--dir", required=True)
    ap.add_argument("--kind", choices=list(KINDS))
    ap.add_argument("--source")
    ap.add_argument("--allow-loss", action="store_true")
    ap.add_argument("--time", type=float, default=0.0)
    ap.add_argument("--step", type=int, default=0)
    ap.add_argument("--bars", action="store_true")
    ap.add_argument("--crop", help="x,y,width,height in pixels of the video")
    args = ap.parse_args(argv)
    d = Path(args.dir).absolute()
    ensure_ffmpeg_on_path()
    with contextlib.redirect_stdout(sys.stderr):
        try:
            if args.action == "set":
                result = set_media(d, args.kind, Path(args.source))
            elif args.action == "unset":
                result = unset(d, args.kind)
            elif args.action == "frame":
                result = frame(d, args.time, args.step, args.bars)
            elif args.action == "save-frame":
                result = save_frame(d, args.kind, args.time, [int(v) for v in args.crop.split(",")])
            else:
                result = convert(d, args.allow_loss)
        except UserError as e:
            result = {"error": str(e)}
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            result = {"error": str(e) or type(e).__name__}
    emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
