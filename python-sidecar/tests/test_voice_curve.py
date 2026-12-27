"""mod. PL: the measured line of the voice (voice_curve.py)."""
import json

import numpy as np
import pytest

import voice_curve as V

sf = pytest.importorskip("soundfile")
SR = 22050


def tone(path, *parts, gain=0.3):
    """parts: (Hz, seconds); 0 Hz = silence"""
    y = []
    for hz, seconds in parts:
        t = np.arange(int(SR * seconds)) / SR
        y.append(sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 6)) * gain * (hz > 0))
    sf.write(str(path), np.concatenate(y), SR)
    return path


def song(tmp_path):
    d = tmp_path / "A - T"
    d.mkdir()
    (d / "A - T.txt").write_text("#TITLE:T\n#ARTIST:A\n#MP3:A - T.mp3\n#BPM:300\n#GAP:0\n: 0 4 5 a\nE\n", encoding="utf-8")
    return d


def run(capsys, *args):
    V.main([str(a) for a in args])
    return json.loads(capsys.readouterr().out.splitlines()[-1])


def test_pitch_silence_and_transposition(tmp_path):
    pytest.importorskip("swift_f0")
    f = tone(tmp_path / "v.wav", (261.63, 1), (0, 1), (440, 1))
    r = V.measure(f)
    at = lambda s: r["p"][round(s / V.STEP_S)]  # noqa: E731
    assert abs(at(0.5)) < 30 and at(1.5) is None and abs(at(2.5) - 900) < 30
    assert V.measure(f, shift=2)["p"][round(0.5 / V.STEP_S)] == at(0.5) + 200
    assert all(p is None for p in V.measure(f, min_level=10)["p"])


def test_measured_once_and_again_after_the_file_changes(tmp_path, capsys, monkeypatch):
    d = song(tmp_path)
    tone(d / "A - T [VOC].mp3", (220, 1))
    calls = []
    monkeypatch.setattr(V, "measure", lambda *a, **k: calls.append(a) or {"p": [0], "c": [90]})
    assert run(capsys, "--dir", d)["voices"]["main"] == {"p": [0], "c": [90]}
    run(capsys, "--dir", d)
    assert len(calls) == 1
    tone(d / "A - T [VOC].mp3", (220, 2))
    run(capsys, "--dir", d)
    assert len(calls) == 2


def test_the_curve_written_by_the_generator_is_used(tmp_path, capsys):
    d = song(tmp_path)
    V.write(d, {"main": {"p": [100], "c": [80]}}, None)
    assert run(capsys, "--dir", d)["voices"]["main"]["p"] == [100]


def test_second_voice(tmp_path, capsys, monkeypatch):
    d = song(tmp_path)
    tone(d / "A - T [VOC].mp3", (220, 1))
    import pipeline.separate as S

    def fake(vocals, out, **_):
        out.mkdir(parents=True)
        tone(out / "x_lead_only.wav", (220, 1))
        return tone(out / "x_backing_only.wav", (330, 1))
    monkeypatch.setattr(S, "isolate_backing_vocals", fake)
    seen = []
    monkeypatch.setattr(V, "measure", lambda a, *x, **k: seen.append(a.name) or {"p": [0], "c": [90]})
    r = run(capsys, "--dir", d, "--second")
    assert set(r["voices"]) == {"main", "second"} and seen == ["x_lead_only.wav", "x_backing_only.wav"]
    assert not (d / V.WORK_DIR).exists()


def test_without_a_separate_voice(tmp_path, capsys):
    d = song(tmp_path)
    assert "error" in run(capsys, "--dir", d)
    tone(d / "A - T [ORG].mp3", (220, 1))
    assert run(capsys, "--dir", d) == {"needsSeparation": True}
