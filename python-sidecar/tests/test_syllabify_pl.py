# -*- coding: utf-8 -*-
"""Polish syllables and the vowelless prepositions "w"/"z" (mod. PL)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.syllabify import split_word_syllables

WORDS = """nig-dy tęsk-ni u-li-ca na-u-ka au-to-bus Eu-ro-pa za-u-fać do-bry ra-dio
mu-zy-ka księ-życ przy-ja-ciel gdzieś wiatr nie-bo o-czy a-le cie-bie dzie-więć
A-me-ry-ka po-ko-cha-łem źdźbło i-de-a po-e-ta świat ko-lo-ro-we""".split()


@pytest.mark.parametrize("expected", WORDS)
def test_polish_words(expected):
    assert "-".join(split_word_syllables(expected.replace("-", ""), "pl")) == expected


def test_punctuation_case_and_text_are_preserved():
    assert split_word_syllables("„Miłości!”", "pl") == ["„Mi", "ło", "ści!”"]
    assert split_word_syllables("NIGDY", "pl") == ["NIG", "DY"]
    assert split_word_syllables("...", "pl") == []


def test_long_vowels_and_common_foreign_words():
    assert split_word_syllables("nieee", "pl") == ["nieee"]
    assert split_word_syllables("Yeah,", "pl") == ["Yeah,"]


def test_other_languages_do_not_change():
    assert split_word_syllables("love", "en") == ["love"]
    assert split_word_syllables("coração", "pt") == ["co", "ra", "ção"]


def test_joined_preposition_stays_on_the_first_syllable():
    assert split_word_syllables("w domu", "pl") == ["w do", "mu"]
    assert split_word_syllables("z tobą,", "pl") == ["z to", "bą,"]


def _timings(*items):
    from pipeline.align import WordTiming
    return [WordTiming(word=w, start=s, end=e, score=0.9, is_line_end=le, singer=sg)
            for w, s, e, le, sg in items]


def _attach(items, lang="pl"):
    from pipeline.build_song import attach_vowelless_words
    return [(w.word, w.start, w.end) for w in attach_vowelless_words(_timings(*items), lang)]


def test_w_and_z_join_the_next_word():
    items = [("jestem", 0, 1, False, 0), ("w", 1.0, 1.1, False, 0), ("domu", 1.2, 2, True, 0)]
    assert _attach(items) == [("jestem", 0, 1), ("w domu", 1.0, 2)]
    assert len(_attach(items, "cs")) == 3


def test_distant_preposition_does_not_stretch_the_note():
    items = [("Z", 1.0, 1.1, False, 0), ("tobą", 3.0, 4, True, 0)]
    assert _attach(items) == [("Z tobą", 3.0, 4)]


def test_preposition_is_kept_at_line_end_and_between_singers():
    assert len(_attach([("w", 1, 2, True, 0), ("domu", 2, 3, True, 0)])) == 2
    assert len(_attach([("w", 1, 2, False, 1), ("domu", 2, 3, True, 2)])) == 2


def test_input_is_not_modified():
    from pipeline.build_song import attach_vowelless_words
    src = _timings(("w", 1.0, 1.1, False, 0), ("domu", 1.2, 2, True, 0))
    attach_vowelless_words(src, "pl")
    assert [w.word for w in src] == ["w", "domu"]
