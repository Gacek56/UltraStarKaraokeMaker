import { test } from "node:test";
import assert from "node:assert/strict";
import { applyScore, differentWords, pinLine, sameWords, scoreNoteAt, type ScoreData, type ScoreLine } from "../src/review/score.ts";
import { completeLayout, defaultLayout, moveBar, moveItem, toggleHidden } from "../src/review/toolbarLayout.ts";
import { choirShade } from "../src/review/curveLook.ts";
import type { USNote, USSong } from "../src/review/songTypes.ts";

// 300 BPM: 20 beats a second
const n = (sec: number, len: number, pitch: number, text: string, extra: Partial<USNote> = {}): USNote =>
  ({ start_beat: sec * 20, duration_beats: len * 20, pitch, text, note_type: ":", ...extra });
const song = (notes: USNote[], breaks: number[]): USSong => ({ bpm: 300, gap_ms: 0, notes, phrase_breaks_after_index: breaks }) as USSong;
const line = (section: number, rows: [number, number, number, string][], extra: Partial<ScoreLine> = {}): ScoreLine => ({
  section, from: 0, text: rows.map((r) => r[3]).join("").trim(), t0: rows[0][0], t1: rows[rows.length - 1][1], fit: 1, sure: true, fits: true,
  missing: false, lead: rows, voices: { a: rows, b: rows.map(([x, y, p, s]) => [x, y, p - 3, s]) }, ...extra,
});
const data = (lines: ScoreLine[]): ScoreData => ({
  file: "x", title: "", voice: "a", voiceList: [], sections: lines.map((_, i) => ({ kind: "verse", src: i % 2, stanza: 0, how: "order", t0: 0, t1: 0, key: 0, octave: 0 })),
  lines, stanzas: [], refrain: [], match: 1, other: [], heard: false, chosen: {}, pins: [], words: null,
});
const all = { voice: "a", mode: "all", protect: true } as const;

test("only the pitches: words and times stay, a held syllable is divided", () => {
  const s = song([n(1, 0.5, 9, "La"), n(1.5, 1, 9, "la "), n(4, 0.5, 9, "x", { source: "confirmed" })], [1]);
  const d = data([line(0, [[1, 1.5, 0, "La"], [1.5, 2, 2, "la"], [2, 2.5, 4, "~ "]]), line(1, [[4, 4.5, 7, "x "]])]);
  const r = applyScore(s, d, { ...all, mode: "pitch", lines: [0, 1] });
  assert.deepEqual(s.notes.map((x) => [x.start_beat, x.duration_beats, x.pitch, x.text]), [[20, 10, 0, "La"], [30, 10, 2, "la"], [40, 10, 4, "~ "], [80, 10, 9, "x"]]);
  assert.deepEqual(s.phrase_breaks_after_index, [2]);
  assert.equal(r.notes, 3);
});

test("whole lines replace what was written there, with the line ends", () => {
  const s = song([n(1, 1, 5, "za"), n(2, 1, 5, "raz "), n(5, 0.5, 5, "zle "), n(6, 0.5, 5, "slowa "), n(9, 1, 5, "koniec ")], [1, 3]);
  const d = data([line(0, [[1, 2, 0, "A "], [2, 3, 1, "B "]]), line(1, [[5, 6, 2, "do"], [6, 7, 3, "bre "]]), line(0, [[9, 10, 4, "C "]])]);
  assert.deepEqual(differentWords(s, d), [0, 1, 2]);
  applyScore(s, d, { ...all, lines: [1] });
  assert.equal(s.notes.map((x) => x.text).join(""), "zaraz dobre koniec ");
  assert.deepEqual(s.phrase_breaks_after_index, [1, 3]);
  assert.deepEqual(s.notes[2], { start_beat: 100, duration_beats: 20, pitch: 2, text: "do", note_type: ":", source: "score", score: null, singer: 0 });
});

test("a line with a confirmed note is left alone", () => {
  const s = song([n(1, 1, 5, "a "), n(5, 1, 5, "b ", { source: "confirmed" })], [0]);
  const d = data([line(0, [[1, 2, 0, "x "]]), line(1, [[5, 6, 0, "y "]])]);
  assert.deepEqual(applyScore(s, d, { ...all, lines: [0, 1] }), { notes: 1, skipped: 1 });
  assert.equal(s.notes.map((x) => x.text).join(""), "x b ");
  applyScore(s, d, { ...all, protect: false, lines: [1] });
  assert.equal(s.notes.map((x) => x.text).join(""), "x y ");
});

test("two voices make a duet, each with its own line ends", () => {
  const s = song([n(1, 1, 5, "a ")], []);
  const d = data([line(0, [[1, 2, 0, "x "]]), line(1, [[5, 6, 4, "y "]])]);
  applyScore(s, d, { ...all, second: "b", lines: [0, 1] });
  assert.equal(s.duet, true);
  assert.deepEqual(s.notes.map((x) => [x.singer, x.pitch]), [[1, 0], [2, -3], [1, 4], [2, 1]]);
  assert.deepEqual(s.phrase_breaks_after_index, [0, 1, 2]);
});

test("words are compared without punctuation and accents of typing", () => {
  assert.equal(sameWords("Dzisiaj w Betlejem,", "dzisiaj w betlejem"), 1);
  assert.ok(sameWords("Chrystus się rodzi, nas oswobodzi", "Maryja Panna, Maryja Panna Dzieciątko piastuje") < 0.5);
});

test("listening and placing a line by hand", () => {
  const d = data([line(0, [[1, 2, 0, "x "]]), line(1, [[5, 6, 4, "y "]])]);
  assert.equal(scoreNoteAt(d, "b", 5.5)?.[2], 1);
  assert.equal(scoreNoteAt(d, "a", 3), null);
  d.pins = [[1, 0, 5.2], [1, 0, 60]];
  assert.deepEqual(pinLine(d, 1, 5.4), [[1, 0, 60], [1, 0, 5.4]]);
});

const items = [["a", "x"], ["b", "x"], ["c", "y"]].map(([id, bar]) => ({ id, bar }));
test("toolbars: order, hiding and what a newer version adds", () => {
  const def = defaultLayout(items, ["x", "y"]);
  assert.equal(def.locked, true);
  let l = moveBar(def, "y", "x");
  l = moveItem(l, "a", "y", null);
  assert.deepEqual(l.bars, [{ id: "y", items: ["c", "a"] }, { id: "x", items: ["b"] }]);
  assert.deepEqual(moveItem(l, "a", "y", "c").bars[0].items, ["a", "c"]);
  l = toggleHidden(l, "b");
  assert.deepEqual(toggleHidden(l, "b").hidden, []);
  const newer = defaultLayout([...items, { id: "d", bar: "x" }, { id: "e", bar: "z" }], ["x", "z", "y"]);
  const saved = JSON.parse(JSON.stringify({ ...l, bars: [...l.bars, { id: "gone", items: ["old"] }], hidden: ["b", "old", "a"] }));
  const c = completeLayout(saved, newer, ["a"]);
  assert.deepEqual(c.bars, [{ id: "y", items: ["c", "a"] }, { id: "z", items: ["e"] }, { id: "x", items: ["b", "d"] }]);
  assert.deepEqual(c.hidden, ["b"]); // "a" may not be hidden
  assert.deepEqual(completeLayout("broken", newer), newer);
});

test("voices of a choir have different shades", () => {
  assert.equal(new Set([0, 1, 2, 3].map((i) => choirShade("#7dffb8", i))).size, 4);
});
