// Every Polish text exists, is filled in and keeps the English placeholders.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../src/i18n.tsx", import.meta.url), "utf8").replace(/\r\n/g, "\n"); // Windows checkout

function block(lang: string): Record<string, string> {
  const start = src.indexOf(`\n  ${lang}: {\n`);
  const end = src.indexOf("\n  },\n", start);
  const body = src.slice(src.indexOf("{", start), end) + "}";
  return new Function(`return (${body})`)();
}
const fields = (s: string) => [...new Set(s.match(/\{\w+\}/g) ?? [])].sort();

test("Polish and English have the same keys and placeholders", () => {
  const pl = block("pl");
  const en = block("en");
  assert.ok(Object.keys(en).length > 300);
  assert.deepEqual(Object.keys(pl).sort(), Object.keys(en).sort());
  for (const key of Object.keys(en)) {
    assert.ok(pl[key].trim(), key);
    if (key === "lyricsCount") continue; // Polish needs no {lineWord}
    assert.deepEqual(fields(pl[key]), fields(en[key]), key);
  }
});
