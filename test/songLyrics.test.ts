import { test } from "node:test";
import assert from "node:assert/strict";
import { lrcMatchesLyrics, songLyrics } from "../src/review/songLyrics.ts";
import { fileForRegeneration, soundOfInput, type SongAudioFile } from "../src/app/sound.ts";
import type { USSong } from "../src/review/songTypes.ts";

function song(texts: [string, number?][], breaks: number[], duet = false): USSong {
  return {
    bpm: 300, gap_ms: 0, duet, phrase_breaks_after_index: breaks,
    notes: texts.map(([text, singer], i) => ({ start_beat: i * 4, duration_beats: 2, pitch: 0, text, note_type: ":", singer })),
  } as unknown as USSong;
}

test("syllables become words and phrases become lines", () => {
  const s = song([["Dzi"], ["siaj "], ["w Be"], ["tle"], ["jem "], ["~"], ["we"], ["so"], ["ła "]], [5]);
  assert.equal(songLyrics(s), "Dzisiaj w Betlejem\nwesoła");
});

test("duet lines get the singer tag, a shared line only once", () => {
  const s = song([["raz ", 1], ["dwa ", 2], ["trzy ", 3]], [0, 1], true);
  assert.equal(songLyrics(s), "P1: raz\nP2: dwa\nP1&P2: trzy");
});

test("the .lrc is kept only for the same words", () => {
  const lrc = "[ti:x]\n[00:01.00]Dzisiaj w Betlejem,\n[00:05.00]wesoła nowina";
  assert.ok(lrcMatchesLyrics(lrc, "Dzisiaj w Betlejem\nWesoła nowina!"));
  assert.ok(!lrcMatchesLyrics(lrc, "Dzisiaj w Betlejem\nWesoła dziewczyna"));
  assert.ok(!lrcMatchesLyrics("", ""));
});

test("only an original in its own key is offered for a new generation", () => {
  const f = (o: Partial<SongAudioFile>) => ({ file: "a", path: "a", duration: 1, kind: "unknown", transpose: 0, inGame: false, org: false, ...o }) as SongAudioFile;
  assert.equal(fileForRegeneration([f({ kind: "instrumental" }), f({})]), null);
  assert.equal(fileForRegeneration([f({ kind: "original", transpose: 2 })]), null);
  assert.equal(fileForRegeneration([f({ org: true, kind: "original", path: "o" })])?.path, "o");
});

test("sound of a generation", () => {
  assert.equal(soundOfInput({ backtrack: true, keepHarmonies: false }), "instrumental");
  assert.equal(soundOfInput({ backtrack: true, keepHarmonies: true }), "harmonies");
  assert.equal(soundOfInput({ backtrack: false }), "original");
  assert.equal(soundOfInput({ backtrack: true, skipSeparation: true }), "original");
});

test("words of another language get their tags back", () => {
  const s = song([["Zo"], ["stań "], ["my "], ["love "], ["Stay "], ["tu "]], [3, 4]);
  s.language = "pl";
  s.notes[2].lang = s.notes[3].lang = s.notes[4].lang = "en";
  assert.equal(songLyrics(s), "Zostań [EN] my love\nStay\n[PL] tu");
  s.duet = true;
  s.notes.forEach((n, i) => { n.singer = i < 4 ? 1 : 2; });
  assert.equal(songLyrics(s), "P1: Zostań [EN] my love\nP2: Stay\nP2: [PL] tu");
});
