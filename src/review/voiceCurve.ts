// The measured line of the voice (mod. PL): from the raw pitch to what is drawn.
// Pure functions; the measuring is python-sidecar/voice_curve.py.

export interface RawCurve {
  /** hundredths of a semitone from C4; null = nobody sings */
  p: (number | null)[];
  /** confidence, 0-100 */
  c: number[];
}
export interface VoiceCurveData {
  step: number;
  voices: { main?: RawCurve; second?: RawCurve };
}
/** Semitones from C4 (NaN = nothing to draw), confidence 0-1, moved by an octave. */
export interface Curve {
  pitch: Float32Array;
  conf: Float32Array;
  fixed: Uint8Array;
}

const MEDIAN_HALF = 3; // 7 points, about 100 ms
const MIN_RUN = 5; // shorter blips are noise
const JUMP = 8; // semitones: a new piece of the line starts
const LONGEST_FIX = 40; // frames: a longer piece an octave away is really sung there
const NEIGHBOUR_GAP = 20; // frames of silence allowed next to a wrong piece
/** The line is not drawn across a bigger jump between two measurements. */
export const MAX_DRAWN_JUMP = 4;
/** The confidence the generator asks for (pipeline/pitch.py). */
export const SURE = 0.55;
const MIN_UNSURE_RUN = 10; // frames: consonants are always a little unsure

function median(values: number[]): number {
  const s = [...values].sort((a, b) => a - b);
  return s[s.length >> 1];
}

/** [from, to) of the pieces without silence; `jump`: also cut at bigger steps. */
export function runs(pitch: Float32Array, jump = Infinity): [number, number][] {
  const out: [number, number][] = [];
  let from = -1;
  for (let i = 0; i <= pitch.length; i++) {
    const on = i < pitch.length && !Number.isNaN(pitch[i]);
    if (from >= 0 && (!on || Math.abs(pitch[i] - pitch[i - 1]) >= jump)) {
      out.push([from, i]);
      from = -1;
    }
    if (on && from < 0) from = i;
  }
  return out;
}

/** Raw measurement, or the same without single wrong jumps. */
export function prepareCurve(raw: RawCurve, filtered: boolean): Curve {
  const n = raw.p.length;
  const pitch = new Float32Array(n);
  const conf = new Float32Array(n);
  const fixed = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const p = raw.p[i];
    pitch[i] = p === null ? NaN : p / 100;
    conf[i] = (raw.c[i] ?? 0) / 100;
  }
  if (!filtered) return { pitch, conf, fixed };

  // a short piece exactly an octave from both neighbours: an octave error
  const parts = runs(pitch, JUMP).map(([a, b]) => ({ a, b, mid: median(Array.from(pitch.subarray(a, b))) }));
  for (let k = 1; k < parts.length - 1; k++) {
    const { a, b, mid } = parts[k];
    const before = parts[k - 1];
    const after = parts[k + 1];
    if (b - a > LONGEST_FIX || a - before.b > NEIGHBOUR_GAP || after.a - b > NEIGHBOUR_GAP) continue;
    const octave = mid > before.mid ? 12 : -12;
    if (Math.abs(mid - octave - before.mid) > 2.5 || Math.abs(mid - octave - after.mid) > 2.5) continue;
    for (let i = a; i < b; i++) {
      pitch[i] -= octave;
      fixed[i] = 1;
    }
    parts[k].mid -= octave;
  }

  for (const [a, b] of runs(pitch)) {
    if (b - a < MIN_RUN) {
      pitch.fill(NaN, a, b);
      continue;
    }
    const src = Array.from(pitch.subarray(a, b));
    const med = src.map((_, i) => {
      // the window shrinks towards the ends, evenly on both sides
      const h = Math.min(MEDIAN_HALF, i, src.length - 1 - i);
      return median(src.slice(i - h, i + h + 1));
    });
    for (let i = 0; i < med.length; i++) {
      let sum = 0;
      let weight = 0;
      for (let d = -2; d <= 2; d++) {
        const v = med[i + d];
        // a real step between two notes stays a step
        if (v === undefined || Math.abs(v - med[i]) > 1.5) continue;
        sum += v * (3 - Math.abs(d));
        weight += 3 - Math.abs(d);
      }
      pitch[a + i] = sum / weight;
    }
  }
  return { pitch, conf, fixed };
}

/** Frames where someone sings but the measurement stays uncertain for longer. */
export function unsureFrames(curve: Curve): Uint8Array {
  const out = new Uint8Array(curve.pitch.length);
  let from = -1;
  for (let i = 0; i <= out.length; i++) {
    const unsure = i < out.length && !Number.isNaN(curve.pitch[i]) && curve.conf[i] < SURE;
    if (unsure && from < 0) from = i;
    if (!unsure && from >= 0) {
      if (i - from >= MIN_UNSURE_RUN) out.fill(1, from, i);
      from = -1;
    }
  }
  return out;
}

/**
 * Whole octaves between the notes and the voice: charts made elsewhere are
 * often written an octave lower or higher than they are sung.
 */
export function octaveOffset(curve: Curve, step: number, notes: { t0: number; t1: number; pitch: number }[]): number {
  const diffs: number[] = [];
  for (const n of notes) {
    for (let i = Math.max(0, Math.ceil(n.t0 / step)); i < Math.min(curve.pitch.length, n.t1 / step); i += 3) {
      if (!Number.isNaN(curve.pitch[i]) && curve.conf[i] >= SURE) diffs.push(n.pitch - curve.pitch[i]);
    }
  }
  return diffs.length ? 12 * Math.round(median(diffs) / 12) || 0 : 0;
}

export const LEVELS = 4;
/** How strongly a frame is drawn: 0 (not at all) to LEVELS. */
export function strength(conf: number, fixed: boolean): number {
  const v = (0.35 + 0.65 * Math.min(1, Math.max(0, (conf - 0.25) / (0.85 - 0.25)))) * (fixed ? 0.55 : 1);
  return Math.max(1, Math.round(v * LEVELS));
}
