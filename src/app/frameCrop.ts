// The square that becomes the cover, in pixels of the video (mod. PL).
export interface Square { x: number; y: number; size: number }

/** Smallest cover; a smaller picture is used whole. */
export const MIN_COVER = 300;
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** The biggest centred square inside the picture without its black bars. */
export function startSquare(width: number, height: number, bars: number[]): Square {
  const [x, y, w, h] = cropWithoutBars(width, height, bars);
  const size = Math.max(Math.min(w, h), Math.min(MIN_COVER, width, height));
  return {
    x: clamp(Math.round(x + (w - size) / 2), 0, width - size),
    y: clamp(Math.round(y + (h - size) / 2), 0, height - size),
    size,
  };
}

export function moveSquare(s: Square, dx: number, dy: number, width: number, height: number): Square {
  return { ...s, x: clamp(s.x + dx, 0, width - s.size), y: clamp(s.y + dy, 0, height - s.size) };
}

/** Pulls the bottom right corner; the top left one stays. */
export function resizeSquare(s: Square, dx: number, dy: number, width: number, height: number): Square {
  const most = Math.min(width - s.x, height - s.y);
  return { ...s, size: clamp(s.size + (dx + dy) / 2, Math.min(MIN_COVER, most), most) };
}

/** x, y, width, height without the bars (shares: left, top, right, bottom). */
export function cropWithoutBars(width: number, height: number, bars: number[]): number[] {
  const x = Math.ceil(bars[0] * width);
  const y = Math.ceil(bars[1] * height);
  return [x, y, Math.floor((1 - bars[2]) * width) - x, Math.floor((1 - bars[3]) * height) - y];
}
