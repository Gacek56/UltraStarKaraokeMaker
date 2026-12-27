// Draws the voice curve as a soft glow (mod. PL). Blurring is slow, so the
// line is painted in tiles kept between frames: scrolling only moves them.
import { LEVELS, MAX_DRAWN_JUMP, SURE, strength, type Curve } from "./voiceCurve";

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
  octave: number;
}
export interface GlowStyle { brightness: number; width: number; glow: boolean }

const TILE = 512;
// [stroke width and blur in semitone heights, strength]; the last one is white
const SOFT = [[2.1, 0.62, 0.42], [1.1, 0.31, 0.58], [0.4, 0.19, 0.26]];
const PLAIN = [[1.3, 0, 0.3], [0.55, 0, 0.55], [0.2, 0, 0.3]];

export class GlowPainter {
  private tiles = new Map<number, HTMLCanvasElement | null>();
  private signature = "";
  private scratch: HTMLCanvasElement | null = null;
  private readonly step: number;
  private readonly voices: Voice[];

  constructor(step: number, voices: Voice[]) {
    this.step = step;
    this.voices = voices;
  }

  draw(ctx: CanvasRenderingContext2D, scale: GlowScale, style: GlowStyle) {
    if (!this.voices.length) return;
    const y0 = scale.yOfPitch(0);
    const signature = [scale.pxPerSec, scale.height, scale.semitoneH, y0, scale.octave, style.width, style.glow].join();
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
    const pad = Math.ceil(thick * 3);
    const from = Math.max(1, Math.floor((k * TILE - pad) / scale.pxPerSec / this.step));
    const to = Math.ceil(((k + 1) * TILE + pad) / scale.pxPerSec / this.step);
    // one path per colour and strength
    const paths: { path: Path2D; color: string; alpha: number }[] = [];
    for (const v of this.voices) {
      const levels: (Path2D | undefined)[] = [];
      const ends: number[] = [];
      const { pitch, conf, fixed } = v.curve;
      for (let i = from; i <= Math.min(to, pitch.length - 1); i++) {
        if (!(Math.abs(pitch[i] - pitch[i - 1]) <= MAX_DRAWN_JUMP)) continue; // NaN too
        if ((v.only && !v.only[i]) || v.except?.[i]) continue;
        const level = strength(v.only ? Math.max(conf[i], SURE) : conf[i], !!fixed[i]);
        const path = (levels[level] ??= new Path2D());
        const y = (p: number) => scale.yOfPitch(p + scale.octave) + scale.semitoneH / 2;
        const x = (j: number) => j * this.step * scale.pxPerSec - k * TILE + pad;
        if (ends[level] !== i - 1) path.moveTo(x(i - 1), y(pitch[i - 1]));
        path.lineTo(x(i), y(pitch[i]));
        ends[level] = i;
      }
      levels.forEach((path, level) => path && paths.push({ path, color: v.color, alpha: level / LEVELS }));
    }
    if (!paths.length) return null;

    // a blurred picture needs only a third of the pixels
    const zoom = style.glow ? 1 / 3 : Math.min(2, window.devicePixelRatio || 1);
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
    pen.lineCap = pen.lineJoin = "round";
    (style.glow ? SOFT : PLAIN).forEach(([size, blur, alpha], layer) => {
      pen.setTransform(1, 0, 0, 1, 0, 0);
      pen.clearRect(0, 0, scratch.width, scratch.height);
      pen.setTransform(zoom, 0, 0, zoom, 0, 0);
      pen.globalCompositeOperation = "lighter";
      pen.lineWidth = Math.max(1, size * thick);
      for (const p of paths) {
        pen.globalAlpha = p.alpha;
        pen.strokeStyle = layer === 2 ? "#ffffff" : p.color;
        pen.stroke(p.path);
      }
      out.globalAlpha = alpha;
      if (blur) out.filter = `blur(${(blur * thick * zoom).toFixed(2)}px)`;
      out.drawImage(scratch, -Math.round(pad * zoom), 0);
    });
    return tile;
  }
}
