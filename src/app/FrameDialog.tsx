import { useCallback, useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { convertFileSrc, invoke } from "@tauri-apps/api/core";
import { ask } from "@tauri-apps/plugin-dialog";
import { useI18n } from "../i18n";
import { APP_SHORT_NAME } from "./appName";
import { cropWithoutBars, moveSquare, resizeSquare, startSquare, type Square } from "./frameCrop";
import type { PackageAnalysis } from "./types";

type Kind = "cover" | "background";
interface Frame { file: string; time: number; width: number; height: number }
const stamp = (s: number) => `${Math.floor(s / 60)}:${(s % 60).toFixed(2).padStart(5, "0")}`;

/** A still of the song's video as its cover or background (mod. PL). */
export default function FrameDialog({ analysis, start, onSaved, onClose }: {
  analysis: PackageAnalysis & { dir: string };
  start: number;
  onSaved: () => Promise<void>;
  onClose: () => void;
}) {
  const { t, lang } = useI18n();
  const { dir } = analysis;
  const [kind, setKind] = useState<Kind>(analysis.coverPath && !analysis.bgPath ? "background" : "cover");
  const [frame, setFrame] = useState<Frame | null>(null);
  const [version, setVersion] = useState(0);
  const [bars, setBars] = useState<number[]>([0, 0, 0, 0]);
  const [cutBars, setCutBars] = useState(false);
  const [square, setSquare] = useState<Square | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ text: string; error?: boolean } | null>(null);
  const picture = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number; from: Square; resize: boolean } | null>(null);
  const working = useRef(false);

  const failed = useCallback(
    (e: unknown) => setNote({ error: true, text: typeof e === "string" ? e : t("unknownError") }), [t]);

  const load = useCallback(async (time: number, step: number, first: boolean) => {
    if (working.current) return;
    working.current = true;
    setBusy(true);
    try {
      const r = await invoke<Frame & { bars?: number[] }>("grab_video_frame", { dir, time, step, bars: first, lang });
      setFrame(r);
      setVersion((v) => v + 1);
      if (first) {
        const found = r.bars ?? [0, 0, 0, 0];
        setBars(found);
        setCutBars(found.some((b) => b > 0));
        setSquare(startSquare(r.width, r.height, found));
      }
      setNote(null);
    } catch (e) {
      failed(e);
    } finally {
      working.current = false;
      setBusy(false);
    }
  }, [dir, lang, failed]);

  useEffect(() => { void load(start, 0, true); }, [load, start]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !working.current) onClose();
      if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && frame && !(e.target instanceof HTMLInputElement)) {
        e.preventDefault();
        void load(frame.time, e.key === "ArrowLeft" ? -1 : 1, false);
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [frame, load, onClose]);

  function down(e: ReactPointerEvent<HTMLElement>, resize: boolean) {
    if (!square) return;
    e.stopPropagation();
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { x: e.clientX, y: e.clientY, from: square, resize };
  }
  function move(e: ReactPointerEvent<HTMLElement>) {
    const d = drag.current;
    const box = picture.current?.getBoundingClientRect();
    if (!d || !frame || !box?.width) return;
    const scale = frame.width / box.width;
    const dx = (e.clientX - d.x) * scale;
    const dy = (e.clientY - d.y) * scale;
    setSquare(d.resize ? resizeSquare(d.from, dx, dy, frame.width, frame.height) : moveSquare(d.from, dx, dy, frame.width, frame.height));
  }
  const up = () => { drag.current = null; };

  async function save() {
    if (!frame || !square || working.current) return;
    const what = t(kind === "cover" ? "assetCover" : "assetBg");
    const present = kind === "cover" ? analysis.coverPath : analysis.bgPath;
    if (present && !(await ask(t("frameReplaceAsk", { what }), { title: APP_SHORT_NAME }))) return;
    working.current = true;
    setBusy(true);
    try {
      const crop = kind === "cover"
        ? [square.x, square.y, square.size, square.size].map(Math.round)
        : cropWithoutBars(frame.width, frame.height, cutBars ? bars : [0, 0, 0, 0]);
      const r = await invoke<{ file: string; previous: string | null }>("save_video_frame", { dir, kind, time: frame.time, crop, lang });
      await onSaved();
      setNote({ text: [t("mediaSet", { what, file: r.file }), r.previous && t("mediaKept", { file: r.previous })].filter(Boolean).join(" ") });
    } catch (e) {
      failed(e);
    } finally {
      working.current = false;
      setBusy(false);
    }
  }

  const pct = (v: number, of: number) => `${(100 * v) / of}%`;
  const hasBars = bars.some((b) => b > 0);
  return (
    <div className="mod-overlay" role="dialog" aria-modal="true" aria-label={t("frameTitle")}>
      <div className="mod-dialog frame-dialog">
        <div className="frame-head">
          <h2>{t("frameTitle")}</h2>
          <div className="frame-kind" role="radiogroup" aria-label={t("frameUseAs")}>
            <span>{t("frameUseAs")}</span>
            {(["cover", "background"] as const).map((k) => (
              <label key={k}>
                <input type="radio" name="frame-kind" checked={kind === k} disabled={busy} onChange={() => setKind(k)} />
                {t(k === "cover" ? "assetCover" : "assetBg")}
              </label>
            ))}
          </div>
        </div>
        <div className="frame-stage">
          {frame && square ? (
            <div className="frame-picture" ref={picture}
                 style={{ aspectRatio: `${frame.width} / ${frame.height}`, width: `min(100%, calc((100vh - 260px) * ${frame.width / frame.height}))` }}>
              <img src={`${convertFileSrc(frame.file)}?v=${version}`} alt="" draggable={false} />
              {kind === "cover" ? (
                <div className="frame-square" onPointerDown={(e) => down(e, false)} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
                     style={{ left: pct(square.x, frame.width), top: pct(square.y, frame.height), width: pct(square.size, frame.width), height: pct(square.size, frame.height) }}>
                  <span className="frame-corner" onPointerDown={(e) => down(e, true)} onPointerMove={move} onPointerUp={up} onPointerCancel={up} />
                </div>
              ) : cutBars && (
                <div className="frame-square still"
                     style={{ left: pct(bars[0], 1), top: pct(bars[1], 1), right: pct(bars[2], 1), bottom: pct(bars[3], 1) }} />
              )}
            </div>
          ) : <p className="field-hint">{note?.error ? "" : t("frameLoading")}</p>}
        </div>
        <div className="frame-tools">
          <button className="secondary" disabled={busy || !frame} title={t("framePrev")} aria-label={t("framePrev")} onClick={() => frame && void load(frame.time, -1, false)}>◀</button>
          <span className="frame-time">{frame ? stamp(frame.time) : "—"}</span>
          <button className="secondary" disabled={busy || !frame} title={t("frameNext")} aria-label={t("frameNext")} onClick={() => frame && void load(frame.time, 1, false)}>▶</button>
          <span className="field-hint frame-hint">
            {kind === "cover" ? t("frameCoverHint", { px: square ? Math.round(square.size) : 0 }) : (
              <label className="checkbox-line" title={hasBars ? undefined : t("frameNoBars")}>
                <input type="checkbox" checked={cutBars} disabled={busy || !hasBars} onChange={(e) => setCutBars(e.target.checked)} />
                {t("frameCutBars")}{!hasBars && <small> — {t("frameNoBars")}</small>}
              </label>
            )}
          </span>
        </div>
        <p className={`asset-notice ${note?.error ? "err" : ""}`} role="status">{note?.text ?? "\u00a0"}</p>
        <div className="mod-actions">
          <button className="submit-button compact" disabled={busy || !frame} onClick={() => void save()}>{t("frameSave")}</button>
          <button className="secondary" disabled={busy} onClick={onClose}>{t(note && !note.error ? "aboutClose" : "cancel")}</button>
        </div>
      </div>
    </div>
  );
}
