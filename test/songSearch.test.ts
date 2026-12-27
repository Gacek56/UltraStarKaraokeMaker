// mod. PL: the list "Songs" of the output folder.
import { test } from "node:test";
import assert from "node:assert/strict";
import { findSongs, sortSongs } from "../src/app/songSearch.ts";

const songs = [
  { artist: "Zespół Łąka", title: "Żółta łódź" },
  { artist: "KOLĘDA", title: "Śnieg_v10" },
  { artist: "KOLĘDA", title: "Śnieg_v2" },
  { artist: "Ćmy", title: "Größe" },
];
const titles = (q: string) => findSongs(songs, q).map((s) => s.title);

test("letters without accents find the ones with them", () => {
  assert.deepEqual(titles("koleda"), ["Śnieg_v10", "Śnieg_v2"]);
  assert.deepEqual(titles("ZOLTA lodz"), ["Żółta łódź"]);
  assert.deepEqual(titles("łąka żół"), ["Żółta łódź"]);
  assert.deepEqual(titles("grosse"), ["Größe"]);
});

test("artist and title together, in any order; nothing typed = everything", () => {
  assert.deepEqual(titles("v2 kol"), ["Śnieg_v2"]);
  assert.equal(findSongs(songs, "  ").length, 4);
  assert.deepEqual(titles("nic"), []);
});

test("in alphabetical order, numbers by value", () => {
  assert.deepEqual(sortSongs(songs).map((s) => s.title), ["Größe", "Śnieg_v2", "Śnieg_v10", "Żółta łódź"]);
});
