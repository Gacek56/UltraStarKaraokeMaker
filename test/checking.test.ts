// mod. PL: what has to be checked, and what the user has confirmed.
import { test } from "node:test";
import assert from "node:assert/strict";
import { editable, linesToCheck, markOf, noteColor, reasonOf, setChecked } from "../src/review/checking.ts";
import { isPitchOutlier, SOURCE_COLORS } from "../src/review/noteFlags.ts";
import type { USNote, USSong } from "../src/review/songTypes.ts";

const note = (pitch: number, source: string | null = "ctc", more: Partial<USNote> = {}): USNote =>
  ({ start_beat: 0, duration_beats: 4, pitch, text: "la", note_type: ":", source, ...more }) as USNote;
const song = (notes: USNote[], breaks: number[] = [], duet = false) =>
  ({ notes, phrase_breaks_after_index: breaks, duet, bpm: 300, gap_ms: 0 }) as unknown as USSong;

test("a confirmed note is never flagged again, also with a big jump", () => {
  const s = song([note(5), note(-2), note(5)]);
  assert.equal(reasonOf(s.notes, 1, false, false), "jump");
  setChecked(s.notes, [0, 1, 2], true);
  assert.equal(isPitchOutlier(s.notes, 1, false), false);
  assert.equal(noteColor(s.notes, 1, false), SOURCE_COLORS.confirmed);
  assert.deepEqual(linesToCheck(s, () => true), []);
});

test("the reasons", () => {
  const notes = [note(0, "interpolated"), note(0, "ctc_low"), note(0, "anchor", { score: 0.01 }), note(0, "score"), note(0, "ctc_low", { note_type: "F" })];
  assert.deepEqual(notes.map((_, i) => reasonOf(notes, i, false, false)), ["estimated", "unsure", "unsure", null, null]);
  assert.equal(reasonOf(notes, 1, false, true), "score");
});

test("measured notes are all blue", () => {
  const notes = ["anchor", "fuzzy", "realign", "lrc", "ctc", "score", null].map((s) => note(0, s));
  assert.equal(new Set(notes.map((_, i) => noteColor(notes, i, false))).size, 1);
});

test("a mark for every verse, taken back with the old state", () => {
  const s = song([note(0, "ctc_low"), note(0), note(0), note(0, "ctc", { note_type: "F" })], [1]);
  assert.equal(markOf(s, [0, 1]), "check");
  assert.equal(markOf(s, [2, 3]), null);
  assert.equal(setChecked(s.notes, [0, 1], true), 2);
  assert.equal(setChecked(s.notes, [0, 1], true), 0);
  assert.equal(markOf(s, [0, 1]), "checked");
  setChecked(s.notes, [2, 3], true);
  assert.equal(markOf(s, [2, 3]), "checked");
  setChecked(s.notes, [0, 1], false);
  assert.deepEqual(s.notes.slice(0, 2).map((n) => [n.source, "source_before" in n]), [["ctc_low", false], ["ctc", false]]);
  // confirmed in an older version: it only has to be checked again
  const old = [note(0, "confirmed")];
  setChecked(old, [0], false);
  assert.equal(old[0].source, "interpolated");
});

test("a duet with one voice shown: only that voice", () => {
  const s = song([note(0, "ctc_low", { singer: 1 }), note(0, "ctc_low", { singer: 2 }), note(0, "ctc_low", { singer: 3 })], [0, 1], true);
  assert.deepEqual(linesToCheck(s, editable(s, 1)), [{ start: 0, end: 0 }]);
  assert.equal(linesToCheck(s, editable(s, 0)).length, 3);
});
