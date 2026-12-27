// Draws the measured voice and the voices of a score (mod. PL). Blurring is
// slow, so the lines are painted in tiles kept between frames: scrolling only
// moves them.
import type { ScoreData } from "./score";
import { notesOf } from "./score";
import { LEVELS, MAX_DRAWN_JUMP, SURE, strength, type Curve } from "./voiceCurve";

export type LineShape = "glow" | "outline" | "core";
export interface Voice {
  curve: Curve;
  color: string;
  /** which frames belong to this colour; missing = all */
  only?: Uint8Array;
  /** ...or the ones that do not */
  except?: Uint8Array;
}
export interface GlowScale {
  start: number;
  pxPerSec: number;
  width: number;
  height: number;
  laneTop: number;
  semitoneH: number;
  yOfPitch: (p: number) => number;
}
export interface GlowStyle { brightness: number; width: number; glow: boolean; shape: LineShape }

interface Stroke { path: Path2D; color: string; alpha: number; dashed?: boolean; wide?: number; top?: number; bottom?: number }

const TILE = 512;
const DASH = 16; // px; a divisor of TILE, so that the dashes meet
// [stroke width and blur in semitone heights, strength]; the last one is white
const SOFT = [[2.1, 0.62, 0.42], [1.1, 0.31, 0.58], [0.4, 0.19, 0.26]];
const PLAIN = [[1.3, 0, 0.3], [0.55, 0, 0.55], [0.2, 0, 0.3]];
const CORE = [[0.75, 0.24, 0.55], [0.14, 0, 1], [0.05, 0, 0.75]];

abstract class TilePainter {
  private tiles = new Map<number, HTMLCanvasElement | null>();
  private signature = "";
  private scratch: HTMLCanvasElement | null = null;

  /** Everything to draw between two moments; x in px from `x0`. */
  protected abstract strokes(from: number, to: number, x: (sec: number) => number, scale: GlowScale, thick: number): Stroke[];

  draw(ctx: CanvasRenderingContext2D, scale: GlowScale, style: GlowStyle, extra = "") {
    const signature = [scale.pxPerSec, scale.height, scale.semitoneH, scale.yOfPitch(0), style.width, style.glow, style.shape, extra].join();
    if (signature !== this.signature) {
      this.signature = signature;
      this.tiles.clear();
    }
    const left = scale.start * scale.pxPerSec;
    const first = Math.floor(left / TILE);
    const last = Math.floor((left + scale.width) / TILE);
    // far tiles are dropped: a long song at a high zoom would fill the memory
    if (this.tiles.size > 4 * (last - first + 4)) {
      for (const k of this.tiles.keys()) if (k < first - 4 || k > last + 4) this.tiles.delete(k);
    }
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, scale.laneTop, scale.width, scale.height - scale.laneTop);
    ctx.clip();
    ctx.globalCompositeOperation = "lighter";
    const light = style.brightness / 100;
    for (let k = Math.max(0, first); k <= last; k++) {
      let tile = this.tiles.get(k);
      if (tile === undefined) {
        tile = this.paint(k, scale, style);
        this.tiles.set(k, tile);
      }
      if (!tile) continue;
      const x = Math.round(k * TILE - left);
      ctx.globalAlpha = Math.min(1, light);
      ctx.drawImage(tile, x, 0, TILE, scale.height);
      if (light > 1) {
        ctx.globalAlpha = light - 1;
        ctx.drawImage(tile, x, 0, TILE, scale.height);
      }
    }
    ctx.restore();
  }

  private paint(k: number, scale: GlowScale, style: GlowStyle): HTMLCanvasElement | null {
    const thick = Math.min(30, Math.max(9, scale.semitoneH)) * (style.width / 100);
    const pad = Math.ceil((thick * 3) / DASH) * DASH;
    const x0 = k * TILE - pad;
    const all = this.strokes(Math.max(0, x0 / scale.pxPerSec), (x0 + TILE + 2 * pad) / scale.pxPerSec, (s) => s * scale.pxPerSec - x0, scale, thick);
    if (!all.length) return null;

    // a blurred picture needs only a third of the pixels
    const soft = style.shape === "glow" && style.glow;
    const zoom = soft ? 1 / 3 : Math.min(2, window.devicePixelRatio || 1);
    const w = TILE + 2 * pad;
    const tile = document.createElement("canvas");
    tile.width = Math.round(TILE * zoom);
    tile.height = Math.max(1, Math.round(scale.height * zoom));
    const out = tile.getContext("2d");
    const scratch = (this.scratch ??= document.createElement("canvas"));
    scratch.width = Math.round(w * zoom);
    scratch.height = tile.height;
    const pen = scratch.getContext("2d");
    if (!out || !pen) return null;
    out.globalCompositeOperation = "lighter";
    const clear = () => {
      pen.setTransform(1, 0, 0, 1, 0, 0);
      pen.globalCompositeOperation = "source-over";
      pen.globalAlpha = 1;
      pen.clearRect(0, 0, scratch.width, scratch.height);
      pen.setTransform(zoom, 0, 0, zoom, 0, 0);
      pen.lineCap = pen.lineJoin = "round";
    };
    // only the rows that were drawn on: a voice takes a small part of the height
    const put = (alpha: number, blur: number, top = 0, bottom = scale.height) => {
      const y = Math.max(0, Math.floor((top - 2 * thick) * zoom));
      const h = Math.min(scratch.height, Math.ceil((bottom + 2 * thick) * zoom)) - y;
      if (h <= 0) return;
      out.globalAlpha = alpha;
      out.filter = blur && style.glow ? `blur(${(blur * thick * zoom).toFixed(2)}px)` : "none";
      out.drawImage(scratch, 0, y, scratch.width, h, -Math.round(pad * zoom), y, scratch.width, h);
    };
    // the parts that do not match are dashed
    const dash = () => {
      pen.globalCompositeOperation = "destination-out";
      pen.globalAlpha = 1;
      for (let x = 0; x < w; x += DASH) pen.fillRect(x + 10, 0, DASH - 10, scale.height);
    };

    if (style.shape === "outline") {
      // one contour for each voice, empty inside
      const groups = new Map<string, Stroke>();
      for (const s of all) {
        const id = `${s.color}|${s.dashed}|${s.wide}`;
        const g = groups.get(id);
        if (g) {
          g.path.addPath(s.path);
          g.top = Math.min(g.top ?? 0, s.top ?? 0);
          g.bottom = Math.max(g.bottom ?? scale.height, s.bottom ?? scale.height);
        }
        else groups.set(id, { ...s, path: new Path2D(s.path) });
      }
      for (const g of groups.values()) {
        clear();
        const size = Math.max(8, 1.12 * thick) + (g.wide ?? 0);
        pen.strokeStyle = g.color;
        pen.lineWidth = size;
        pen.stroke(g.path);
        pen.globalCompositeOperation = "destination-out";
        pen.lineWidth = size - 4.4;
        pen.stroke(g.path);
        if (g.dashed) dash();
        if (style.glow) put(0.8, 0.2, g.top, g.bottom);
        put(1, 0, g.top, g.bottom);
      }
      return tile;
    }

    (style.shape === "core" ? CORE : style.glow ? SOFT : PLAIN).forEach(([size, blur, alpha], layer) => {
      if (style.shape === "core" && blur && !style.glow) return;
      for (const dashed of style.shape === "core" ? [false, true] : [false]) {
        const some = style.shape === "core" ? all.filter((s) => !!s.dashed === dashed) : all;
        if (!some.length) continue;
        clear();
        pen.globalCompositeOperation = "lighter";
        pen.lineWidth = Math.max(style.shape === "core" ? [1, 3, 1.2][layer] : 1, size * thick);
        for (const p of some) {
          pen.globalAlpha = p.alpha;
          pen.strokeStyle = layer === 2 ? "#ffffff" : p.color;
          pen.stroke(p.path);
        }
        if (dashed) dash();
        put(alpha, blur);
      }
    });
    return tile;
  }
}

/** The measured voice. */
export class GlowPainter extends TilePainter {
  private readonly step: number;
  private readonly voices: Voice[];
  /** semitones added to the measurement: see octaveOffset() */
  octave = 0;

  constructor(step: number, voices: Voice[]) {
    super();
    this.step = step;
    this.voices = voices;
  }

  protected strokes(from: number, to: number, x: (sec: number) => number, scale: GlowScale): Stroke[] {
    const i0 = Math.max(1, Math.floor(from / this.step));
    const i1 = Math.ceil(to / this.step);
    const y = (p: number) => scale.yOfPitch(p + this.octave) + scale.semitoneH / 2;
    // one path per colour and strength
    const out: Stroke[] = [];
    for (const v of this.voices) {
      const levels: (Path2D | undefined)[] = [];
      const ends: number[] = [];
      const { pitch, conf, fixed } = v.curve;
      for (let i = i0; i <= Math.min(i1, pitch.length - 1); i++) {
        if (!(Math.abs(pitch[i] - pitch[i - 1]) <= MAX_DRAWN_JUMP)) continue; // NaN too
        if ((v.only && !v.only[i]) || v.except?.[i]) continue;
        const level = strength(v.only ? Math.max(conf[i], SURE) : conf[i], !!fixed[i]);
        const path = (levels[level] ??= new Path2D());
        if (ends[level] !== i - 1) path.moveTo(x((i - 1) * this.step), y(pitch[i - 1]));
        path.lineTo(x(i * this.step), y(pitch[i]));
        ends[level] = i;
      }
      levels.forEach((path, level) => path && out.push({ path, color: v.color, alpha: level / LEVELS }));
    }
    return out;
  }
}

export interface ScoreLineColor { id: string; color: string }

/** The voices written in the score. */
export class ScorePainter extends TilePainter {
  private readonly score: ScoreData;
  private readonly voices: ScoreLineColor[];

  constructor(score: ScoreData, voices: ScoreLineColor[]) {
    super();
    this.score = score;
    this.voices = voices;
  }

  protected strokes(from: number, to: number, x: (sec: number) => number, scale: GlowScale): Stroke[] {
    const out: Stroke[] = [];
    const y = (p: number) => scale.yOfPitch(p) + scale.semitoneH / 2;
    for (const line of this.score.lines) {
      if (line.t1 < from || line.t0 > to) continue;
      const drawn: string[] = [];
      this.voices.forEach((v) => {
        const row = v.id === this.score.voice ? notesOf(line, v.id) : line.voices[v.id];
        if (!row?.length) return;
        const path = new Path2D();
        let end = -1;
        for (const [t0, t1, pitch] of row) {
          const a = x(t0) + 3;
          const b = Math.max(a + 0.5, x(t1) - 3);
          if (end >= 0 && t0 - end < 0.15) path.lineTo(a, y(pitch));
          else path.moveTo(a, y(pitch));
          path.lineTo(b, y(pitch));
          end = t1;
        }
        // the same melody twice: the second contour goes around the first
        const key = row.map((n) => n[2]).join();
        const same = drawn.filter((d) => d === key).length;
        drawn.push(key);
        const pitches = row.map((n) => n[2]);
        out.push({
          path, color: v.color, alpha: 1, dashed: !line.sure, wide: same * 7,
          top: y(Math.max(...pitches)), bottom: y(Math.min(...pitches)),
        });
      });
    }
    return out;
  }
}
