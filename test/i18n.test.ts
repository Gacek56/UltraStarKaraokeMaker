// Every text exists in the three languages and keeps the English placeholders.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { PL } from "../src/i18n.pl.ts";

const src = readFileSync(new URL("../src/i18n.tsx", import.meta.url), "utf8").replace(/\r\n/g, "\n"); // Windows checkout

function block(lang: string): Record<string, string> {
  const start = src.indexOf(`\n  ${lang}: {\n`);
  const end = src.indexOf("\n  },\n", start);
  const body = src.slice(src.indexOf("{", start), end) + "}";
  return new Function(`return (${body})`)();
}
const fields = (s: string) => [...new Set(s.match(/\{\w+\}/g) ?? [])].sort();

test("Portuguese, English and Polish have the same keys and placeholders", () => {
  const pt = block("pt");
  const en = block("en");
  assert.ok(Object.keys(en).length > 300);
  assert.deepEqual(Object.keys(pt).sort(), Object.keys(en).sort());
  assert.deepEqual(Object.keys(PL).sort(), Object.keys(en).sort());
  for (const key of Object.keys(en)) {
    assert.ok(pt[key].trim() && en[key].trim(), key);
    assert.deepEqual(fields(pt[key]), fields(en[key]), key);
    const pl = PL[key as keyof typeof PL];
    assert.ok(pl.trim(), key);
    if (key === "lyricsCount") continue; // Polish needs no {lineWord}
    assert.deepEqual(fields(pl), fields(en[key]), key);
  }
});
