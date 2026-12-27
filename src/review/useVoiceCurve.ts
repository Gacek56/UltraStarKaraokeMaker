import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { readFlag, readLook, storeFlag, storeLook, type CurveLook } from "./curveLook";
import { GlowPainter, type GlowScale, type Voice } from "./curveGlow";
import { beatToSec, type USSong } from "./songTypes";
import { octaveOffset, prepareCurve, unsureFrames, type VoiceCurveData } from "./voiceCurve";

export type VoiceName = "main" | "second" | "unknown";
type Busy = "main" | "second" | null;

/** Voice curve of the open song: measured once, filtered and coloured here. */
export function useVoiceCurve(outDir: string, song: USSong | null, lang: string, unknownError: string) {
  const [data, setData] = useState<VoiceCurveData | null>(null);
  const [show, setShowState] = useState(() => readFlag("show"));
  const [median, setMedianState] = useState(() => readFlag("median"));
  const [look, setLookState] = useState<CurveLook>(readLook);
  const [hidden, setHidden] = useState<Record<VoiceName, boolean>>({ main: false, second: false, unknown: false });
  const [busy, setBusy] = useState<Busy>(null);
  const [needsSeparation, setNeedsSeparation] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const painter = useRef<GlowPainter | null>(null);
  const current = useRef(outDir);
  current.current = outDir;

  const measure = useCallback(async (second: boolean, separate: boolean) => {
    setBusy(second ? "second" : "main");
    setError(null);
    try {
      const r = await invoke<(VoiceCurveData & { needsSeparation?: boolean }) | null>("voice_curve", { dir: outDir, second, separate, lang });
      if (current.current !== outDir) return;
      setNeedsSeparation(!!r?.needsSeparation);
      if (r?.voices?.main) setData(r);
    } catch (e) {
      if (current.current === outDir) setError(typeof e === "string" ? e : unknownError);
    } finally {
      if (current.current === outDir) setBusy(null);
    }
  }, [outDir, lang, unknownError]);

  // measured when the curve is first shown for this song
  const loaded = !!song;
  const asked = useRef<string | null>(null);
  useEffect(() => {
    if (!show || !loaded || asked.current === outDir) return;
    asked.current = outDir;
    void measure(false, false);
  }, [show, loaded, outDir, measure]);

  const curves = useMemo(() => {
    if (!data?.voices.main) return null;
    const main = prepareCurve(data.voices.main, median);
    const second = data.voices.second ? prepareCurve(data.voices.second, median) : null;
    const unsure = unsureFrames(main);
    const unsureSecond = second && unsureFrames(second);
    return {
      main, second, unsure, unsureSecond,
      present: {
        main: true,
        second: !!second && second.pitch.some((p) => !Number.isNaN(p)),
        unknown: unsure.includes(1) || !!unsureSecond?.includes(1),
      } as Record<VoiceName, boolean>,
    };
  }, [data, median]);

  // The octave comes from the song as it was opened, so that moving notes
  // never moves the curve.
  const octave = useMemo(() => {
    if (!curves || !song) return 0;
    return octaveOffset(curves.main, data!.step, song.notes.filter((n) => n.note_type !== "F" && n.note_type !== "R" && n.note_type !== "G").map((n) => ({
      t0: beatToSec(song, n.start_beat), t1: beatToSec(song, n.start_beat + n.duration_beats), pitch: n.pitch,
    })));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, loaded]);

  useEffect(() => {
    if (!curves || !data) {
      painter.current = null;
      return;
    }
    const voices: Voice[] = [];
    if (!hidden.main) voices.push({ curve: curves.main, color: look.main, except: curves.unsure });
    if (curves.second && !hidden.second) voices.push({ curve: curves.second, color: look.second, except: curves.unsureSecond ?? undefined });
    if (!hidden.unknown) {
      voices.push({ curve: curves.main, color: look.unknown, only: curves.unsure });
      if (curves.second && curves.unsureSecond) voices.push({ curve: curves.second, color: look.unknown, only: curves.unsureSecond });
    }
    painter.current = new GlowPainter(data.step, voices);
    painter.current.octave = octave;
  }, [curves, data, hidden, octave, look.main, look.second, look.unknown]);

  const state = useRef({ show, look });
  state.current = { show, look };
  if (painter.current) painter.current.octave = octave;
  /** Called for every frame of the editor; true = the notes lie on a glow. */
  const paint = useCallback((ctx: CanvasRenderingContext2D, scale: GlowScale, withScore: boolean) => {
    const s = state.current;
    if (!s.show || !painter.current || (withScore && s.look.curveWithScore === "hidden")) return false;
    const brightness = s.look.brightness * (withScore && s.look.curveWithScore === "dim" ? 0.5 : 1);
    painter.current.draw(ctx, scale, { ...s.look, brightness, shape: s.look.curveShape });
    return true;
  }, []);

  return {
    paint, look, show, median, hidden, busy, needsSeparation, error,
    present: curves?.present ?? null,
    lookRef: state,
    setShow: (on: boolean) => { setShowState(on); storeFlag("show", on); },
    setMedian: (on: boolean) => { setMedianState(on); storeFlag("median", on); },
    setLook: (next: CurveLook) => { setLookState(next); storeLook(next); },
    toggleVoice: (v: VoiceName) => setHidden((h) => ({ ...h, [v]: !h[v] })),
    findSecond: () => void measure(true, needsSeparation),
    separate: () => void measure(false, true),
  };
}
export type VoiceCurveState = ReturnType<typeof useVoiceCurve>;
