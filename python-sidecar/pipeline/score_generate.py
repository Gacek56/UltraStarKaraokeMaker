"""
score_generate.py - a new song made from a score (mod. PL): with a recording
(words and pitches from the score, times from the singing) or without one
(times from the tempo of the score, sound from score_audio.py).
"""
from __future__ import annotations

from pathlib import Path

from .align import WordTiming
from .musicxml import REFRAIN, VERSE, Score
from .score_align import BELONGS, Found, align, lead_line, phrases_of
from .score_song import Words, build
from .songbook import Block, parse_songbook
from .ultrastar_writer import Note

SOURCE_SCORE = "score"
DEFAULT_TEMPO = 100.0
LEAD_IN_BEATS = 4
PAUSE = 2.0  # quarter notes between sections


def times_from_tempo(score: Score, blocks: list[Block], tempo: float, voice: str | None) -> list[Found]:
    """The sections in the order of the words, played by the metronome."""
    q = 60.0 / tempo
    verse = next((i for i, s in enumerate(score.sections) if s.kind == VERSE), 0)
    refrain = next((i for i, s in enumerate(score.sections) if s.kind == REFRAIN), None)
    # every part of a longer score once, when there are no words to follow
    order = [refrain if b.kind == REFRAIN and refrain is not None else verse for b in blocks] or list(range(len(score.sections)))
    if len(score.sections) > 2:
        order = list(range(len(score.sections)))
    at = LEAD_IN_BEATS * q
    out = []
    for s in order:
        line = lead_line(score.sections[s], voice)
        if not line:
            continue
        f = Found(s, 0, [(at + n.start * q, at + (n.start + n.length) * q) for n in line], phrases_of(line))
        for p in f.phrases:
            p.start, p.end = f.times[p.first][0], f.times[p.last][1]
        out.append(f)
        at += (score.sections[s].length + PAUSE) * q
    return out


def fit_recording(score: Score, curve: dict, step: float, blocks: list[Block] | None, language: str,
                  voice: str | None = None, words: Words | None = None, chosen: dict[int, int] | None = None,
                  pins: list | None = None) -> dict:
    found, quarter, explained = align(score, curve["p"], curve["c"], step, voice, pins)
    result = build(score, found, blocks, language, voice, words, chosen)
    result["quarter"] = round(quarter, 4)
    summary(result, curve, step)
    if explained < BELONGS:  # another song, or no melody at all
        result["match"] = 0.0
    return result


def summary(result: dict, curve: dict, step: float) -> dict:
    """Adds the share of sure lines and the singing that no line explains."""
    lines = result["lines"]
    result["match"] = round(sum(x["sure"] for x in lines) / len(lines), 2) if lines else 0.0
    spans = sorted((x["t0"], x["t1"]) for x in lines)
    holes, last = [], 0.0
    end = len(curve["p"]) * step
    for a, b in [*spans, (end, end)]:
        if a - last > 3:
            i, k = int(last / step), int(a / step)
            sung = [j for j in range(i, min(k, len(curve["p"]))) if curve["p"][j] is not None and curve["c"][j] >= 55]
            if len(sung) * step >= 3:
                holes.append([round(sung[0] * step, 1), round(sung[-1] * step, 1)])
        last = max(last, b)
    result["other"] = holes
    return result


def word_timings(result: dict) -> list[WordTiming]:
    """The lines as the rest of the generator knows them."""
    out: list[WordTiming] = []
    for line in result["lines"]:
        first = len(out)
        cur, starts, begin, end = "", [], None, 0.0
        for t0, t1, _, syl in line["lead"]:
            if begin is None:
                begin = t0
            end = t1
            if not syl.startswith("~"):
                cur += syl
                starts.append(t0)
            if syl.endswith(" ") or syl is line["lead"][-1][3]:
                if cur.strip():
                    out.append(WordTiming(cur.strip(), begin, end, line["fit"], source=SOURCE_SCORE, syllable_starts=starts))
                cur, starts, begin = "", [], None
        if cur.strip() and begin is not None:
            out.append(WordTiming(cur.strip(), begin, end, line["fit"], source=SOURCE_SCORE, syllable_starts=starts))
        if len(out) > first:
            out[-1].is_line_end = True
    return out


def song_notes(result: dict, grid, gap_ms: float, lead: str | None = None, second: str | None = None) -> tuple[list[Note], list[int]]:
    """Notes of the song, and the ends of its lines. `second`: a duet."""
    notes: list[Note] = []
    breaks: list[int] = []
    for line in result["lines"]:
        rows = [(1, line["voices"].get(lead) or line["lead"])]
        if second and line["voices"].get(second):
            rows.append((2, line["voices"][second]))
        for singer, row in rows:
            for t0, t1, pitch, syl in row:
                a = grid.seconds_to_beat(t0, gap_ms)
                b = max(a + 1, grid.seconds_to_beat(t1, gap_ms))
                mine = [n for n in notes[-2:] if n.singer == (singer if second else 0)]
                if mine and mine[-1].start_beat + mine[-1].duration_beats > a:
                    mine[-1].duration_beats = max(1, a - mine[-1].start_beat)
                    a = max(a, mine[-1].start_beat + 1)
                    b = max(b, a + 1)
                notes.append(Note(a, b - a, pitch, syl, source=SOURCE_SCORE if line["sure"] else "ctc_low",
                                  score=None if line["sure"] else line["fit"], singer=singer if second else 0))
            # each singer has a block of his own in the .txt, with its line ends
            breaks.append(len(notes) - 1)
    return notes, breaks


def backing(score: Score, found: list[Found], tempo: float, voice: str | None, wav: Path, melody: Path) -> float:
    """Writes the whole track and the melody alone; returns the length."""
    from .score_audio import render, write_wav
    q = 60.0 / tempo
    whole, solo = [], []
    end = 0.0
    for f in found:
        s = score.sections[f.section]
        at = f.times[0][0] - lead_line(s, voice)[0].start * q
        for n in lead_line(s, voice):
            row = (at + n.start * q, at + (n.start + n.length) * q, n.pitch)
            whole.append((*row, 0.30))
            solo.append((*row, 0.5))
        for vid, ns in s.notes.items():
            if vid != voice:
                whole += [(at + n.start * q, at + (n.start + n.length) * q, n.pitch, 0.16) for n in ns]
        whole += [(at + a * q, at + (a + b) * q, p, 0.16) for a, b, p in s.chords]
        end = max(end, at + s.length * q)
    end += 1.5
    write_wav(wav, render(whole, end, [k * q for k in range(LEAD_IN_BEATS)]))
    write_wav(melody, render(solo, end))
    return end


def blocks_of(text: str) -> list[Block]:
    return parse_songbook(text)
