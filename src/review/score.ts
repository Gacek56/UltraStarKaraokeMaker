// Notes from a score (MusicXML) in the editor (mod. PL): the lines found by
// python-sidecar/song_score.py and how they become notes of the song.
import { beatDuration, beatToSec, type USNote, type USSong } from "./songTypes.ts";

/** start, end (seconds), pitch, syllable ("~" = goes on) */
export type ScoreNote = [number, number, number, string];
export interface ScoreVoice { id: string; name: string; role: "main" | "second" | "choir"; notes: number }
export interface ScoreSection {
  kind: "verse" | "refrain"; src: number; stanza: number | null;
  how: "order" | "heard" | "user" | "missing" | "refrain"; t0: number; t1: number; key: number; octave: number;
}
export interface ScoreLine {
  section: number; from: number; text: string; t0: number; t1: number; fit: number;
  sure: boolean; fits: boolean; missing: boolean; lead: ScoreNote[]; voices: Record<string, ScoreNote[]>;
}
export interface ScoreData {
  file: string; title: string; voice: string; voiceList: ScoreVoice[]; sections: ScoreSection[]; lines: ScoreLine[];
  stanzas: string[][]; refrain: string[]; match: number; other: [number, number][]; heard: boolean;
  chosen: Record<string, number>; pins: [number, number, number][]; words: string | null;
}
export interface ApplyOptions {
  /** indices in ScoreData.lines */
  lines: number[];
  voice: string;
  second?: string | null;
  /** "pitch" keeps words and times of the song */
  mode: "pitch" | "all";
  /** notes confirmed by the user stay as they are */
  protect: boolean;
}
export const SCORE_SOURCE = "score";

export const notesOf = (line: ScoreLine, voice: string): ScoreNote[] => line.voices[voice] ?? line.lead;

const fold = (s: string) =>
  s.toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/[^a-z0-9]+/g, "");

/** 1 = the same words, whatever the punctuation. */
export function sameWords(a: string, b: string): number {
  const x = fold(a);
  const y = fold(b);
  if (!x || !y) return x === y ? 1 : 0;
  const pairs = (s: string) => {
    const m = new Map<string, number>();
    for (let i = 0; i < s.length - 1; i++) m.set(s.slice(i, i + 2), (m.get(s.slice(i, i + 2)) ?? 0) + 1);
    return m;
  };
  const p = pairs(x);
  let common = 0;
  for (const [k, n] of pairs(y)) common += Math.min(n, p.get(k) ?? 0);
  return (2 * common) / Math.max(1, x.length + y.length - 2);
}

/** What the song has where the score line is sung. */
export function songTextAt(song: USSong, line: ScoreLine): string {
  return song.notes.filter((n) => {
    const mid = beatToSec(song, n.start_beat + n.duration_beats / 2);
    return mid >= line.t0 && mid <= line.t1;
  }).map((n) => n.text.replace(/~/g, "")).join("").replace(/\s+/g, " ").trim();
}

/** Lines whose words differ from the song: then the whole lines are worth taking. */
export function differentWords(song: USSong, score: ScoreData): number[] {
  return score.lines.map((l, i) => (!l.missing && sameWords(songTextAt(song, l), l.text) < 0.6 ? i : -1)).filter((i) => i >= 0);
}

const toBeat = (song: USSong, sec: number) => Math.round((sec - song.gap_ms / 1000) / beatDuration(song));

/** Changes `song` in place. Returns how many notes changed and lines skipped. */
export function applyScore(song: USSong, score: ScoreData, o: ApplyOptions): { notes: number; skipped: number } {
  return o.mode === "pitch" ? applyPitches(song, score, o) : applyLines(song, score, o);
}

function applyPitches(song: USSong, score: ScoreData, o: ApplyOptions) {
  let changed = 0;
  const breakNotes = new Set(song.phrase_breaks_after_index.map((i) => song.notes[i]));
  const out: USNote[] = [];
  const rows = o.lines.map((i) => ({
    first: notesOf(score.lines[i], o.voice),
    second: o.second ? score.lines[i].voices[o.second] : undefined,
  }));
  for (const n of song.notes) {
    out.push(n);
    if (o.protect && n.source === "confirmed") continue;
    const a = beatToSec(song, n.start_beat);
    const b = beatToSec(song, n.start_beat + n.duration_beats);
    const row = rows.map((r) => (song.duet && n.singer === 2 && r.second ? r.second : r.first))
      .find((r) => r.length > 0 && r[0][0] - 0.2 < b && r[r.length - 1][1] + 0.2 > a);
    if (!row) continue;
    const over = row.map((s) => ({ s, both: Math.min(b, s[1]) - Math.max(a, s[0]) })).filter((x) => x.both > 0);
    if (over.length === 0) continue;
    const best = over.reduce((x, y) => (y.both > x.both ? y : x));
    if (best.both < 0.3 * (b - a)) continue;
    // one syllable on several notes in the score: the note is divided
    const start = over.indexOf(best);
    const parts = [over[start], ...over.slice(start + 1).filter((x) => x.s[3].startsWith("~") && x.both >= 0.12 && x.s[2] !== best.s[2])];
    if (n.pitch !== best.s[2]) changed++;
    n.pitch = best.s[2];
    n.source = SCORE_SOURCE;
    n.score = null;
    let last = n;
    const end = n.start_beat + n.duration_beats;
    for (const p of parts.slice(1)) {
      const at = toBeat(song, p.s[0]);
      if (at <= last.start_beat || at >= end) continue;
      const space = last.text.endsWith(" ") ? " " : "";
      last.duration_beats = at - last.start_beat;
      last.text = last.text.trimEnd();
      const next: USNote = { ...last, start_beat: at, duration_beats: end - at, pitch: p.s[2], text: `~${space}` };
      delete next.break_beat;
      if (breakNotes.delete(last)) breakNotes.add(next);
      out.push(next);
      last = next;
      changed++;
    }
  }
  song.notes = out;
  setBreaks(song, breakNotes);
  return { notes: changed, skipped: 0 };
}

function applyLines(song: USSong, score: ScoreData, o: ApplyOptions) {
  let changed = 0;
  let skipped = 0;
  const breakNotes = new Set(song.phrase_breaks_after_index.map((i) => song.notes[i]));
  let notes = [...song.notes];
  if (o.second) song.duet = true;
  for (const i of [...o.lines].sort((a, b) => a - b)) {
    const line = score.lines[i];
    // the pauses around a line belong to it up to the middle; what was
    // written there by mistake goes away with the line
    const before = score.lines[i - 1]?.t1 ?? line.t0 - 4;
    const after = score.lines[i + 1]?.t0 ?? line.t1 + 4;
    const lo = Math.max(line.t0 - 2, (before + line.t0) / 2);
    const hi = Math.min(line.t1 + 2, (after + line.t1) / 2);
    const inside = (n: USNote) => {
      const mid = beatToSec(song, n.start_beat + Math.min(n.duration_beats, 8) / 2);
      return mid >= lo && mid < hi;
    };
    if (o.protect && notes.some((n) => inside(n) && n.source === "confirmed")) {
      skipped++;
      continue;
    }
    const kept = notes.filter((n) => !inside(n));
    const first = toBeat(song, line.t0);
    const beforeNote = kept.filter((n) => n.start_beat < first).pop();
    if (beforeNote) {
      breakNotes.add(beforeNote);
      beforeNote.duration_beats = Math.max(1, Math.min(beforeNote.duration_beats, first - beforeNote.start_beat));
    }
    const made: USNote[] = [];
    const rows: [number, ScoreNote[]][] = [[song.duet ? 1 : 0, notesOf(line, o.voice)]];
    if (o.second && line.voices[o.second]) rows.push([2, line.voices[o.second]]);
    for (const [singer, row] of rows) {
      let last: USNote | null = null;
      for (const [t0, t1, pitch, text] of row) {
        let a = toBeat(song, t0);
        if (last && a < last.start_beat + last.duration_beats) {
          last.duration_beats = Math.max(1, a - last.start_beat);
          a = Math.max(a, last.start_beat + 1);
        }
        const note: USNote = {
          start_beat: a, duration_beats: Math.max(1, toBeat(song, t1) - a), pitch, text, note_type: ":",
          source: line.sure ? SCORE_SOURCE : "ctc_low", score: line.sure ? null : line.fit, singer,
        };
        made.push(note);
        last = note;
      }
      if (last) breakNotes.add(last);
    }
    const next = kept.find((n) => n.start_beat > first);
    if (next) {
      for (const n of made) {
        if (n.start_beat + n.duration_beats > next.start_beat) n.duration_beats = Math.max(1, next.start_beat - n.start_beat);
      }
    }
    changed += made.length;
    notes = [...kept, ...made].map((n, k) => ({ n, k })).sort((x, y) => x.n.start_beat - y.n.start_beat || x.k - y.k).map((x) => x.n);
  }
  song.notes = notes;
  setBreaks(song, breakNotes);
  return { notes: changed, skipped };
}

function setBreaks(song: USSong, breakNotes: Set<USNote>) {
  song.phrase_breaks_after_index = song.notes.map((n, i) => (breakNotes.has(n) && i < song.notes.length - 1 ? i : -1)).filter((i) => i >= 0);
}

/** The note of a voice that sounds at `t`. */
export function scoreNoteAt(score: ScoreData, voice: string, t: number): ScoreNote | null {
  for (const l of score.lines) {
    if (t < l.t0 - 1 || t > l.t1 + 1) continue;
    const n = notesOf(l, voice).find((x) => t >= x[0] && t < x[1]);
    if (n) return n;
  }
  return null;
}

/** Pin a line to a moment; the pin it had before goes away. */
export function pinLine(score: ScoreData, line: number, at: number): [number, number, number][] {
  const l = score.lines[line];
  const src = score.sections[l.section].src;
  return [...score.pins.filter(([s, n, t]) => !(s === src && n === l.from && Math.abs(t - l.t0) < 3)), [src, l.from, Math.round(at * 1000) / 1000]];
}
