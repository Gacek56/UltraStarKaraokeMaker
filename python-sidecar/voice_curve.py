#!/usr/bin/env python3
"""
voice_curve.py - how the voice moves through the song, for the editor (mod. PL).

The generator keeps one pitch per note; here is the whole measurement (one
value every 16 ms), drawn under the notes. Saved as "_voice_curve.json" in the
song folder, so it is computed once.

  --second    also separates the lead voice from the others (the same model as
              "Instrumental + backing vocals") and measures both
  --separate  allows separating the voice from the music first, when the
              folder has no separated voice

{"step", "voices": {"main": {"p", "c"}, "second": {...}}}: `p` is the pitch in
hundredths of a semitone from C4 (null: nobody sings), in the key of the notes;
`c` the confidence, 0-100. Nothing is smoothed here: the interface does that
(src/review/voiceCurve.ts), so the raw measurement can always be shown.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import os
import shutil
import sys
import traceback
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from pipeline.audio_files import ORG, VOCALS, audio_info, org_files, song_audio_files  # noqa: E402
from pipeline.i18n import set_ui_lang, t  # noqa: E402

FILE_NAME = "_voice_curve.json"
WORK_DIR = "_voice_work"  # same name in media.rs
VERSION = 1
STEP_S = 0.016
# Below this the detector is only guessing: shown as nothing at all.
MIN_CONFIDENCE = 0.25
# What the separation leaves of the lead in the other voices is much quieter
# than a voice that really sings.
SECOND_MIN_LEVEL = 0.05


def _rms(y, sr: int, times):
    import numpy as np
    half = max(1, int(0.0125 * sr))
    total = np.concatenate([[0.0], np.cumsum(np.square(y, dtype=np.float64))])
    centre = np.round(np.asarray(times) * sr).astype(int)
    lo, hi = np.clip(centre - half, 0, y.size), np.clip(centre + half, 0, y.size)
    return np.sqrt((total[hi] - total[lo]) / np.maximum(hi - lo, 1))


def measure(audio: Path, shift: int = 0, min_level: float = 0.0, extractor=None) -> dict:
    """The curve of one voice. `min_level`: quieter frames count as silence."""
    import numpy as np
    import soundfile as sf

    from pipeline.pitch import _MIDI_C4, _SILENCE_ABS_RMS, _SILENCE_REL_RATIO, PitchExtractor

    y, sr = sf.read(str(audio), always_2d=True, dtype="float32")
    y = y.mean(axis=1)
    if y.size == 0:
        return {"p": [], "c": []}
    track = (extractor or PitchExtractor()).extract_word_track(str(audio), 0.0, y.size / sr)
    level = _rms(y, sr, track.timestamps)
    peak = float(level.max()) if level.size else 0.0
    floor = max(min(_SILENCE_ABS_RMS, peak * _SILENCE_REL_RATIO), min_level)
    ok = (track.confidence >= MIN_CONFIDENCE) & (level >= floor) & (track.pitch_hz > 0)
    p: list[int | None] = []
    c: list[int] = []
    for time, hz, conf, good in zip(track.timestamps, track.pitch_hz, track.confidence, ok):
        i = int(round(float(time) / STEP_S))
        while len(p) <= i:
            p.append(None)
            c.append(0)
        if good:
            p[i] = round((69 + 12 * math.log2(float(hz) / 440.0) - _MIDI_C4 + shift) * 100)
            c[i] = round(float(conf) * 100)
    return {"p": p, "c": c}


def _level(audio: Path) -> float:
    """Loud passages of a file (95th percentile of the level)."""
    import numpy as np
    import soundfile as sf
    y, sr = sf.read(str(audio), always_2d=True, dtype="float32")
    y = y.mean(axis=1)
    return float(np.percentile(_rms(y, sr, np.arange(0, y.size / sr, 0.1)), 95)) if y.size else 0.0


def write(d: Path, voices: dict, source: Path | None) -> dict:
    data = {"version": VERSION, "step": STEP_S, "source": _signature(source), "voices": voices}
    part = d / f"_part{FILE_NAME}"
    part.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    part.replace(d / FILE_NAME)
    return data


def _signature(source: Path | None) -> list | None:
    if source is None:
        return None
    st = source.stat()
    return [source.name, st.st_size, int(st.st_mtime)]


def _read_cache(d: Path) -> dict | None:
    try:
        data = json.loads((d / FILE_NAME).read_text(encoding="utf-8"))
        return data if data.get("version") == VERSION and data["voices"].get("main") else None
    except (OSError, ValueError, KeyError, AttributeError):
        return None


def find_voice(d: Path) -> Path | None:
    """A file with nothing but the voice."""
    stems = d / "_work" / "stems"
    if stems.is_dir():
        found = next((p for p in stems.rglob("vocals.wav") if p.is_file()), None)
        if found:
            return found
    return next((p for p in song_audio_files(d) if audio_info(p)[0] == VOCALS), None)


def _key_shift(d: Path, source: Path) -> int:
    """The notes are in the key of the game file."""
    from song_audio import find_chart, game_file_name
    name = game_file_name(d, find_chart(d))
    game = d / name if name else None
    shift = audio_info(game, name)[1] if game and game.is_file() else 0
    return shift - audio_info(source)[1]


def curve(d: Path, second: bool, separate: bool) -> dict:
    cached = _read_cache(d)
    source = find_voice(d)
    if cached and source and cached.get("source") not in (None, _signature(source)):
        cached = None
    if cached and (not second or cached["voices"].get("second")):
        return cached
    work = d / WORK_DIR
    shutil.rmtree(work, ignore_errors=True)
    try:
        voice = source
        if voice is None:
            whole = next(iter(org_files(d)), None)
            if whole is None:
                raise FileNotFoundError(t("curve.no_voice", mark=ORG))
            if not separate:
                return {"needsSeparation": True}
            import main as gen
            wav = gen.get_source_audio(None, str(whole), work / "raw").audio_wav
            voice = gen.separate_vocals(wav, work / "stems", device=gen.resolve_device("auto")).vocals
            shift = _key_shift(d, whole)
        else:
            shift = _key_shift(d, voice)
        if not second:
            return write(d, {"main": measure(voice, shift)}, source)
        from pipeline.separate import isolate_backing_vocals
        backing = isolate_backing_vocals(voice, work / "voices")
        lead = next((p for p in backing.parent.glob("*.wav") if "lead_only" in p.name.lower()), voice)
        return write(d, {
            "main": measure(lead, shift),
            "second": measure(backing, shift, min_level=_level(voice) * SECOND_MIN_LEVEL),
        }, source)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    set_ui_lang(os.environ.get("USKMAKER_LANG"))
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--second", action="store_true")
    ap.add_argument("--separate", action="store_true")
    args = ap.parse_args(argv)
    with contextlib.redirect_stdout(sys.stderr):
        try:
            from pipeline.proc_utils import ensure_ffmpeg_on_path
            ensure_ffmpeg_on_path()
            result = curve(Path(args.dir).absolute(), args.second, args.separate)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            result = {"error": str(e) or type(e).__name__}
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
