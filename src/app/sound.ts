// What the game plays: instrumental, instrumental + backing vocals, original.
export type SoundMode = "instrumental" | "harmonies" | "original";
export const SOUND_MODES: SoundMode[] = ["instrumental", "harmonies", "original"];

export const SOUND_LABEL = {
  instrumental: "soundInstrumental",
  harmonies: "soundHarmonies",
  original: "soundOriginal",
} as const;

// One sound file of a song folder (Rust list_song_audio -> song_audio.py).
export interface SongAudioFile {
  file: string;
  path: string;
  duration: number | null;
  kind: "original" | "instrumental" | "harmonies" | "vocals" | "unknown";
  transpose: number;
  inGame: boolean;
  org: boolean;
}
export interface SongAudioList {
  files: SongAudioFile[];
  hasStems: boolean;
}

// Only a full recording can be separated again.
export function canRebuildFrom(f: SongAudioFile): boolean {
  return f.kind === "original" || f.kind === "unknown";
}

// The file to generate the song from again instead of downloading it: it must
// have the voice for sure and be in the original key.
export function fileForRegeneration(files: SongAudioFile[]): SongAudioFile | null {
  return files.find((f) => (f.org || f.kind === "original") && f.transpose === 0) ?? null;
}

// Sound of a generation, from the options that were sent to it.
export function soundOfInput(input: Record<string, unknown>): SoundMode {
  if (!input.backtrack || input.skipSeparation) return "original";
  return input.keepHarmonies ? "harmonies" : "instrumental";
}
