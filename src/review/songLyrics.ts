import { deriveVerses, type USSong } from "./songTypes.ts";
import { isHeader } from "../lyricTags.ts";

// The lyrics of a finished song the way the form takes them: one line per
// phrase, syllables joined back into words, "P1:"/"P2:"/"P1&P2:" in a duet.
// Words of another language get their tag back ("[EN]").
export function songLyrics(song: USSong): string {
  if (!song.notes.some((n) => n.lang)) return plainLyrics(song);
  const main = (song.language ?? "").toLowerCase();
  // A mark before every word, with its language; in the finished text only the
  // ones that change something become tags.
  let newWord = true;
  const notes = song.notes.map((n, i) => {
    const mark = newWord && n.text.trim() !== "" && n.text.trim() !== "~" ? `\u0001${(n.lang ?? main).toUpperCase()}\u0002` : "";
    if (mark) newWord = false;
    if (n.text.endsWith(" ") || song.phrase_breaks_after_index.includes(i)) newWord = true;
    return mark ? { ...n, text: mark + n.text } : n;
  });
  let current = main.toUpperCase();
  return plainLyrics({ ...song, notes }).replace(/\u0001([^\u0002]*)\u0002/g, (_, lang: string) => {
    if (lang === current) return "";
    current = lang;
    return `[${lang}] `;
  });
}

function plainLyrics(song: USSong): string {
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
    s.split("\n").filter((l) => !isHeader(l)).map((l) => plain(l.replace(/\[[^\]]*\]|<[^>]*>/g, ""))).filter(Boolean).join("\n");
  const a = strip(lrc);
  return a !== "" && a === strip(lyrics);
}
