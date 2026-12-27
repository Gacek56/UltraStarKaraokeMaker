"""
score_song.py - words and notes for the sections found in a recording (mod. PL).

Takes what score_align.py found, puts the right stanza under each verse and
returns lines that the editor and the generator can use: every line has the
notes of every voice, in seconds, in the key and octave of the recording.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

from .lyric_tags import split_languages
from .musicxml import REFRAIN, VERSE, Score, ScoreNote
from .score_align import Found, lead_line, phrases_of, time_map
from .songbook import Block

MAX_LINE = 16  # notes in one line of a song made from the score alone
CTC_TRUST_S = 0.45  # the words may move a note by no more than this
MIN_NOTE_S = 0.06


def syllables_of(text: str, language: str) -> list[str]:
    """Sung syllables of a line; the last one of a word ends with a space."""
    from .syllabify import split_word_syllables
    from .syllabify_pl import is_vowelless

    out: list[str] = []
    pending = ""
    for lang, piece in split_languages(text, None)[0]:
        code = lang or language
        for word in piece.split():
            if not any(c.isalnum() for c in word):
                if out:
                    out[-1] = out[-1].rstrip() + " " + word + " " if word in "–—-" else out[-1].rstrip() + word + " "
                continue
            if code == "pl" and is_vowelless(word) and word.lower() in ("w", "z"):
                pending += word + " "
                continue
            parts = [s for s in split_word_syllables(word, code) if any(c.isalnum() for c in s)] or [word]
            parts[0] = pending + parts[0]
            pending = ""
            out += [*parts[:-1], parts[-1] + " "]
    if pending and out:
        out[-1] += pending
    return out


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower().replace("ł", "l"))
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in text if not unicodedata.combining(c))).strip()


def similar(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, _fold(a), _fold(b)).ratio()


def score_lines(syllables: list[str], line: list[ScoreNote], slots: list[int]) -> list[str]:
    """Text of a stanza written under the notes, cut into lines to sing."""
    ends = {p.last for p in phrases_of(line)}
    pieces: list[tuple[str, bool]] = []  # (text, must end here)
    cur = ""
    for k, syl in enumerate(syllables):
        cur += syl
        n = slots[k] if k < len(slots) else None
        after = slots[k + 1] if k + 1 < len(slots) else None
        if n is None or after is None:
            continue
        if any(e in ends for e in range(n, after)):
            rest = line[after].start - (line[after - 1].start + line[after - 1].length) >= 0.45
            pieces.append((cur, rest))
            cur = ""
    if cur:
        pieces.append((cur, True))
    count = lambda s: len(s.split())  # noqa: E731 - rough, only to join short lines
    out: list[str] = []
    hard = True
    for text, rest in pieces:
        new = text.lstrip()[:1].isupper() and (not out or count(out[-1]) >= 4)
        if out and not hard and not new and count(out[-1]) + count(text) <= MAX_LINE // 2 + 2:
            out[-1] += text
        else:
            out.append(text)
        hard = rest
    return [x.strip() for x in out]


def _slots(line: list[ScoreNote]) -> list[int]:
    """Notes that get a syllable of their own (the others prolong it)."""
    some = [i for i, n in enumerate(line) if any(n.lyrics.values())]
    return some or list(range(len(line)))


def stanzas_of(score: Score, blocks: list[Block] | None, language: str) -> tuple[list[list[str]], list[str]]:
    """(verses, refrain), as lines of text: from the given words, otherwise
    from under the notes."""
    verses: list[list[str]] = []
    refrain: list[str] = []
    for b in blocks or []:
        if b.kind == REFRAIN:
            refrain = refrain or b.lines
        elif b.lines and b.lines not in verses:
            verses.append(b.lines)
    for s in score.sections:
        line = lead_line(s, None)
        slots = _slots(line)
        for text in s.lines:
            lines = score_lines(text, line, slots)
            if s.kind == REFRAIN:
                refrain = refrain or lines
            elif all(similar(" ".join(lines), " ".join(v)) < 0.8 for v in verses):
                verses.append(lines) if not blocks else None
    return verses, refrain


def blocks_from_song(lines: list[str], score: Score, language: str) -> list[Block]:
    """The lines of a finished song as verses and refrains."""
    refrain = " ".join(x for s in score.sections if s.kind == REFRAIN for t in s.lines[:1] for x in ["".join(t)])
    ref_words = _fold(refrain)
    out: list[Block] = []
    for text in lines:
        words = _fold(text)
        is_ref = bool(ref_words) and len(words) > 3 and (
            words in ref_words or max((m.size for m in difflib.SequenceMatcher(None, words, ref_words).get_matching_blocks()), default=0) >= 0.7 * len(words))
        kind = REFRAIN if is_ref else VERSE
        if out and out[-1].kind == kind and not (kind == REFRAIN and text in out[-1].lines):
            out[-1].lines.append(text)
        else:
            out.append(Block(kind, [text]))
    # a verse twice as long as the music is two verses, one after the other
    verse = next((s for s in score.sections if s.kind == VERSE), None)
    room = len(_slots(lead_line(verse, None))) if verse else 0
    cut: list[Block] = []
    for b in out:
        if b.kind != VERSE or not room:
            cut.append(b)
            continue
        cur: list[str] = []
        size = 0
        for x in b.lines:
            n = len(syllables_of(x, language))
            if cur and size + n > room * 1.25:
                cut.append(Block(VERSE, cur))
                cur, size = [], 0
            cur.append(x)
            size += n
        cut.append(Block(VERSE, cur))
    return cut


def place_words(lines: list[str], line: list[ScoreNote], language: str) -> tuple[list[tuple[int, str]], bool]:
    """
    ([(line of the text, syllable)] for every note, fits). "~" = the syllable
    goes on. When the numbers differ, every line keeps to its own phrases.
    """
    slots = _slots(line)
    rows = [syllables_of(x, language) for x in lines]
    total = sum(map(len, rows))
    out: list[tuple[int, str]] = [(-1, "~")] * len(line)
    if total == len(slots):
        k = 0
        for li, row in enumerate(rows):
            for syl in row:
                out[slots[k]] = (li, syl)
                k += 1
        fits = True
    else:
        fits = False
        ends = [sum(1 for s in slots if s <= p.last) for p in phrases_of(line)]
        at, done = 0, 0
        for li, row in enumerate(rows):
            done += len(row)
            want = done / max(1, total) * len(slots)
            to = len(slots) if li == len(rows) - 1 else min((e for e in ends if e > at), key=lambda e: abs(e - want), default=len(slots))
            mine = slots[at:to]
            at = max(at, to)
            if not mine:
                continue
            for i, syl in enumerate(row):
                if i < len(mine):
                    out[mine[i]] = (li, syl)
                else:  # too many words: the last note takes the rest
                    out[mine[-1]] = (li, out[mine[-1]][1] + syl)
    last = 0
    for i, (li, syl) in enumerate(out):
        if li < 0:
            out[i] = (last, "~")
        last = out[i][0]
    # the space that ends a word goes to the end of its last "~"
    for i in range(len(out) - 1):
        if out[i + 1][1].startswith("~") and out[i][1].endswith(" "):
            out[i] = (out[i][0], out[i][1].rstrip())
            out[i + 1] = (out[i + 1][0], "~ ")
    return out, fits


# ------------------------------------------------------------------- the words

class Words:
    """The recognised letters of the recording (ctc_align.py): which stanza is
    sung, and when each syllable starts."""

    def __init__(self, emissions, frame_s: float, dictionary: dict, language: str):
        self.em, self.frame_s, self.dictionary, self.language = emissions, frame_s, dictionary, language

    @classmethod
    def listen(cls, vocals, language: str, device: str) -> "Words":
        import whisperx

        from .ctc_align import STAR_LOGP, compute_emissions, ctc_model_for
        model, dictionary = ctc_model_for(language, device)
        em, frame_s = compute_emissions(model, whisperx.load_audio(str(vocals)), device)
        em[:, dictionary["*"]] = STAR_LOGP
        return cls(em, frame_s, dictionary, language)

    def _align(self, words: list[str], t0: float, t1: float):
        from .ctc_align import SEP_KEY, _align_block, tokenize_words
        tokens, unmapped = tokenize_words(words, self.dictionary, self.language)
        if unmapped > 0.3 or not any(tokens):
            return None
        ends = [False] * (len(words) - 1) + [True]
        res = _align_block(self.em, self.frame_s, max(0.0, t0), t1, tokens, ends,
                           self.dictionary.get("*"), self.dictionary["-"], self.dictionary.get(SEP_KEY))
        return res and (res, tokens)

    def score(self, lines: list[str], t0: float, t1: float) -> float:
        """How much the singing sounds like these words (0-1)."""
        words = " ".join(lines).split()
        res = self._align(words, t0 - 0.3, t1 + 0.3) if words else None
        if not res:
            return 0.0
        got = [w for w in res[0][0] if w is not None]
        return sum(w[2] for w in got) / len(words) if got else 0.0

    def syllable_starts(self, text: str, t0: float, t1: float) -> list[float] | None:
        """Start of every syllable of syllables_of(text)."""
        from .ctc_align import syllable_starts
        from .syllabify import split_word_syllables
        from .syllabify_pl import is_vowelless
        words = [w for _, piece in split_languages(text, None)[0] for w in piece.split() if any(c.isalnum() for c in w)]
        res = self._align(words, t0, t1) if words else None
        if not res:
            return None
        (times, letters), _ = res
        out: list[float] = []
        for word, when, letter in zip(words, times, letters):
            if self.language == "pl" and is_vowelless(word) and word.lower() in ("w", "z"):
                continue
            if when is None:
                return None
            parts = [s for s in split_word_syllables(word, self.language) if any(c.isalnum() for c in s)] or [word]
            starts = syllable_starts(parts, letter, self.dictionary, self.language) if letter else None
            if starts is None or len(starts) != len(parts):
                starts = [when[0] + (when[1] - when[0]) * k / len(parts) for k in range(len(parts))]
            out += [when[0], *starts[1:]]
        return out


def _choose(found: list[Found], score: Score, verses: list[list[str]], words: Words | None,
            chosen: dict[int, int]) -> dict[int, tuple[int, str]]:
    """Stanza of every sung verse: (index or -1, how it was found)."""
    out: dict[int, tuple[int, str]] = {}
    turn = 0
    for i, f in enumerate(found):
        if score.sections[f.section].kind != VERSE:
            continue
        if i in chosen:
            out[i] = (chosen[i] if chosen[i] < len(verses) else -1, "user")
            turn = chosen[i] + 1
            continue
        if words is not None and len(verses) > 1:
            try:
                rank = sorted(((words.score(v, f.start, f.end), -k) for k, v in enumerate(verses)), reverse=True)
                if rank[0][0] > rank[1][0] + 0.04:
                    out[i] = (-rank[0][1], "heard")
                    turn = -rank[0][1] + 1
                    continue
            except Exception as e:  # noqa: BLE001 - only a better guess
                print(f"[score] stanza: {e!r}")
        out[i] = (turn, "order") if turn < len(verses) else (-1, "missing")
        turn += 1
    return out


def _refine(times: list[tuple[float, float]], place: list[tuple[int, str]], lines: list[str], words: Words) -> list[tuple[float, float]]:
    """Moves the notes to where their syllables are heard."""
    out = [list(t) for t in times]
    for li, text in enumerate(lines):
        mine = [i for i, (k, syl) in enumerate(place) if k == li and not syl.startswith("~")]
        if len(mine) < 2:
            continue
        a = times[mine[0]][0] - 0.4
        b = times[mine[-1]][1] + 0.4
        if mine[0] > 0:
            a = max(a, times[mine[0] - 1][0] + 0.05)
        try:
            starts = words.syllable_starts(text, a, b)
        except Exception as e:  # noqa: BLE001
            print(f"[score] words: {e!r}")
            starts = None
        if starts is None or len(starts) != len(mine):
            continue
        for i, s in zip(mine, starts):
            if abs(s - times[i][0]) <= CTC_TRUST_S:
                old = out[i][0]
                out[i][0] = s
                if i > 0 and abs(out[i - 1][1] - old) < 0.02:
                    out[i - 1][1] = s
    for i in range(len(out)):  # in order, none of them empty
        if i and out[i][0] < out[i - 1][0] + MIN_NOTE_S:
            out[i][0] = out[i - 1][0] + MIN_NOTE_S
        if i:
            out[i - 1][1] = min(out[i - 1][1], out[i][0])
        out[i][1] = max(out[i][1], out[i][0] + MIN_NOTE_S)
    return [(a, b) for a, b in out]


def build(score: Score, found: list[Found], blocks: list[Block] | None, language: str,
          voice: str | None = None, words: Words | None = None, chosen: dict[int, int] | None = None) -> dict:
    """{"sections": [...], "lines": [...], "stanzas": [...]} for the interface."""
    verses, refrain = stanzas_of(score, blocks, language)
    pick = _choose(found, score, verses, words, chosen or {})
    sections, out = [], []
    for i, f in enumerate(found):
        s = score.sections[f.section]
        line = lead_line(s, voice)
        stanza, how = pick.get(i, (0, "refrain"))
        text = (refrain if s.kind == REFRAIN else verses[stanza] if 0 <= stanza < len(verses) else [])
        under = next((t for t in s.lines), None)
        if not text and s.kind == REFRAIN and under:
            text = score_lines(under, line, _slots(line))
        missing = not text
        if missing:  # the music is known, the words are not
            groups = phrases_of(line)
            place = [(k, "~ " if j == p.last else "~") for k, p in enumerate(groups) for j in range(p.first, p.last + 1)]
            text = ["~"] * len(groups)
            fits = True
        else:
            place, fits = place_words(text, line, language)
        times = _refine(f.times, place, text, words) if words is not None and not missing else f.times
        octave = f.phrases[0].octave if f.phrases else f.key
        at = time_map(line, times)
        sections.append({"kind": s.kind, "src": f.section, "stanza": stanza if s.kind == VERSE else None, "how": how,
                         "t0": round(times[0][0], 3), "t1": round(times[-1][1], 3), "key": f.key, "octave": octave})
        for li in range(len(text)):
            mine = [k for k, (x, _) in enumerate(place) if x == li]
            if not mine:
                continue
            a, b = mine[0], mine[-1]
            lead = [[round(times[k][0], 3), round(times[k][1], 3), line[k].pitch + octave, place[k][1]] for k in mine]
            q0, q1 = line[a].start - 1e-6, line[b].start + line[b].length + 1e-6
            nxt = line[b + 1].start if b + 1 < len(line) else s.length + 1
            voices = {}
            for vid, notes in s.notes.items():
                rows = []
                for n in notes:
                    if not (q0 <= n.start < max(q1, nxt) - 2e-6):
                        continue
                    k = next((j for j in mine if abs(line[j].start - n.start) < 1e-6), None)
                    if k is not None and (abs(line[k].length - n.length) < 1e-6 or vid == voice):
                        t0, t1 = times[k]
                    else:
                        t0, t1 = at(n.start), at(n.start + n.length)
                    rows.append([round(t0, 3), round(max(t1, t0 + MIN_NOTE_S), 3), n.pitch + octave,
                                 place[k][1] if k is not None else "~"])
                if rows:
                    voices[vid] = rows
            cost = [p for p in f.phrases if p.last >= a and p.first <= b]
            fit = sum(p.fit * (p.last - p.first + 1) for p in cost) / max(1, sum(p.last - p.first + 1 for p in cost))
            out.append({"section": i, "from": a, "text": "" if missing else text[li], "t0": lead[0][0], "t1": lead[-1][1],
                        "fit": round(fit, 2), "sure": bool(cost) and all(p.sure for p in cost), "fits": fits,
                        "missing": missing, "lead": lead, "voices": voices})
    return {"sections": sections, "lines": out, "stanzas": verses, "refrain": refrain}
