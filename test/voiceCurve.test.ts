import { test } from "node:test";
import assert from "node:assert/strict";
import { octaveOffset, prepareCurve, runs, strength, unsureFrames } from "../src/review/voiceCurve.ts";
import { DEFAULT_LOOK, parseLook } from "../src/review/curveLook.ts";

const rep = (n: number, v: number | null) => Array<number | null>(n).fill(v);
const raw = (p: (number | null)[], c = 90) => ({ p, c: p.map((v) => (v === null ? 0 : c)) });
const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 0.05, `${a} != ${b}`);

test("a short piece an octave away from both neighbours comes back, marked", () => {
  const curve = prepareCurve(raw([...rep(40, 500), ...rep(10, 1700), ...rep(40, 500)]), true);
  near(curve.pitch[45], 5);
  assert.equal(curve.fixed[45], 1);
  assert.equal(curve.fixed[10], 0);
});

test("a long jump by an octave is really sung", () => {
  const curve = prepareCurve(raw([...rep(60, 500), ...rep(60, 1700), ...rep(60, 500)]), true);
  near(curve.pitch[90], 17);
});

test("the median removes one wrong frame, the raw view keeps it", () => {
  const data = raw([...rep(20, 0), 500, ...rep(20, 0)]);
  near(prepareCurve(data, true).pitch[20], 0);
  near(prepareCurve(data, false).pitch[20], 5);
});

test("nothing is drawn in silence and pieces do not run into each other", () => {
  const { pitch } = prepareCurve(raw([...rep(20, 0), ...rep(10, null), ...rep(20, 700), null, 300, 300, null]), true);
  assert.deepEqual(runs(pitch), [[0, 20], [30, 50]]); // the last blip is noise
  near(pitch[19], 0);
  near(pitch[30], 7);
});

test("a step between two notes stays a step", () => {
  const { pitch } = prepareCurve(raw([...rep(20, 0), ...rep(20, 400)]), true);
  near(pitch[18], 0);
  near(pitch[21], 4);
});

test("only longer uncertain singing is undetermined", () => {
  const c = [...Array(20).fill(90), ...Array(5).fill(30), ...Array(20).fill(90), ...Array(15).fill(30)];
  const unsure = unsureFrames(prepareCurve({ p: rep(60, 0), c }, true));
  assert.equal(unsure[22], 0);
  assert.equal(unsure[50], 1);
});

test("a chart written an octave lower moves the curve by whole octaves only", () => {
  const curve = prepareCurve(raw(rep(100, 1300)), true);
  assert.equal(octaveOffset(curve, 0.016, [{ t0: 0, t1: 1, pitch: 0 }]), -12);
  assert.equal(octaveOffset(curve, 0.016, [{ t0: 0, t1: 1, pitch: 11 }]), 0);
  assert.equal(octaveOffset(curve, 0.016, []), 0);
});

test("uncertain and corrected parts are weaker, but never invisible", () => {
  assert.ok(strength(0.9, false) > strength(0.4, false));
  assert.ok(strength(0.9, false) > strength(0.9, true));
  assert.ok(strength(0.25, true) >= 1);
});

test("saved colours are checked", () => {
  assert.deepEqual(parseLook(null), DEFAULT_LOOK);
  assert.deepEqual(parseLook("broken"), DEFAULT_LOOK);
  const look = parseLook(JSON.stringify({ main: "red", mic: "#112233", width: 900, glow: false }));
  assert.equal(look.main, DEFAULT_LOOK.main);
  assert.equal(look.mic, "#112233");
  assert.equal(look.width, 160);
  assert.equal(look.glow, false);
});
