import { test } from "node:test";
import assert from "node:assert/strict";
import { cropWithoutBars, moveSquare, resizeSquare, startSquare } from "../src/app/frameCrop.ts";
import { formatLength, lengthDifference, lengthDiffers } from "../src/app/length.ts";

test("the cover starts as the biggest centred square without the bars", () => {
  assert.deepEqual(startSquare(1920, 1080, [0, 0, 0, 0]), { x: 420, y: 0, size: 1080 });
  assert.deepEqual(startSquare(1920, 1080, [0.125, 0, 0.125, 0]), { x: 420, y: 0, size: 1080 });
  assert.deepEqual(startSquare(1000, 1000, [0, 0.2, 0, 0.2]), { x: 200, y: 200, size: 600 });
});

test("the square stays inside the picture and above the smallest size", () => {
  const s = { x: 420, y: 0, size: 1080 };
  assert.deepEqual(moveSquare(s, 5000, 50, 1920, 1080), { x: 840, y: 0, size: 1080 });
  assert.equal(resizeSquare(s, -5000, -5000, 1920, 1080).size, 300);
  assert.equal(resizeSquare({ ...s, size: 500 }, 5000, 5000, 1920, 1080).size, 1080);
  // a small picture: its height is the limit
  assert.equal(resizeSquare({ x: 0, y: 0, size: 240 }, -100, -100, 320, 240).size, 240);
});

test("the bars are cut off, never the picture", () => {
  assert.deepEqual(cropWithoutBars(1920, 1080, [0.125, 0, 0.125, 0]), [240, 0, 1440, 1080]);
});

test("length of the video compared with the song", () => {
  assert.equal(formatLength(155), "2:35");
  assert.equal(formatLength(17), "17 s");
  assert.equal(lengthDifference(155, 172), -17);
  assert.ok(lengthDiffers(155, 172));
  assert.ok(!lengthDiffers(170, 172));
  assert.ok(!lengthDiffers(0, 172));
});
