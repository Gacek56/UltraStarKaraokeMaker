import { deriveVerses, type USSong } from "./songTypes.ts";

// The lyrics of a finished song the way the form takes them: one line per
// phrase, syllables joined back into words, "P1:"/"P2:"/"P1&P2:" in a duet.
export function songLyrics(song: USSong): string {
  const verses = deriveVerses(song, "", 0).filter((v) => v.text);
  if (!song.duet) return verses.map((v) => v.text).join("\n");
  // a line sung by both comes once per singer, with the same first note
  const lines = new Map<number, { text: string; singers: Set<number> }>();
  for (const v of verses) {
    const line = lines.get(v.firstNote);
    if (line) line.singers.add(v.singer ?? 1);
    else lines.set(v.firstNote, { text: v.text, singers: new Set([v.singer ?? 1]) });
  }
  return [...lines.entries()]
    .sort(([a], [b]) => a - b)
    .map(([, l]) => `${l.singers.size > 1 ? "P1&P2" : `P${[...l.singers][0]}`}: ${l.text}`)
    .join("\n");
}

const plain = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();

// The .lrc of the song still fits only while its lines are the same: after a
// correction of the words its times would be matched to the wrong text.
export function lrcMatchesLyrics(lrc: string, lyrics: string): boolean {
  const strip = (s: string) =>
    s.split("\n").map((l) => plain(l.replace(/\[[^\]]*\]|<[^>]*>/g, ""))).filter(Boolean).join("\n");
  const a = strip(lrc);
  return a !== "" && a === strip(lyrics);
}
