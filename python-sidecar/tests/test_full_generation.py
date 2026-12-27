# -*- coding: utf-8 -*-
"""
One whole generation, from the job the app sends to the finished .txt (mod. PL).

Only what needs the network, a GPU or ffmpeg is replaced; everything in between
is the real code, including every message it logs. Version 0.1.1 went out with
a translated message that crashed the generator, and no test ran this path.
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

sf = pytest.importorskip("soundfile")
pytest.importorskip("rich")
pytest.importorskip("librosa")
pytest.importorskip("swift_f0")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main as pipeline_main
import pipeline.align as align
import server
from pipeline.align import WordTiming
from pipeline.download import SourceAudio
from pipeline.metadata import SongMetadata
from pipeline.separate import Stems

SR = 22050
SECONDS = 70  # over 60 s: also reaches the "few words" warning
LINES = ["Idziemy w góry", "nigdy z tobą", "śpiewamy razem"]


def _tone(path: Path, freqs, pulse=False) -> Path:
    ts = np.arange(SR * SECONDS) / SR
    y = sum(np.sin(2 * np.pi * f * ts) for f in freqs) / len(freqs) * 0.5
    if pulse:
        y = y * np.exp(-6 * (ts % 0.5))  # 120 beats per minute
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), y, SR)
    return path


def _timings(source: str) -> list[WordTiming]:
    out, now = [], 2.0
    for line in LINES:
        words = line.split()
        for i, word in enumerate(words):
            out.append(WordTiming(word=word, start=now, end=now + 0.6, score=0.9,
                                  is_line_end=i == len(words) - 1, source=source))
            now += 0.7
        now += 1.0
    return out


@pytest.fixture
def stages(monkeypatch, tmp_path):
    wav = _tone(tmp_path / "src" / "audio.wav", [261.6, 329.6, 392.0], pulse=True)
    voc = _tone(tmp_path / "src" / "vocals.wav", [220.0])
    clip = tmp_path / "src" / "clip.mp4"
    clip.write_bytes(b"video")

    def put(name, fn):
        assert hasattr(pipeline_main, name), name
        monkeypatch.setattr(pipeline_main, name, fn)

    def copy_audio(src, dst, *a, **k):
        shutil.copy(src, dst)

    def cover(**k):
        k["out_cover_path"].write_bytes(b"jpg")
        return SongMetadata(year=2020, genre="Test", cover_path=k["out_cover_path"], source="itunes")

    def backing(_vocals, out_dir):
        return voc

    put("resolve_device", lambda d: "cpu")
    put("get_source_audio", lambda *a, **k: SourceAudio(audio_wav=wav))
    put("separate_vocals", lambda *a, **k: Stems(vocals=voc, instrumental=wav))
    put("download_background_video", lambda *a, **k: (clip, "https://example.com/clip"))
    put("_align_with_ctc", lambda stems, *a, **k: (_timings("ctc"), stems))
    put("_verify_with_whisper", lambda *a, **k: _timings("anchor"))
    put("_align_with_whisper", lambda stems, *a, **k: (_timings("anchor"), stems))
    put("fetch_metadata", cover)
    put("convert_audio", copy_audio)
    put("isolate_backing_vocals", backing)
    put("mix_backing_into_instrumental", lambda i, b, out: shutil.copy(i, out))
    put("export_yarg", lambda yarg_dir, *a, **k: yarg_dir.mkdir())
    put("ffmpeg_has_libass", lambda: True)
    put("export_karaoke_video", lambda song, out, base, **k: out / f"{base} (Karaoke).mp4")
    monkeypatch.setattr(align, "detect_missing_lyrics_gaps", lambda *a, **k: [("0:10", "0:20", "la la")])
    monkeypatch.setattr(align, "detect_language_by_vote", lambda *a, **k: ("en", 0.99))
    monkeypatch.setattr(align, "transcribe_lyrics", lambda *a, **k: list(LINES))
    import pipeline.video_sync as video_sync
    monkeypatch.setattr(video_sync, "estimate_video_offset", lambda *a, **k: 1.25)
    return tmp_path


FULL = dict(with_stems=True, backtrack=True, keep_harmonies=True, yarg_export=True, mp4_export=True,
            romanize=True, clean_work=True, transpose=2, bg_video=True, verify_alignment=True)


@pytest.mark.parametrize("ui_lang", ["pl", "en", "pt"])
@pytest.mark.parametrize("options", [
    {}, {"aligner": "whisper"}, {"bpm": 120.0}, {"lyrics": ""}, FULL,
], ids=["default", "whisper", "manual-bpm", "no-lyrics", "all-options"])
def test_job_reaches_the_finished_song(stages, options, ui_lang):
    options = dict(options)
    out = stages / "out"
    lyrics = stages / "lyrics.txt"
    lyrics.write_text(options.pop("lyrics", "\n".join(LINES)), encoding="utf-8")
    server._run_one(dict(url="https://www.youtube.com/watch?v=x", lyrics_path=str(lyrics), title="Test",
                         artist="Zespół", language="pl", out_dir=str(out), ui_lang=ui_lang,
                         app_version="9.9.9", **options))

    log = (out / "_process_output.log").read_text(encoding="utf-8")
    status = json.loads((out / "_job_status.json").read_text(encoding="utf-8"))
    assert status == {"status": "ok"}, log
    assert "Traceback" not in log

    charts = list(out.glob("*.txt"))
    chart = next(p for p in charts if not p.name.startswith("_")).read_text(encoding="utf-8-sig")
    assert "#CREATOR:USKMaker mod. PL v9.9.9" in chart
    notes = [l for l in chart.splitlines() if l[:1] in (":", "F", "*")]
    text = "".join(n.split(" ", 4)[4] for n in notes)
    assert "tob" in text and len(notes) == 14  # "w" and "z" have no note of their own
    if "romanize" not in options:
        assert any(n.endswith(" w gó") for n in notes), notes  # "w" shares the next note
        assert any(n.split(" ", 4)[4].strip() == "nig" for n in notes), notes

    # the original stays in the folder; generating again does not copy it twice
    assert [p.name for p in out.glob("*[[]ORG]*")] == ["Zespoł - Test [ORG].ogg"]
    assert "Oryginał z wokalem" in log or "Original with vocals" in log or "Original com voz" in log

    # the messages that used to be fixed in Portuguese, in the right language
    key_msg = {"pl": "Wykryta tonacja", "en": "Musical key detected", "pt": "Tom musical detectado"}[ui_lang]
    assert key_msg in log
    if ui_lang == "pt":
        return
    for leftover in ("Etapa ", "Aviso", "letra", "Falha", "detectado", "não "):
        assert leftover not in log, leftover


def test_failed_job_reports_the_error(stages, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no internet")
    monkeypatch.setattr(pipeline_main, "get_source_audio", boom)
    out = stages / "out"
    lyrics = stages / "lyrics.txt"
    lyrics.write_text("la", encoding="utf-8")
    server._run_one(dict(url="x", lyrics_path=str(lyrics), title="T", artist="A", out_dir=str(out)))
    status = json.loads((out / "_job_status.json").read_text(encoding="utf-8"))
    assert status == {"status": "error", "message": "no internet"}


def test_generating_from_the_kept_original(stages):
    out = stages / "out"
    lyrics = stages / "lyrics.txt"
    lyrics.write_text("\n".join(LINES), encoding="utf-8")
    job = dict(lyrics_path=str(lyrics), title="Test", artist="Zespół", language="pl", out_dir=str(out))
    link = "https://www.youtube.com/watch?v=x"
    server._run_one(dict(job, url=link))
    org = out / "Zespoł - Test [ORG].ogg"
    server._run_one(dict(job, file=str(org), origin_url=link))
    assert json.loads((out / "_job_status.json").read_text(encoding="utf-8")) == {"status": "ok"}
    assert len(list(out.glob("*[[]ORG]*"))) == 1
    assert json.loads((out / "song_data.json").read_text(encoding="utf-8"))["audio_url"] == link


def test_language_tags_change_only_the_syllables(stages, monkeypatch):
    """The same song with and without tags: same words, lines and times."""
    def align_from_file(stems, work_path, lyrics_path, language, *a, **k):
        words, ends, singers = align._load_lyrics_words_with_line_ends(Path(lyrics_path), language)
        out = [WordTiming(word=w, start=2.0 + i, end=2.6 + i, score=0.9, is_line_end=e, source="ctc", singer=s)
               for i, (w, e, s) in enumerate(zip(words, ends, singers))]
        return out, stems
    monkeypatch.setattr(pipeline_main, "_align_with_ctc", align_from_file)

    def song(name, text):
        lyrics = stages / f"{name}.txt"
        lyrics.write_text(text, encoding="utf-8")
        out = stages / name
        server._run_one(dict(url="https://www.youtube.com/watch?v=x", lyrics_path=str(lyrics), title="T", artist="A",
                             language="pl", out_dir=str(out)))
        assert json.loads((out / "_job_status.json").read_text(encoding="utf-8")) == {"status": "ok"}
        return json.loads((out / "song_data.json").read_text(encoding="utf-8"))

    def words(data):
        out, start = [], None
        text = ""
        for n in data["notes"]:
            start = n["start_beat"] if start is None else start
            text += n["text"].replace("~", "")
            if n["text"].endswith(" "):
                out.append((start, text))
                start, text = None, ""
        return out + ([(start, text)] if text else [])

    plain = song("plain", "Idziemy w góry\nbeautiful evening\nnigdy z tobą, wonderful")
    tagged = song("tagged", "[Zwrotka 1]\nIdziemy w góry\n[EN]\nbeautiful evening\n[PL]\nnigdy z tobą, [EN] wonderful")
    assert words(tagged) == words(plain)
    assert tagged["language"] == plain["language"] == "pl"
    langs = [n["lang"] for n in tagged["notes"]]
    assert set(langs) == {None, "en"} and langs[0] is None and langs[-1] == "en"
    assert {n["lang"] for n in plain["notes"]} == {None}
    english = [n["text"].strip() for n in tagged["notes"] if n["lang"] == "en" and "~" not in n["text"]]
    assert english == ["beau", "ti", "ful", "eve", "ning", "won", "der", "ful"], english


# ------------------------------------------------- mod. PL (0.3.0): from a score

@pytest.fixture
def scored(stages, monkeypatch):
    """The carol of the tests, "sung" as a clean tone."""
    from score_files import carol
    from pipeline.musicxml import read_score
    from pipeline.score_align import lead_line
    path = carol(stages / "carol.xml")
    s = read_score(path)
    y, now = [np.zeros(SR * 2)], 2.0
    for sec in (0, 1, 1):
        for n in lead_line(s.sections[sec], None):
            t = np.arange(int(SR * n.length * 0.5)) / SR
            hz = 220 * 2 ** ((n.pitch + 3) / 12)
            y.append(sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 5)) * 0.3 * np.minimum(1, (t[-1] - t) / 0.03))
        y.append(np.zeros(SR))
    voc = stages / "src" / "sung.wav"
    sf.write(str(voc), np.concatenate(y), SR)
    wav = stages / "src" / "audio.wav"
    monkeypatch.setattr(pipeline_main, "separate_vocals", lambda *a, **k: Stems(vocals=voc, instrumental=wav))

    def no(*a, **k):
        raise AssertionError("the score already gives the times")
    monkeypatch.setattr(pipeline_main, "_align_with_ctc", no)
    lyrics = stages / "lyrics.txt"
    lyrics.write_text("[Zwrotka 1]\nLatem na łące śpiewa wiatrak,\ndołem nad stawem trzcina szumi.\n\n[Refren]\nHej ho, hej ho,\nwoła echo nam.\n",
                      encoding="utf-8")
    out = stages / "out"
    return dict(lyrics_path=str(lyrics), title="Test", artist="Zespół", language="pl", out_dir=str(out), ui_lang="pl",
                score_path=str(path)), out


def _finished(out):
    status = json.loads((out / "_job_status.json").read_text(encoding="utf-8"))
    assert status == {"status": "ok"}, (out / "_process_output.log").read_text(encoding="utf-8")
    return json.loads((out / "song_data.json").read_text(encoding="utf-8")), json.loads((out / "_score.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("transpose", [0, 2])
def test_song_from_a_score_and_a_recording(scored, transpose):
    job, out = scored
    server._run_one(dict(job, url="https://www.youtube.com/watch?v=x", transpose=transpose))
    song, score = _finished(out)
    assert [x["kind"] for x in score["sections"]] == ["verse", "refrain", "refrain"]
    # 220 Hz three semitones up is C4, as written
    assert [n["pitch"] for n in song["notes"][:5]] == [transpose + p for p in (0, 2, 4, 5, 7)]
    first = song["gap_ms"] / 1000 + song["notes"][0]["start_beat"] * 60 / (song["bpm"] * 4)
    assert abs(first - 2.0) < 0.12
    assert "".join(n["text"] for n in song["notes"]).count("Hej ho,") == 2  # the repeated refrain was found
    assert (out / "Zespoł - Test [SCORE].xml").is_file() and (out / "_voice_curve.json").is_file()


def test_song_from_a_score_without_any_recording(scored):
    job, out = scored
    server._run_one(dict(job, url=None, file=None, score_tempo=120))
    song, score = _finished(out)
    assert len(song["notes"]) == 18 + 9 and song["notes"][0]["pitch"] == 0
    first = song["gap_ms"] / 1000 + song["notes"][0]["start_beat"] * 60 / (song["bpm"] * 4)
    assert abs(first - 2.0) < 0.1  # four beats of the metronome
    assert not list(out.glob("*[[]ORG]*"))


def test_a_score_of_another_song_is_not_forced(scored, monkeypatch):
    job, out = scored
    monkeypatch.setattr(pipeline_main, "_align_with_ctc", lambda stems, *a, **k: (_timings("ctc"), stems))
    import voice_curve
    rng = np.random.default_rng(3)
    p = [int(x) * 100 for x in np.repeat(rng.integers(0, 12, 240), 18)]
    monkeypatch.setattr(voice_curve, "measure", lambda *a, **k: {"p": p, "c": [90] * len(p)})
    server._run_one(dict(job, url="https://www.youtube.com/watch?v=x"))
    assert json.loads((out / "_job_status.json").read_text(encoding="utf-8")) == {"status": "ok"}
    assert "Nuty nie pasują do tego nagrania" in (out / "_process_output.log").read_text(encoding="utf-8")
    assert not (out / "_score.json").exists()
