// Colours of the voice curve and of the microphone trail (mod. PL),
// remembered for all songs.
export interface CurveLook {
  main: string;
  second: string;
  unknown: string;
  mic: string;
  /** percent */
  brightness: number;
  width: number;
  glow: boolean;
}
export const DEFAULT_LOOK: CurveLook = {
  main: "#38f0ff", second: "#ff5ad2", unknown: "#b478ff", mic: "#d4ff3a", brightness: 100, width: 100, glow: true,
};
/** Neon shades to pick from; any other colour with the picker. */
export const PALETTE = [
  "#38f0ff", "#4d9bff", "#b478ff", "#ff5ad2", "#ff5a6e", "#ffa23a", "#ffe93a", "#d4ff3a", "#5dff6e", "#7dffb8",
];
export const COLOR_KEYS = ["main", "second", "unknown", "mic"] as const;
export type ColorKey = (typeof COLOR_KEYS)[number];
export const PERCENT_MIN = 40;
export const PERCENT_MAX = 160;

const KEY = "uskmaker-review-curve-look";
const FLAGS = { show: "uskmaker-review-curve", median: "uskmaker-review-curve-median" } as const;

export function parseLook(text: string | null): CurveLook {
  const look = { ...DEFAULT_LOOK };
  let saved: Partial<Record<keyof CurveLook, unknown>>;
  try {
    saved = JSON.parse(text ?? "{}") ?? {};
  } catch {
    return look;
  }
  for (const k of COLOR_KEYS) if (typeof saved[k] === "string" && /^#[0-9a-f]{6}$/i.test(saved[k] as string)) look[k] = saved[k] as string;
  for (const k of ["brightness", "width"] as const) {
    const v = saved[k];
    if (typeof v === "number" && Number.isFinite(v)) look[k] = Math.min(PERCENT_MAX, Math.max(PERCENT_MIN, v));
  }
  if (typeof saved.glow === "boolean") look.glow = saved.glow;
  return look;
}
export function readLook(): CurveLook {
  try {
    return parseLook(localStorage.getItem(KEY));
  } catch {
    return { ...DEFAULT_LOOK };
  }
}
export function storeLook(look: CurveLook): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(look));
  } catch {
    /* no storage: just not remembered */
  }
}
/** Both are on until the user turns them off. */
export function readFlag(flag: keyof typeof FLAGS): boolean {
  try {
    return localStorage.getItem(FLAGS[flag]) !== "0";
  } catch {
    return true;
  }
}
export function storeFlag(flag: keyof typeof FLAGS, on: boolean): void {
  try {
    localStorage.setItem(FLAGS[flag], on ? "1" : "0");
  } catch {
    /* no storage: just not remembered */
  }
}
