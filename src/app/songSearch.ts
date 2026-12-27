// Search in the list of songs (mod. PL): "koleda" finds "KOLĘDA".
const plain = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/ł/g, "l").replace(/ø/g, "o").replace(/ß/g, "ss");

/** Songs in which every word of the query is part of the artist or the title. */
export function findSongs<T extends { artist: string; title: string }>(songs: T[], query: string): T[] {
  const words = plain(query).split(/\s+/).filter(Boolean);
  if (words.length === 0) return songs;
  return songs.filter((s) => {
    const text = plain(`${s.artist} ${s.title}`);
    return words.every((w) => text.includes(w));
  });
}

export function sortSongs<T extends { artist: string; title: string }>(songs: T[]): T[] {
  const compare = new Intl.Collator(["pl", "en"], { sensitivity: "base", numeric: true }).compare;
  return [...songs].sort((a, b) => compare(a.artist, b.artist) || compare(a.title, b.title));
}
