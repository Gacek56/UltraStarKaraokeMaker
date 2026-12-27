// Colours of the voice curve and of the microphone trail (mod. PL),
// remembered for all songs.
export interface CurveLook {
  main: string;
  second: string;
  unknown: string;
  /** voices of a choir in a score: shades of this colour */
  choir: string;
  mic: string;
  /** percent */
  brightness: number;
  width: number;
  glow: boolean;
  /** how the voices of a score and the measured voice are drawn */
  scoreShape: LineShape;
  curveShape: LineShape;
  /** the measured voice once a score is loaded */
  curveWithScore: "full" | "dim" | "hidden";
}
export type LineShape = "glow" | "outline" | "core";
export const SHAPES: LineShape[] = ["core", "outline", "glow"];
export const DEFAULT_LOOK: CurveLook = {
  main: "#38f0ff", second: "#ff5ad2", unknown: "#b478ff", choir: "#7dffb8", mic: "#d4ff3a",
  brightness: 100, width: 100, glow: true, scoreShape: "outline", curveShape: "glow", curveWithScore: "dim",
};
/** Neon shades to pick from; any other colour with the picker. */
export const PALETTE = [
  "#38f0ff", "#4d9bff", "#b478ff", "#ff5ad2", "#ff5a6e", "#ffa23a", "#ffe93a", "#d4ff3a", "#5dff6e", "#7dffb8",
];
export const COLOR_KEYS = ["main", "second", "choir", "unknown", "mic"] as const;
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
  if (SHAPES.includes(saved.scoreShape as LineShape)) look.scoreShape = saved.scoreShape as LineShape;
  if (SHAPES.includes(saved.curveShape as LineShape)) look.curveShape = saved.curveShape as LineShape;
  if (["full", "dim", "hidden"].includes(saved.curveWithScore as string)) look.curveWithScore = saved.curveWithScore as CurveLook["curveWithScore"];
  return look;
}
/** Shade `i` of the choir: every voice a little darker and bluer. */
export function choirShade(color: string, i: number): string {
  const v = [1, 3, 5].map((k) => parseInt(color.slice(k, k + 2), 16));
  const f = 1 - 0.24 * (i % 4);
  const out = [v[0] * f * f, v[1] * f, v[2] * (1 - 0.1 * (i % 4))];
  return `#${out.map((x) => Math.round(Math.min(255, x)).toString(16).padStart(2, "0")).join("")}`;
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
