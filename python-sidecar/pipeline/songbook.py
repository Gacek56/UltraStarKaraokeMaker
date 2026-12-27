"""
songbook.py - words of a song as songbooks write them (mod. PL).

"1. ...", "Refren: ...", "Ref." and "*" become verses with headers that the
lyrics field knows ("[Zwrotka 1]", "[Refren]"), one sung phrase per line.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .lyric_tags import is_header

VERSE, REFRAIN = "verse", "refrain"
_NUMBER = re.compile(r"^\s*(\d{1,2})\s*[.)]\s+")
_REF_FULL = re.compile(r"^\s*(?:ref(?:ren|rain|rão|r)?|chorus)\s*[.:]\s*(?=\S)", re.I)
_REF_ONLY = re.compile(r"^\s*[\[(]?\s*(?:ref(?:ren|rain|rão|r)?|chorus)\s*[.:]*\s*(?:\.\.\.|…)?\s*[\])]?\s*$", re.I)
_REF_TAIL = re.compile(r"\s+[\[(]?\s*(?:Ref(?:ren|rain|rão|r)?|REF)\s*\.?\s*(?:\.\.\.|…)?\s*[\])]?\s*$")
_REF_HEADER = re.compile(r"^\[\s*(?:refren|chorus|refrain|refrão|hook)", re.I)


@dataclass
class Block:
    kind: str
    lines: list[str]


def decode(data: bytes) -> str:
    """UTF-8, or the older encodings of Polish files."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    # In ISO 8859-2 the letters "ąśź" lie where Windows-1250 has none of them,
    # and its codes for the Windows ones are control characters.
    win, iso = data.decode("cp1250", errors="replace"), data.decode("iso8859_2", errors="replace")
    odd = lambda s: sum(1 for c in s if "\x80" <= c < "\xa0" or c in "\ufffd±¶Ľˇ¦¬")  # noqa: E731
    return win if odd(win) <= odd(iso) else iso


def _phrases(text: str) -> list[str]:
    """Lines of a paragraph: at "*", "/" or the line breaks of the file."""
    out = []
    for part in re.split(r"\s*(?:\*|\s/{1,2}\s|\n)\s*", text):
        part = re.sub(r"\s+", " ", part).strip()
        if part:
            out.append(part)
    return out


def parse_songbook(text: str) -> list[Block]:
    """Verses and refrains in the order of singing."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    chunks: list[tuple[str | None, list[str]]] = []  # (kind, lines); None = continues
    refrain: list[str] | None = None

    def start(kind: str, first: str = "") -> None:
        chunks.append((kind, [first] if first else []))

    blank = True
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            blank = True
            continue
        if is_header(line):
            start(REFRAIN if _REF_HEADER.match(line) else VERSE)
        elif _REF_ONLY.match(line):
            start(REFRAIN)
            blank = True
            continue
        elif _REF_FULL.match(line):
            start(REFRAIN, _REF_FULL.sub("", line))
        else:
            tail = bool(_REF_TAIL.search(line))
            line = _REF_TAIL.sub("", line)
            if _NUMBER.match(line):
                start(VERSE, _NUMBER.sub("", line))
            elif not chunks or (blank and chunks[-1][1]):
                start(VERSE, line)
            elif chunks[-1][1] or not blank:
                chunks[-1][1].append(line)
            else:  # the text under "Ref." or under a header
                chunks[-1][1].append(line)
            if tail:
                start(REFRAIN)
                blank = True
                continue
        blank = False

    blocks: list[Block] = []
    for kind, lines in chunks:
        phrases = _phrases("\n".join(lines))
        if kind == REFRAIN:
            if phrases:
                refrain = refrain or phrases
            blocks.append(Block(REFRAIN, phrases))
        elif phrases:
            blocks.append(Block(VERSE, phrases))
    out: list[Block] = []
    for b in blocks:
        if b.kind == REFRAIN and not b.lines:
            if refrain is None:
                continue
            b = Block(REFRAIN, list(refrain))
        # "Refren: ..." written on its own after "... Ref." is one refrain
        if out and out[-1].kind == REFRAIN and b.kind == REFRAIN and out[-1].lines == b.lines:
            continue
        out.append(b)
    return out


def to_lyrics(blocks: list[Block], lang: str = "pl") -> str:
    """Text for the lyrics field, with headers that are not sung."""
    verse, ref = {"pl": ("Zwrotka", "Refren"), "pt": ("Verso", "Refrão")}.get(lang, ("Verse", "Chorus"))
    out, n = [], 0
    for b in blocks:
        if b.kind == VERSE:
            n += 1
            out.append(f"[{verse} {n}]")
        else:
            out.append(f"[{ref}]")
        out += [*b.lines, ""]
    return "\n".join(out).strip() + "\n"


def read_songbook(path: Path) -> list[Block]:
    return parse_songbook(decode(path.read_bytes()))
