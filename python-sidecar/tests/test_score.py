"""mod. PL: scores in MusicXML - reading, finding in a recording, words."""
import json
import zipfile

import pytest
from score_files import CHORUS, VERSE, carol, note, score, sing

from pipeline.i18n import set_ui_lang
from pipeline.musicxml import ScoreError, read_score
from pipeline.score_align import align, lead_line
from pipeline.score_generate import fit_recording, song_notes, times_from_tempo, word_timings
from pipeline.score_song import Words, blocks_from_song, build, syllables_of
from pipeline.songbook import Block, decode, parse_songbook, to_lyrics

SONGBOOK = """1. Latem na łące śpiewa wiatrak, * dołem nad stawem trzcina szumi.

Refren: Hej ho, hej ho, * woła echo nam.

2. Zimą na łące śpi wiatr stary, * dołem nad stawem śnieg się bieli. Ref.
"""


@pytest.fixture(autouse=True)
def polish():
    set_ui_lang("pl")
    yield
    set_ui_lang(None)


def write(tmp_path, text, name="a.musicxml"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


# ---------------------------------------------------------------------- reading

def test_a_verse_with_a_repeat_and_a_refrain(tmp_path):
    s = read_score(carol(tmp_path / "a.xml"))
    assert (s.title, [x.kind for x in s.sections], [v.role for v in s.voices]) == ("Próba", ["verse", "refrain"], ["main"])
    verse, refrain = s.sections
    assert [n.pitch for n in lead_line(verse, None)] == [x[0] for x in VERSE] * 2
    assert "".join(verse.lines[0]) == "Latem na łące śpiewa wiatrak, dołem nad stawem trzcina szumi. "
    assert len(verse.lines) == 1 and len(refrain.lines[0]) == len(CHORUS)


def test_lines_under_one_melody_are_stanzas(tmp_path):
    m = "".join(note(p, 1, [(1, "single", a), (2, "single", b), (3, "single", c)]) for p, a, b, c in ((0, "raz", "dwa", "trzy"), (2, "x", "y", "z")))
    s = read_score(write(tmp_path, score(("Voice", [m]))))
    assert s.stanzas == 3 and ["".join(x) for x in s.sections[0].lines] == ["raz x ", "dwa y ", "trzy z "]


def test_choir_chords_and_two_voices_on_one_staff(tmp_path):
    m = (note(7, 1, [(1, "single", "la")]) + note(4, 1, chord=True) + note(9, 1, [(1, "single", "li")]) + note(5, 1, chord=True)
         + "<backup><duration>4</duration></backup>" + note(0, 1, voice=2) + note(-3, 1, voice=2))
    piano = note(-12, 2)
    s = read_score(write(tmp_path, score(("Chór", [m]), ("Piano", [piano]))))
    assert [[n.pitch for n in s.sections[0].notes[v.id]] for v in s.voices] == [[7, 9], [4, 5], [0, -3]]
    assert s.sections[0].chords == [(0.0, 2.0, -12)]


def test_endings_and_da_capo(tmp_path):
    end1 = '<barline location="left"><ending number="1" type="start"/></barline>'
    end1b = '<barline location="right"><ending number="1" type="stop"/><repeat direction="backward"/></barline>'
    end2 = '<barline location="left"><ending number="2" type="start"/></barline>'
    w = lambda p, x="a": note(p, 1, [(1, "single", x)])  # noqa: E731
    s = read_score(write(tmp_path, score(("Voice", [w(0), end1 + w(1) + end1b, end2 + w(2)]))))
    assert [n.pitch for x in s.sections for n in lead_line(x, None)] == [0, 1, 0, 2]
    fine = '<direction><direction-type><words>Fine</words></direction-type><sound fine="yes"/></direction>'
    dc = '<direction><direction-type><words>D.C.</words></direction-type><sound dacapo="yes"/></direction>'
    s = read_score(write(tmp_path, score(("Voice", [w(0) + fine, w(5), w(7) + dc]))))
    assert [n.pitch for n in lead_line(s.sections[0], None)][:3] == [0, 5, 7]


def test_ties_and_compressed_files(tmp_path):
    m = [note(0, 1, [(1, "single", "la")], extra='<tie type="start"/>'), note(0, 2, extra='<tie type="stop"/>') + note(2, 1, [(1, "single", "li")])]
    text = score(("Voice", m))
    p = tmp_path / "a.mxl"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="x.xml"/></rootfiles></container>')
        z.writestr("x.xml", text)
    line = lead_line(read_score(p).sections[0], None)
    assert [(n.pitch, n.length) for n in line] == [(0, 3.0), (2, 1.0)]


def test_wrong_files_say_what_to_do(tmp_path):
    for name, data, word in (("a.mscz", "x", "MuseScore"), ("a.xml", "<html/>", "MusicXML"), ("b.xml", "to nie xml", "MusicXML"),
                             ("c.xml", '<!DOCTYPE a [<!ENTITY b "c">]><score-partwise/>', "MusicXML")):
        with pytest.raises(ScoreError, match=word):
            read_score(write(tmp_path, data, name))
    with pytest.raises(ScoreError, match="nut"):
        read_score(write(tmp_path, score(("Voice", [note(None, 4)]))))


# -------------------------------------------------------------------- songbooks

def test_songbook_with_short_marks_for_the_refrain():
    b = parse_songbook(SONGBOOK)
    assert [x.kind for x in b] == ["verse", "refrain", "verse", "refrain"]
    assert b[0].lines == ["Latem na łące śpiewa wiatrak,", "dołem nad stawem trzcina szumi."] and b[3].lines == b[1].lines
    again = parse_songbook(to_lyrics(b, "pl"))
    assert again == b and "[Zwrotka 2]" in to_lyrics(b, "pl") and "[Chorus]" in to_lyrics(b, "en")


def test_old_polish_encodings():
    text = "zażółć gęślą jaźń, śnieg Śląsk Źródło"
    for enc in ("utf-8", "utf-8-sig", "cp1250", "iso8859_2", "utf-16"):
        assert decode(text.encode(enc)) == text, enc


def test_plain_words_without_any_marks():
    b = parse_songbook("raz dwa\ntrzy cztery\n\npięć sześć\nsiedem")
    assert [(x.kind, x.lines) for x in b] == [("verse", ["raz dwa", "trzy cztery"]), ("verse", ["pięć sześć", "siedem"])]


def test_polish_syllables_join_single_letters():
    assert syllables_of("w domu z tobą", "pl") == ["w do", "mu ", "z to", "bą "]


# ---------------------------------------------------------------------- finding

@pytest.fixture
def found(tmp_path):
    s = read_score(carol(tmp_path / "a.xml"))
    line = lambda k: lead_line(s.sections[k], None)  # noqa: E731
    # verse, refrain, verse an octave up, refrain twice, everything a semitone up
    plan = [(0, 2, 3), (1, 2, 1.5), (0, 14, 6), (1, 14, 1), (1, 14, 2), (0, 3, 5), (1, 3, 1)]
    p, c, times = sing(plan, line)
    return s, plan, times, dict(p=p, c=c)


def test_order_keys_and_times(found):
    s, plan, times, curve = found
    f, quarter, explained = align(s, curve["p"], curve["c"], 0.016)
    assert [x.section for x in f] == [x[0] for x in plan]
    assert [x.key % 12 for x in f] == [x[1] % 12 for x in plan]
    assert all(abs(x.start - t) < 0.15 for x, t in zip(f, times))
    assert [x.phrases[0].octave for x in f] == [x[1] for x in plan]
    assert explained > 0.5 and 0.4 < quarter < 0.6 and all(p.sure for x in f for p in x.phrases)


def test_words_go_under_the_verses_in_order(found):
    s, plan, _, curve = found
    r = fit_recording(s, curve, 0.016, parse_songbook(SONGBOOK), "pl")
    assert [(x["stanza"], x["how"]) for x in r["sections"] if x["kind"] == "verse"] == [(0, "order"), (1, "order"), (-1, "missing")]
    first = r["lines"][0]
    assert first["text"].startswith("Latem") and "".join(n[3] for n in first["lead"]) == "Latem na łące śpiewa wiatrak, "
    assert r["match"] == 1 and r["other"] == []
    # the user knows that the third one is the first again
    r = fit_recording(s, curve, 0.016, parse_songbook(SONGBOOK), "pl", chosen={5: 0})
    assert r["sections"][5]["how"] == "user" and [x["text"] for x in r["lines"] if x["section"] == 5] == [x["text"] for x in r["lines"] if x["section"] == 0]


def test_another_song_does_not_match(found):
    import numpy as np
    s, *_ = found
    rng = np.random.default_rng(3)
    p = [int(x) * 100 for x in np.repeat(rng.integers(0, 12, 240), 18)]
    r = fit_recording(s, dict(p=p, c=[90] * len(p)), 0.016, None, "pl")
    assert r["match"] == 0


def test_a_phrase_placed_by_hand_stays_there(found):
    s, _, times, curve = found
    f, *_ = align(s, curve["p"], curve["c"], 0.016, pins=[(0, 0, times[2] + 0.4)])
    assert any(abs(x.start - times[2] - 0.4) < 0.1 for x in f if x.section == 0)
    assert abs(f[0].start - times[0]) < 0.15 and [x.section for x in f][-2:] == [0, 1]


def test_singing_that_is_not_in_the_score_is_reported(found):
    s, _, _, curve = found
    extra = 400
    curve = dict(p=[600, 100, 800, 300] * (extra // 4) + curve["p"], c=[90] * extra + curve["c"])
    r = fit_recording(s, curve, 0.016, None, "pl")
    assert r["other"] and r["other"][0][0] < 1


def test_words_that_do_not_fit_are_marked(found):
    s, _, _, curve = found
    r = fit_recording(s, curve, 0.016, [Block("verse", ["Za krótki tekst", "też"])], "pl")
    assert not r["lines"][0]["fits"] and "".join(n[3] for n in r["lines"][0]["lead"]).replace("~", "").startswith("Za krótki tekst")


def test_the_heard_stanza_wins_over_the_order(found):
    s, _, _, curve = found

    class Ear(Words):
        def __init__(self):
            pass

        def score(self, lines, t0, t1):
            return 0.8 if ("Zimą" in lines[0]) == (t0 < 10) else 0.3

        def syllable_starts(self, text, t0, t1):
            return None
    r = fit_recording(s, curve, 0.016, parse_songbook(SONGBOOK), "pl", words=Ear())
    assert [(x["stanza"], x["how"]) for x in r["sections"] if x["kind"] == "verse"] == [(1, "heard"), (0, "heard"), (0, "heard")]


def test_recognised_letters_move_the_syllables():
    """The real letter alignment on made-up probabilities."""
    import numpy as np
    letters = "-abcdefghijklmnopqrstuvwxyz"
    d = {c: i for i, c in enumerate(letters)} | {"*": len(letters)}
    em = np.full((200, len(letters) + 1), -8.0, dtype=np.float32)
    em[:, 0] = -0.01
    for at, c in ((20, "l"), (24, "a"), (60, "t"), (64, "e"), (68, "m"), (120, "n"), (124, "a")):
        em[at:at + 3, 0] = -8
        em[at:at + 3, d[c]] = -0.01
    w = Words(em, 0.02, d, "pl")
    starts = w.syllable_starts("Latem na", 0, 4)
    assert [round(x, 1) for x in starts] == [0.4, 1.2, 2.4]
    assert w.score(["Latem na"], 0, 4) > 0.9 > w.score(["gruby kot"], 0, 4)


# -------------------------------------------------------------------- the songs

def test_lines_of_a_finished_song_become_verses(tmp_path):
    s = read_score(carol(tmp_path / "a.xml"))
    b = blocks_from_song(["Latem na łące śpiewa wiatrak", "dołem nad stawem trzcina szumi", "Hej ho, hej ho", "woła echo nam",
                          "Zimą na łące śpi wiatr stary", "dołem nad stawem śnieg się bieli"], s, "pl")
    assert [(x.kind, len(x.lines)) for x in b] == [("verse", 2), ("refrain", 2), ("verse", 2)]


def test_notes_for_the_game(found):
    from pipeline.beatgrid import BeatGrid
    s, _, _, curve = found
    r = fit_recording(s, curve, 0.016, parse_songbook(SONGBOOK), "pl")
    notes, breaks = song_notes(r, BeatGrid(300), 0)
    assert len(breaks) == len(r["lines"]) and breaks[-1] == len(notes) - 1
    assert all(a.start_beat + a.duration_beats <= b.start_beat for a, b in zip(notes, notes[1:]))
    assert [n.pitch for n in notes[:9]] == [x[0] + 2 for x in VERSE] and notes[0].source == "score"
    words = word_timings(r)
    assert [w.word for w in words[:4]] == ["Latem", "na", "łące", "śpiewa"] and len(words[0].syllable_starts) == 2


def test_a_duet_from_two_voices(tmp_path):
    from pipeline.beatgrid import BeatGrid
    m = "".join(note(p, 1, [(1, "single", "la")]) + note(p - 3, 1, chord=True) for p in (0, 4, 7, 4, 0, 2))
    s = read_score(write(tmp_path, score(("Voice", [m]))))
    r = build(s, times_from_tempo(s, [], 120, s.voices[0].id), None, "pl", s.voices[0].id)
    notes, _ = song_notes(r, BeatGrid(240), 0, s.voices[0].id, s.voices[1].id)
    assert {n.singer for n in notes} == {1, 2} and [n.pitch for n in notes if n.singer == 2] == [-3, 1, 4, 1, -3, -1]


def test_command_line(tmp_path, capsys, monkeypatch, found):
    import song_score as C
    import voice_curve
    _, _, _, curve = found
    d = tmp_path / "A - T"
    d.mkdir()
    (d / "A - T.txt").write_text("#TITLE:T\n#ARTIST:A\n#MP3:x.mp3\n#BPM:300\n#GAP:0\n: 0 4 5 a\nE\n", encoding="utf-8")
    (tmp_path / "w.txt").write_bytes(SONGBOOK.encode("cp1250"))
    monkeypatch.setattr(voice_curve, "curve", lambda *a: {"step": 0.016, "voices": {"main": curve}})
    monkeypatch.setattr(C, "_listen", lambda *a: None)

    def run(*a):
        C.main([str(x) for x in a])
        return json.loads(capsys.readouterr().out.splitlines()[-1])
    monkeypatch.setenv("USKMAKER_LANG", "pl")
    i = run("info", "--file", tmp_path / "a.xml", "--text", tmp_path / "w.txt")
    assert i["title"] == "Próba" and i["lyrics"].startswith("[Zwrotka 1]\nLatem na łące")
    assert run("info", "--file", tmp_path / "a.xml")["lyrics"].count("[") == 2
    r = run("fit", "--dir", d, "--file", tmp_path / "a.xml", "--text", tmp_path / "w.txt")
    assert (d / "A - T [SCORE].xml").is_file() and r["file"] == "A - T [SCORE].xml"
    assert run("load", "--dir", d) == r
    # again: the copy and the words are remembered
    assert run("fit", "--dir", d, "--options", '{"chosen": {"5": 1}}')["sections"][5]["stanza"] == 1
    assert "MusicXML" in run("info", "--file", tmp_path / "w.txt")["error"]
    run("forget", "--dir", d)
    assert run("load", "--dir", d) == {} and not (d / "A - T [SCORE].xml").exists()
    assert "error" in run("fit", "--dir", d)


