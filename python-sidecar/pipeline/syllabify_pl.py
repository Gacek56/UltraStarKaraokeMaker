"""
syllabify_pl.py
Polish syllables for singing (fork: USKMaker mod. PL).

In Polish the number of sung syllables equals the number of vowel sounds, so
the vowels decide HOW MANY syllables a word has and the pyphen pl_PL
dictionary only decides WHERE to cut between two vowels. The dictionary alone
is a typographic tool: it skips cuts that look bad in print ("uli-ca") and
sometimes offers two cuts for one boundary ("ni-g-dy").
"""

from __future__ import annotations

_VOWELS = frozenset("aąeęioóuy")
_DIGRAPHS = ("dzi", "ch", "cz", "dz", "dź", "dż", "rz", "sz", "ci", "ni", "si", "zi")
# Second consonants that normally stay with the one before them ("do-bry").
_LIQUIDS = frozenset("rlłj")
_STOPS = frozenset("bpdtgkfwch")
# "au"/"eu" is one syllable ("au-to", "pau-za"), except after these prefixes
# ("na-u-ka", "za-u-fać", "nie-u-da-ny").
_SPLIT_AU_EU = ("nau", "zau", "nieu", "przeu", "poprzeu", "wynau")
# Foreign words common in Polish lyrics that the vowel rule would over-split.
_WHOLE = frozenset(
    "yeah yea you your love babe hey bye heart time life like one more ooh uuh "
    "are were there here the these those some come home alone's".split()
)

_dic = None


def _dictionary():
    global _dic
    if _dic is None:
        import pyphen
        _dic = pyphen.Pyphen(lang="pl_PL", left=1, right=1)
    return _dic


def _nuclei(word: str) -> list[tuple[int, int]]:
    """(start, end) of every vowel sound, `end` exclusive."""
    w = word.lower()
    out: list[tuple[int, int]] = []
    i = 0
    while i < len(w):
        c = w[i]
        if c not in _VOWELS:
            i += 1
            continue
        nxt = w[i + 1] if i + 1 < len(w) else ""
        # "i" before a vowel only softens the consonant ("nie", "miłość")
        if c == "i" and nxt and nxt in _VOWELS:
            i += 1
            continue
        end = i + 1
        while end < len(w) and w[end] == c:  # "nieee", "ooo": one long vowel
            end += 1
        if c in "ae" and end == i + 1 and nxt == "u" and not (
            w[: i + 2] in _SPLIT_AU_EU
        ):
            end += 1
        out.append((i, end))
        i = end
    return out


def _cut(word: str, left_end: int, right_start: int) -> int:
    """Rule-based cut for the consonants word[left_end:right_start]."""
    w = word.lower()
    # the softening "i" belongs to the consonant before it
    units: list[int] = []
    i = left_end
    while i < right_start:
        units.append(i)
        step = next((len(d) for d in _DIGRAPHS
                     if w.startswith(d, i) and i + len(d) <= right_start), 1)
        i += step
    if len(units) <= 1:
        return left_end
    if len(units) == 2 and w[units[0]] in _STOPS and w[units[1]] in _LIQUIDS:
        return left_end
    return units[1]


def is_vowelless(word: str) -> bool:
    """True for words with letters but no vowel: the prepositions "w" and "z"."""
    letters = [c for c in word.lower() if c.isalpha()]
    return bool(letters) and not any(c in _VOWELS for c in letters)


def syllable_count(word: str) -> int:
    if word.lower() in _WHOLE:
        return 1
    return max(1, len(_nuclei(word)))


def split_core(core: str) -> list[str]:
    """Syllables of a word already stripped of edge punctuation."""
    nuclei = _nuclei(core)
    if len(nuclei) < 2 or core.lower() in _WHOLE:
        return [core]
    dict_cuts = [int(p) for p in _dictionary().positions(core)]
    cuts = []
    for (_, a_end), (b_start, _) in zip(nuclei, nuclei[1:]):
        inside = [p for p in dict_cuts if a_end <= p <= b_start]
        cuts.append(inside[-1] if inside else _cut(core, a_end, b_start))
    bounds = [0, *cuts, len(core)]
    return [core[a:b] for a, b in zip(bounds, bounds[1:])]
