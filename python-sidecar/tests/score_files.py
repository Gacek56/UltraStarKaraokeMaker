"""Small MusicXML scores for the tests (own melody and words)."""
from pathlib import Path

NAMES = {0: ("C", 0), 1: ("C", 1), 2: ("D", 0), 3: ("E", -1), 4: ("E", 0), 5: ("F", 0), 6: ("F", 1), 7: ("G", 0),
         8: ("A", -1), 9: ("A", 0), 10: ("B", -1), 11: ("B", 0)}


def note(pitch, length, lyrics=(), voice=1, chord=False, extra=""):
    if pitch is None:
        return f"<note><rest/><duration>{int(length * 2)}</duration><voice>{voice}</voice></note>"
    step, alter = NAMES[pitch % 12]
    words = "".join(f'<lyric number="{k}"><syllabic>{s}</syllabic><text>{x}</text></lyric>' for k, s, x in lyrics)
    return (f"<note>{'<chord/>' if chord else ''}<pitch><step>{step}</step><alter>{alter}</alter><octave>{4 + pitch // 12}</octave></pitch>"
            f"<duration>{int(length * 2)}</duration><voice>{voice}</voice>{extra}{words}</note>")


def score(*parts, title="Próba"):
    """parts: (name, [content of each measure])"""
    head = "".join(f'<score-part id="P{i}"><part-name>{n}</part-name></score-part>' for i, (n, _) in enumerate(parts))
    body = "".join(
        f'<part id="P{i}">' + "".join(
            f'<measure number="{k + 1}">{"<attributes><divisions>2</divisions></attributes>" if k == 0 else ""}{m}</measure>'
            for k, m in enumerate(ms)) + "</part>" for i, (_, ms) in enumerate(parts))
    return (f'<?xml version="1.0" encoding="UTF-8"?><score-partwise><work><work-title>{title}</work-title></work>'
            f"<part-list>{head}</part-list>{body}</score-partwise>")


REPEAT = '<barline location="right"><repeat direction="backward"/></barline>'
MARK = "<direction><direction-type><rehearsal>{}</rehearsal></direction-type></direction>"

# "-" at the end: the word goes on
VERSE = [(0, 1, "La-", "do-"), (2, .5, "tem", "łem"), (4, .5, "na", "nad"), (5, 1, "łą-", "sta-"), (7, 1, "ce", "wem"),
         (9, .5, "śpie-", "trzci-"), (7, .5, "wa", "na"), (5, .5, "wia-", "szu-"), (4, .5, "trak,", "mi.")]
CHORUS = [(12, 1, "Hej"), (11, .5, "ho,"), (9, .5, "hej"), (7, 1, "ho,"), (9, 1, "wo-"), (5, .5, "ła"), (4, .5, "e-"), (2, .5, "cho"),
          (0, 1.5, "nam.")]


def _lyric(line, word):
    return (line, "begin" if word.endswith("-") else "end", word.rstrip("-"))


def _measures(rows, lines):
    return ["".join(note(p, d, [_lyric(k + 1, w[k]) for k in range(lines)]) for p, d, *w in rows[i:i + 5])
            for i in range(0, len(rows), 5)]


def carol(path: Path) -> Path:
    """A verse of two lines (a repeat) and a refrain, marked by name."""
    v, r = _measures(VERSE, 2), _measures(CHORUS, 1)
    v[0] = MARK.format("Zwrotka") + v[0]
    v[-1] += note(None, 1) + REPEAT
    r[0] = MARK.format("Ref.") + r[0]
    path.write_text(score(("Śpiew", v + r)), encoding="utf-8")
    return path


def sing(sections, line_of, step=0.016, quarter=0.5, noise=0.15, seed=1):
    """A measured curve: sections = (section, key, seconds of silence before)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    p, c, times = [], [], []

    def add(pitch, seconds, conf=90):
        n = round(seconds / step)
        for i in range(n):
            p.append(None if pitch is None else round((pitch + rng.normal(0, noise)) * 100))
            c.append(0 if pitch is None else conf)
    for s, key, silence in sections:
        add(None, silence)
        times.append(len(p) * step)
        last = 0.0
        for n in line_of(s):
            if n.start > last + 1e-6:
                add(None, (n.start - last) * quarter)
            stretch = quarter * (1 + 0.12 * rng.standard_normal())
            seconds = max(0.12, n.length * stretch)
            add(None, 0.03)
            add(n.pitch + key, seconds - 0.03)
            last = n.start + n.length
    add(None, 1)
    return p, c, times
