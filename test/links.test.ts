import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";
import { LINKS } from "../src/app/links.ts";

const read = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");

test("every link of the program is allowed to open in the browser", () => {
  const permissions = JSON.parse(read("../src-tauri/capabilities/default.json")).permissions;
  const opener = permissions.find((p: { identifier?: string }) => p.identifier === "opener:allow-open-url");
  const allowed = opener.allow.map((a: { url: string }) => a.url);
  const fixed = allowed.filter((u: string) => !u.endsWith("/*"));
  assert.deepEqual(fixed.sort(), Object.values(LINKS).sort());
  // the source link of a song: only YouTube
  for (const u of allowed.filter((x: string) => x.endsWith("/*"))) assert.match(u, /^https:\/\/(www\.|m\.|music\.)?(youtube\.com|youtu\.be)\/\*$/);
});

test("no plain web links: the app window does not open them", () => {
  const src = new URL("../src/", import.meta.url);
  for (const f of readdirSync(src, { recursive: true, encoding: "utf8" })) {
    if (f.endsWith(".tsx")) assert.doesNotMatch(read(`../src/${f.replaceAll("\\", "/")}`), /href="http/, f);
  }
});
