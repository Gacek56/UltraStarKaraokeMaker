"""
score_audio.py - a simple backing track played from the score (mod. PL): the
other voices and the instruments, with a soft melody on top. It sounds like an
electric piano, not like a band, but the notes and the times are exact.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

RATE = 44100


def _tone(hz: float, seconds: float, gain: float) -> np.ndarray:
    n = int(RATE * (seconds + 0.35))
    t = np.arange(n, dtype=np.float32) / RATE
    y = np.zeros(n, dtype=np.float32)
    for k, a in ((1, 1.0), (2, 0.35), (3, 0.16), (4, 0.07)):
        if hz * k < RATE * 0.45:
            y += a * np.sin(2 * np.pi * hz * k * t, dtype=np.float32) * np.exp(-t * (0.7 + 0.8 * k), dtype=np.float32)
    y *= np.minimum(1, t / 0.008)
    end = int(RATE * seconds)
    y[end:] *= np.linspace(1, 0, n - end, dtype=np.float32) ** 2
    return y * gain


def render(notes: list[tuple[float, float, int, float]], length: float, clicks: list[float] | None = None) -> np.ndarray:
    """notes: (start, end, semitones from C4, loudness)."""
    out = np.zeros(int(RATE * (length + 0.5)), dtype=np.float32)
    for a, b, pitch, gain in notes:
        y = _tone(440.0 * 2 ** ((pitch - 9) / 12), max(0.08, b - a), gain)
        i = int(max(0, a) * RATE)
        y = y[:len(out) - i]
        out[i:i + len(y)] += y
    for c in clicks or []:
        i = int(c * RATE)
        t = np.arange(int(0.04 * RATE), dtype=np.float32) / RATE
        y = 0.25 * np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 120)
        out[i:i + len(y)] += y[:len(out) - i]
    peak = float(np.abs(out).max(initial=0))
    return out * (0.8 / peak) if peak > 0 else out


def write_wav(path: Path, y: np.ndarray) -> Path:
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.stack([y, y], axis=1), RATE)
    return path
