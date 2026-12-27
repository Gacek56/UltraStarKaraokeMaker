// What still has to be checked in a song, in three colours (mod. PL):
// blue = fine, red/orange = check it, green = checked by the user.
import { effectiveSinger } from "./duet.ts";
import { DEFAULT_NOTE_COLOR, LOW_CONFIDENCE_COLOR, SOURCE_COLORS, isLowConfidenceAnchor, isPitchOutlier } from "./noteFlags.ts";
import type { USNote, USSong } from "./songTypes";
import { suspectLines, type LineRange } from "./suspectLines.ts";

export type Reason = "estimated" | "jump" | "score" | "unsure";
const CHECKED = "confirmed";
/** Notes of both singers, or of the one that is shown. */
export type CanEdit = (i: number) => boolean;

/** Why the note has to be checked; null = nothing to check. */
export function reasonOf(notes: USNote[], i: number, duet: boolean, fromScore: boolean): Reason | null {
  const n = notes[i];
  if (n.note_type === "F" || n.source === CHECKED) return null;
  if (n.source === "interpolated") return "estimated";
  if (isLowConfidenceAnchor(n)) return n.source === "ctc_low" && fromScore ? "score" : "unsure";
  return isPitchOutlier(notes, i, duet) ? "jump" : null;
}

export const hasScoreNotes = (notes: USNote[]) => notes.some((n) => n.source === "score");

export function noteColor(notes: USNote[], i: number, duet: boolean): string {
  const n = notes[i];
  if (n.note_type === "F") return "#4a4a58";
  if (n.note_type === "*" || n.note_type === "G") return "#c9a227";
  if (n.source === CHECKED) return SOURCE_COLORS.confirmed;
  const why = reasonOf(notes, i, duet, false);
  return why === "estimated" ? SOURCE_COLORS.interpolated : why ? LOW_CONFIDENCE_COLOR : DEFAULT_NOTE_COLOR;
}

/** Lines with something to check, among the notes the user may edit. */
export function linesToCheck(song: USSong, canEdit: CanEdit): LineRange[] {
  const flagged = song.notes.map((_, i) => canEdit(i) && reasonOf(song.notes, i, !!song.duet, false) !== null);
  return suspectLines(flagged, song.phrase_breaks_after_index, (f) => f);
}

export type Mark = "check" | "checked" | null;

/** The mark of a group of notes (a verse). Freestyle notes have nothing to check. */
export function markOf(song: USSong, indices: number[]): Mark {
  const notes = indices.filter((i) => song.notes[i].note_type !== "F");
  if (notes.some((i) => reasonOf(song.notes, i, !!song.duet, false))) return "check";
  return notes.length > 0 && notes.every((i) => song.notes[i].source === CHECKED) ? "checked" : null;
}

/** Marks the notes as checked, or takes the mark back: the note is again what
 *  it was. Of a note checked before this version only "to check" is left. */
export function setChecked(notes: USNote[], indices: number[], on: boolean): number {
  let changed = 0;
  for (const i of indices) {
    const n = notes[i];
    if (n.note_type === "F" || (n.source === CHECKED) === on) continue;
    if (on) {
      n.source_before = n.source ?? "";
      n.source = CHECKED;
    } else {
      n.source = n.source_before === undefined ? "interpolated" : n.source_before || null;
      delete n.source_before;
    }
    changed++;
  }
  return changed;
}

export function indicesOf(range: LineRange, canEdit: CanEdit): number[] {
  const out: number[] = [];
  for (let i = range.start; i <= range.end; i++) if (canEdit(i)) out.push(i);
  return out;
}

export function editable(song: USSong, visible: number): CanEdit {
  return (i) => !song.duet || visible === 0 || effectiveSinger(song.notes, i) === visible;
}
