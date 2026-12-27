#!/usr/bin/env python3
"""
song_score.py - notes from a MusicXML file for the interface (mod. PL).

  info   what is in a score: title, voices, words for the lyrics field.
         --text: words from a songbook file (.txt) instead of the score's.
  fit    finds the notes in the recording of a finished song and saves the
         result in its folder (_score.json, next to a copy of the score).
  load   that result again.
  forget removes both.

Prints one JSON line; {"error": "..."} is in the interface language.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import sys
import traceback
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from pipeline.i18n import get_ui_lang, set_ui_lang, t  # noqa: E402
from pipeline.musicxml import REFRAIN, Score, ScoreError, read_score  # noqa: E402
from pipeline.songbook import VERSE, Block, parse_songbook, read_songbook, to_lyrics  # noqa: E402

RESULT = "_score.json"
MARK = "[SCORE]"
VERSION = 1


def voices_of(score: Score) -> list[dict]:
    return [{"id": v.id, "name": v.name, "role": v.role, "notes": v.count} for v in score.voices]


def info(file: Path, text: Path | None, language: str) -> dict:
    from pipeline.score_song import stanzas_of
    score = read_score(file)
    blocks = read_songbook(text) if text else None
    if not blocks:
        verses, refrain = stanzas_of(score, None, language)
        blocks = []
        for v in verses or ([[]] if refrain else []):
            blocks += [Block(VERSE, v)] if v else []
            blocks += [Block(REFRAIN, refrain)] if refrain else []
    return {"title": score.title, "author": score.author, "tempo": score.tempo, "voices": voices_of(score),
            "notes": sum(v.count for v in score.voices), "lyrics": to_lyrics(blocks, get_ui_lang()) if blocks else ""}


def saved(d: Path) -> dict:
    try:
        data = json.loads((d / RESULT).read_text(encoding="utf-8"))
        return data if data.get("version") == VERSION and data.get("lines") else {}
    except (OSError, ValueError, AttributeError):
        return {}


def store(d: Path, result: dict) -> dict:
    part = d / f"_part{RESULT}"
    part.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    part.replace(d / RESULT)
    return result


def keep_copy(d: Path, file: Path, base: str) -> str:
    dest = d / f"{base} {MARK}{file.suffix.lower()}"
    if file.resolve() != dest.resolve():
        shutil.copyfile(file, dest)
    return dest.name


def _listen(d: Path, language: str):
    """The recognised words, when the AI tools are there; otherwise only the melody."""
    try:
        import main as gen
        import voice_curve
        from pipeline.score_song import Words
        voice = voice_curve.find_voice(d)
        return Words.listen(voice, language, gen.resolve_device("auto")) if voice else None
    except Exception as e:  # noqa: BLE001
        print(f"[score] without the words: {e!r}")
        return None


def fit(d: Path, file: Path | None, text: Path | None, options: dict, separate: bool) -> dict:
    import voice_curve
    from pipeline.score_generate import fit_recording
    from pipeline.score_song import blocks_from_song

    old = saved(d)
    if file is None:
        file = d / old.get("file", "?")
        if not file.is_file():
            raise FileNotFoundError(t("score.no_file"))
    score = read_score(file)
    curve = voice_curve.curve(d, False, separate)
    if curve.get("needsSeparation"):
        return {"needsSeparation": True}
    language = language_code(options.get("language"))
    songbook = text.read_bytes() if text else None
    words_text = None
    if songbook is not None:
        from pipeline.songbook import decode
        words_text = decode(songbook)
    elif options.get("keepText", True):
        words_text = old.get("words")
    blocks = parse_songbook(words_text) if words_text else blocks_from_song(options.get("lines") or [], score, language)
    ids = [v.id for v in score.voices]
    voice = options.get("voice") if options.get("voice") in ids else next((v.id for v in score.voices if v.role == "main"), ids[0])
    chosen = {int(k): int(v) for k, v in (options.get("chosen") or {}).items()}
    pins = [(int(s), int(n), float(at)) for s, n, at in options.get("pins") or []]
    listen = _listen(d, language) if options.get("useWords", True) else None
    result = fit_recording(score, curve["voices"]["main"], curve["step"], blocks, language, voice, listen, chosen, pins)
    if not result["lines"]:
        raise ScoreError(t("score.not_found"))
    from song_audio import find_chart
    chart = find_chart(d)
    result.update(version=VERSION, file=keep_copy(d, file, chart.stem if chart else d.name), title=score.title,
                  tempo=score.tempo, voice=voice, voiceList=voices_of(score), words=words_text, heard=listen is not None,
                  chosen={str(k): v for k, v in chosen.items()}, pins=pins)
    return store(d, result)


def language_code(name: str | None) -> str:
    known = {"polish": "pl", "polski": "pl", "english": "en", "portuguese": "pt", "spanish": "es", "german": "de",
             "french": "fr", "italian": "it", "swedish": "sv", "japanese": "ja"}
    name = (name or "").strip().lower()
    return known.get(name, name[:2] if len(name) == 2 or name[2:3] in "-_" and name else "pl")


def forget(d: Path) -> dict:
    old = saved(d)
    for name in (old.get("file"), RESULT):
        if name and Path(name).name == name:
            (d / name).unlink(missing_ok=True)
    return {}


def main(argv: list[str] | None = None) -> int:
    set_ui_lang(os.environ.get("USKMAKER_LANG"))
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["info", "fit", "load", "forget"])
    ap.add_argument("--dir")
    ap.add_argument("--file")
    ap.add_argument("--text")
    ap.add_argument("--language", default="pl")
    ap.add_argument("--options", default="{}")
    ap.add_argument("--separate", action="store_true")
    args = ap.parse_args(argv)
    with contextlib.redirect_stdout(sys.stderr):
        try:
            file = Path(args.file) if args.file else None
            text = Path(args.text) if args.text else None
            if args.action == "info":
                result = info(file, text, language_code(args.language))
            elif args.action == "load":
                result = saved(Path(args.dir))
            elif args.action == "forget":
                result = forget(Path(args.dir))
            else:
                from pipeline.proc_utils import ensure_ffmpeg_on_path
                ensure_ffmpeg_on_path()
                result = fit(Path(args.dir).absolute(), file, text, json.loads(args.options), args.separate)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            result = {"error": str(e) or type(e).__name__}
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
