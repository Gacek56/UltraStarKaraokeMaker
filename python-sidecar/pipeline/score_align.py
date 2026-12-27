"""
score_align.py - finds the notes of a score in a recording (mod. PL).

The recording is the measured voice curve (voice_curve.py). A singer slows
down, waits between phrases, repeats the refrain, leaves a verse out and may
change the key in the middle. So the search is one path through the song:

    silence / other -> any section -> its phrases, in order, with free pauses
    between them -> silence / other -> any section -> ...

Each section has a key of its own. The octave is ignored while searching (men
and women sing the same notes an octave apart, and in a duet the measurement
jumps between them) and is found afterwards, phrase by phrase.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from .musicxml import Score, ScoreNote, Section

FRAME_S = 0.048
CLIP = 3.0  # semitones: a wrong note cannot cost more than this
UNVOICED = 0.8  # a frame without voice inside a note (consonants)
VOICE_IN_GAP = 1.05  # a frame of singing that no note explains
SECTION_COST = 6.0
KEY_CHANGE = 4.0
MIN_PHRASE_NOTES = 4
LENGTHS = 14  # tried lengths of each note
SHORTEST, LONGEST = 0.45, 2.1  # of the written length
TEMPI = (0.30, 0.37, 0.45, 0.55, 0.67, 0.82, 1.0, 1.25)  # seconds per quarter note
GOOD = 0.85  # average cost of a phrase
# How much of the singing the score explains. Any melody can be bent to follow
# another one a little: measured on a real recording, the right score explains
# 0.41 and the same score with its notes shuffled 0.02-0.07 (another song 0.06).
BELONGS = 0.15


@dataclass
class Phrase:
    first: int  # notes of the section
    last: int
    start: float = 0.0
    end: float = 0.0
    cost: float = 0.0
    octave: int = 0  # semitones to add to the written notes, key included

    @property
    def fit(self) -> float:
        """1 = every note matches, 0 = it could be anything."""
        return float(np.clip((1.5 - self.cost) / 1.2, 0, 1))

    @property
    def sure(self) -> bool:
        return self.cost < GOOD


@dataclass
class Found:
    section: int
    key: int  # semitones, -5..6
    times: list[tuple[float, float]]  # of every note of the lead line
    phrases: list[Phrase] = field(default_factory=list)

    @property
    def start(self) -> float:
        return self.times[0][0]

    @property
    def end(self) -> float:
        return self.times[-1][1]


def lead_line(section: Section, voice: str | None) -> list[ScoreNote]:
    """The chosen voice; where it is silent, the first one that sings."""
    order = sorted(section.notes, key=lambda v: v != voice)
    if not order:
        return []
    out = list(section.notes[order[0]])
    for v in order[1:]:
        for n in section.notes[v]:
            # half a bar of silence is a rest, not another singer
            if all(n.start >= o.start + o.length - 1e-6 + 2 or n.start + n.length <= o.start - 2 + 1e-6 for o in out):
                out.append(n)
    out.sort(key=lambda n: n.start)
    # one singer: a note ends where the next one begins
    for a, b in zip(out, out[1:]):
        a.length = min(a.length, max(0.05, b.start - a.start))
    return out


def phrases_of(line: list[ScoreNote]) -> list[Phrase]:
    out: list[Phrase] = []
    first = 0
    for i, n in enumerate(line):
        last = i == len(line) - 1
        size = i - first + 1
        text = next((x for x in n.lyrics.values() if x), "")
        rest = not last and line[i + 1].start - (n.start + n.length) >= 0.45
        stop = bool(re.search(r"[,.;:!?…]\W*$", text.strip()))
        wordless = not any(any(x.lyrics.values()) for x in line[first:i + 1])
        if last or (size >= MIN_PHRASE_NOTES and (rest or stop or (wordless and size >= 8))):
            out.append(Phrase(first, i))
            first = i + 1
    if len(out) > 1 and out[-1].last - out[-1].first + 1 < MIN_PHRASE_NOTES:
        tail = out.pop()
        out[-1].last = tail.last
    return out


def frames_of(p: list, c: list, step: float) -> tuple[np.ndarray, np.ndarray]:
    """Curve in frames of FRAME_S: pitch (NaN = silence) and confidence."""
    pitch = np.array([np.nan if x is None else x / 100 for x in p], dtype=float)
    conf = np.array(c, dtype=float) / 100
    k = max(1, round(FRAME_S / step))
    n = -(-len(pitch) // k)
    pad = n * k - len(pitch)
    pitch = np.concatenate([pitch, np.full(pad, np.nan)]).reshape(n, k)
    conf = np.concatenate([conf, np.zeros(pad)]).reshape(n, k)
    out = np.full(n, np.nan)
    some = ~np.isnan(pitch).all(axis=1)
    if some.any():
        out[some] = np.nanmedian(pitch[some], axis=1)
    return out, conf.max(axis=1, initial=0) if n else np.zeros(0)


def _costs(pitch: np.ndarray, conf: np.ndarray) -> np.ndarray:
    """[13, T + 1] summed cost: rows 0-11 = a note of that pitch class, 12 = no note."""
    voiced = ~np.isnan(pitch)
    p = np.where(voiced, pitch, 0.0)
    rows = np.empty((13, len(pitch)))
    trust = np.clip(0.5 + conf * 0.6, 0.5, 1.0)
    for k in range(12):
        away = np.minimum(np.abs((p - k + 6) % 12 - 6), CLIP)
        rows[k] = np.where(voiced, np.maximum(0, away - 0.2) * trust, UNVOICED)
    rows[12] = np.where(voiced & (conf >= 0.55), VOICE_IN_GAP, 0.0)
    return np.concatenate([np.zeros((13, 1)), np.cumsum(rows, axis=1)], axis=1)


@dataclass
class _Net:
    pitch: np.ndarray
    length: np.ndarray  # quarter notes
    phrase_start: np.ndarray
    phrase_end: np.ndarray
    first: np.ndarray  # first note of each section
    last: np.ndarray
    section: np.ndarray


def _net(lines: list[list[ScoreNote]], phrases: list[list[Phrase]]) -> _Net:
    pitch, length, ps, pe, first, last, sec = [], [], [], [], [], [], []
    for s, line in enumerate(lines):
        first.append(len(pitch))
        starts, ends = {p.first for p in phrases[s]}, {p.last for p in phrases[s]}
        for i, n in enumerate(line):
            pitch.append(n.pitch)
            # the written rest belongs to the pause that the search measures
            length.append(max(0.2, n.length))
            ps.append(i in starts)
            pe.append(i in ends)
            sec.append(s)
        last.append(len(pitch) - 1)
    return _Net(np.array(pitch), np.array(length), np.array(ps), np.array(pe), np.array(first), np.array(last), np.array(sec))


def _search(cum: np.ndarray, net: _Net, quarter: float, pins: list[tuple[int, int]] | None = None):
    """Viterbi over note ends. Returns (cost, [(note, key, from, to)])."""
    T = cum.shape[1] - 1
    N, K = len(net.pitch), 12
    expected = net.length * quarter / FRAME_S
    L = np.empty((N, LENGTHS), dtype=int)
    for i, e in enumerate(expected):
        lo, hi = max(2, round(e * SHORTEST)), max(4, round(e * LONGEST) + 1)
        L[i] = np.unique(np.round(np.linspace(lo, hi, LENGTHS)).astype(int))[-1]
        u = np.unique(np.round(np.linspace(lo, hi, LENGTHS)).astype(int))
        L[i, :len(u)] = u
    ratio = np.log2(L / np.maximum(expected, 1e-6)[:, None])
    late = np.where(net.phrase_end[:, None] & (ratio > 0), 0.25, 1.0)  # the last note is often held
    stretch = 1.1 * np.maximum(expected, 3)[:, None] * ratio ** 2 * late * 0.5
    row = (net.pitch[:, None] + np.arange(K)[None, :]) % 12  # [N, K]

    inf = 1e18
    enter = np.full((T + 1, N, K), inf)  # best cost of being about to start note n
    came = np.zeros((T + 1, N, K), dtype=np.int32)  # frame where the previous note ended
    done = np.full((N, K), inf)
    length = np.zeros((T + 1, N, K), dtype=np.int16)
    # between sections: best over everything that ended, per key
    outside = np.zeros(K)
    out_from = np.zeros((T + 1, K), dtype=np.int32)  # frame since which we are outside
    out_note = np.full((T + 1, K), -1, dtype=np.int32)
    out_key = np.tile(np.arange(K), (T + 1, 1))
    gap = np.full((N, K), inf)
    gap_from = np.zeros((N, K), dtype=np.int32)
    idx = np.arange(N)
    turn = np.minimum((np.arange(K)[:, None] - np.arange(K)[None, :]) % 12, (np.arange(K)[None, :] - np.arange(K)[:, None]) % 12)
    change = np.where(turn == 0, 0.0, np.where(turn <= 2, KEY_CHANGE, 3 * KEY_CHANGE))  # [from, to]
    follows = net.phrase_start.copy()
    follows[net.first] = False
    pinned = {f: n for n, f in pins or []}
    no_cross = np.array(sorted(pinned))

    for e in range(T + 1):
        if e > 0:
            quiet = cum[12, e] - cum[12, e - 1]
            outside = outside + quiet
            out_from[e], out_note[e], out_key[e] = out_from[e - 1], out_note[e - 1], out_key[e - 1]
            gap = gap + quiet
            # notes that end here
            s = e - L  # [N, LEN]
            ok = s >= 0
            if no_cross.size:
                before = np.searchsorted(no_cross, e, side="left")
                if before:
                    ok &= s >= no_cross[before - 1]
            s0 = np.where(ok, s, 0)
            prev = enter[s0, idx[:, None]]  # [N, LEN, K]
            seg = cum[row, e][:, None, :] - cum[row[:, None, :], s0[:, :, None]]
            total = prev + seg + stretch[:, :, None]
            total[~ok] = inf
            best = total.argmin(axis=1)
            done = np.take_along_axis(total, best[:, None, :], axis=1)[:, 0, :]
            length[e] = np.take_along_axis(L, best, axis=1)
            # out of a section
            ends = done[net.last]  # [S, K]
            sec = ends.argmin(axis=0)
            e_cost = ends[sec, np.arange(K)]
            via = e_cost[:, None] + change  # [from, to]
            frm = via.argmin(axis=0)
            better = via[frm, np.arange(K)] < outside
            outside = np.where(better, via[frm, np.arange(K)], outside)
            out_from[e] = np.where(better, e, out_from[e])
            out_note[e] = np.where(better, net.last[sec[frm]], out_note[e])
            out_key[e] = np.where(better, frm, out_key[e])
            # to the next phrase, with a pause
            into = np.vstack([np.full((1, K), inf), done[:-1]])
            take = follows[:, None] & (into < gap)
            gap = np.where(take, into, gap)
            gap_from = np.where(take, e, gap_from)
        else:
            into = np.full((N, K), inf)
        now = np.where(follows[:, None], gap, into)
        came[e] = np.where(follows[:, None], gap_from, e)
        now[net.first] = outside + SECTION_COST
        came[e][net.first] = -1
        if e in pinned:
            # the user says: this note starts here
            keep = now[pinned[e]].copy()
            if keep.min() >= inf / 2:
                keep = outside + 4 * SECTION_COST
                came[e][pinned[e]] = -1
            now[:] = inf
            now[pinned[e]] = keep
            outside = np.full(K, inf)
            gap = np.full((N, K), inf)
        enter[e] = now

    path = []
    k = int(outside.argmin())
    cost = float(outside[k])
    e = T
    while True:
        n = int(out_note[e, k])
        if n < 0:
            break
        end, k = int(out_from[e, k]), int(out_key[e, k])
        while True:
            start = end - int(length[end, n, k])
            path.append((n, k, start, end))
            prev = int(came[start, n, k])
            if prev < 0:
                e = start
                break
            n, end = n - 1, prev
    path.reverse()
    return cost, path


def align(score: Score, p: list, c: list, step: float, voice: str | None = None,
          pins: list[tuple[int, int, float]] | None = None) -> tuple[list[Found], float, float]:
    """
    Sections of the score found in the recording, in time order, seconds per
    quarter note, and the share of the singing they explain (see BELONGS). `pins`: (section, note, seconds) - a phrase the user
    placed by hand.
    """
    lines = [lead_line(s, voice) for s in score.sections]
    phrases = [phrases_of(line) for line in lines]
    pitch, conf = frames_of(p, c, step)
    if not len(pitch) or not any(lines) or np.isnan(pitch).all():
        return [], 0.5, 0.0
    net = _net(lines, phrases)
    cum = _costs(pitch, conf)
    fixed = [(int(net.first[s]) + n, min(len(pitch) - 1, max(0, round(at / FRAME_S)))) for s, n, at in pins or []]
    quarter = min((_search(cum, net, q)[0], q) for q in TEMPI)[1]
    # refined around the best one
    fine = [(*_search(cum, net, quarter * f, fixed), quarter * f) for f in (0.9, 1.0, 1.1)]
    cost, path, quarter = min(fine, key=lambda x: x[0])
    explained = 1 - cost / max(1e-6, float(cum[12, -1]))

    found: list[Found] = []
    for n, k, a, b in path:
        s = int(net.section[n])
        i = n - int(net.first[s])
        if i == 0 or not found or found[-1].section != s or len(found[-1].times) != i:
            # a pinned phrase may start in the middle of a section
            found.append(Found(s, (k + 5) % 12 - 5, [(a * FRAME_S, a * FRAME_S)] * i))
        found[-1].times.append((a * FRAME_S, b * FRAME_S))
    for f in found:
        _finish(f, lines[f.section], phrases[f.section], p, c, step)
    return found, quarter, float(explained)


def _finish(f: Found, line: list[ScoreNote], phrases: list[Phrase], p: list, c: list, step: float) -> None:
    """Exact borders of the notes, how well each phrase fits, and its octave."""
    pitch = np.array([np.nan if x is None else x / 100 for x in p], dtype=float)
    conf = np.array(c, dtype=float) / 100
    times = [list(x) for x in f.times]

    def away(a: int, b: int, target: int) -> np.ndarray:
        x = pitch[a:b]
        return np.where(np.isnan(x), UNVOICED, np.minimum(np.abs((np.nan_to_num(x) - target + 6) % 12 - 6), CLIP))

    for i in range(len(line) - 1):
        a, b = times[i], times[i + 1]
        if abs(a[1] - b[0]) > 1e-6:
            continue
        at = round(a[1] / step)
        lo = max(round(a[0] / step) + 3, at - 6)
        hi = min(round(b[1] / step) - 3, at + 6)
        if hi <= lo:
            continue
        x, y = line[i].pitch + f.key, line[i + 1].pitch + f.key
        if (x - y) % 12:
            left = np.concatenate([[0], np.cumsum(away(lo, hi, x))])
            right = np.concatenate([[0], np.cumsum(away(lo, hi, y))])
            best = lo + int(np.argmin(left + right[-1] - right))
        else:  # the same note twice: the consonant between them is the weakest
            w = np.where(np.isnan(pitch[lo:hi]), 0, conf[lo:hi])
            best = lo + int(np.argmin(w + 0.004 * np.abs(np.arange(lo, hi) - at)))
        a[1] = b[0] = best * step
    # a phrase starts with the voice, not with the breath before it
    for ph in phrases:
        t = times[ph.first]
        i, end = round(t[0] / step), round(t[1] / step)
        k = i
        while k < min(end - 3, len(pitch)) and np.isnan(pitch[k]):
            k += 1
        if k < min(end - 3, len(pitch)):
            t[0] = max(t[0], (k - 2) * step)
    f.times = [(float(a), float(b)) for a, b in times]

    f.phrases = []
    for ph in phrases:
        total, frames, votes = 0.0, 0, []
        for i in range(ph.first, ph.last + 1):
            a, b = round(f.times[i][0] / step), min(len(pitch), round(f.times[i][1] / step))
            if b <= a:
                continue
            target = line[i].pitch + f.key
            total += float(away(a, b, target).sum())
            frames += b - a
            x = pitch[a:b]
            near = ~np.isnan(x) & (conf[a:b] >= 0.55) & (np.abs((np.nan_to_num(x) - target + 6) % 12 - 6) < 1.5)
            votes += [int(v) for v in np.round((x[near] - target) / 12)]
        octave = 12 * int(np.bincount(np.array(votes) + 20).argmax() - 20) if votes else 0
        f.phrases.append(Phrase(ph.first, ph.last, f.times[ph.first][0], f.times[ph.last][1],
                                total / max(1, frames), f.key + octave))
    # In a duet the measurement jumps between the two singers: a section stays
    # with the one that is heard for longer.
    weight: dict[int, float] = {}
    for ph in f.phrases:
        weight[ph.octave] = weight.get(ph.octave, 0) + (ph.end - ph.start)
    if weight:
        octave = max(weight, key=lambda k: weight[k])
        for ph in f.phrases:
            ph.octave = octave


def time_map(line: list[ScoreNote], times: list[tuple[float, float]]):
    """Quarter note of the section -> seconds, for the voices beside the lead."""
    q, s = [], []
    for n, (a, b) in zip(line, times):
        if b <= a:
            continue
        for x, y in ((n.start, a), (n.start + n.length, b)):
            if q and x <= q[-1] + 1e-6:
                continue
            q.append(x)
            s.append(max(y, s[-1] if s else y))
    if len(q) < 2:
        return lambda x: float(times[0][0]) if times else 0.0
    pace = (s[-1] - s[0]) / (q[-1] - q[0])

    def at(x: float) -> float:
        if x <= q[0]:
            return s[0] - (q[0] - x) * pace
        if x >= q[-1]:
            return s[-1] + (x - q[-1]) * pace
        return float(np.interp(x, q, s))
    return at
