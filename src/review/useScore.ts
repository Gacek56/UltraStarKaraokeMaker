import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { choirShade, type CurveLook } from "./curveLook";
import { ScorePainter, type GlowScale } from "./curveGlow";
import { differentWords, pinLine, type ScoreData, type ScoreVoice } from "./score";
import type { USSong } from "./songTypes";
import { deriveVerses } from "./songTypes";

interface FitExtra { file?: string; text?: string; chosen?: Record<string, number>; pins?: [number, number, number][]; voice?: string; separate?: boolean }

/** The score of the open song: loading, fitting to the recording, drawing. */
export function useScore(outDir: string, songRef: { current: USSong | null }, loaded: boolean, look: CurveLook, lang: string, unknownError: string) {
  const [score, setScore] = useState<ScoreData | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [separation, setSeparation] = useState<FitExtra | null>(null);
  const [hidden, setHidden] = useState<Record<string, boolean>>({});
  const [singing, setSinging] = useState<{ first: string | null; second: string | null }>({ first: null, second: null });
  const current = useRef(outDir);
  current.current = outDir;

  const take = useCallback((s: ScoreData | null) => {
    setScore(s);
    if (s) setSinging((v) => ({ first: s.voiceList.some((x) => x.id === v.first) ? v.first : s.voice, second: s.voiceList.some((x) => x.id === v.second) ? v.second : null }));
  }, []);

  useEffect(() => {
    if (!loaded) return;
    let cancelled = false;
    invoke<ScoreData>("load_score", { dir: outDir }).then((s) => !cancelled && take(s?.lines?.length ? s : null)).catch(() => {});
    return () => { cancelled = true; };
  }, [outDir, loaded, take]);

  const fit = useCallback(async (extra: FitExtra = {}): Promise<ScoreData | null> => {
    const song = songRef.current;
    if (!song) return null;
    setBusy(true);
    setError(null);
    setSeparation(null);
    try {
      const fresh = !!extra.file;
      const options = {
        voice: extra.voice ?? (fresh ? null : singing.first),
        language: song.language,
        lines: deriveVerses({ ...song, duet: false }, "").map((v) => v.text).filter(Boolean),
        chosen: extra.chosen ?? (fresh || extra.text ? {} : score?.chosen ?? {}),
        pins: extra.pins ?? (fresh ? [] : score?.pins ?? []),
        keepText: !fresh,
      };
      const r = await invoke<ScoreData & { needsSeparation?: boolean }>("fit_score", {
        dir: outDir, file: extra.file ?? null, text: extra.text ?? null, options, separate: !!extra.separate, lang,
      });
      if (current.current !== outDir) return null;
      if (r?.needsSeparation) {
        setSeparation(extra);
        return null;
      }
      take(r);
      return r;
    } catch (e) {
      if (current.current === outDir) setError(typeof e === "string" ? e : unknownError);
      return null;
    } finally {
      if (current.current === outDir) setBusy(false);
    }
  }, [outDir, songRef, singing.first, score, lang, unknownError, take]);

  const forget = useCallback(async () => {
    try {
      await invoke("forget_score", { dir: outDir, lang });
      setScore(null);
    } catch (e) {
      setError(typeof e === "string" ? e : unknownError);
    }
  }, [outDir, lang, unknownError]);

  const colors = useMemo(() => {
    const out: Record<string, string> = {};
    let choir = 0;
    for (const v of score?.voiceList ?? []) {
      out[v.id] = v.role === "main" ? look.main : v.role === "second" ? look.second : choirShade(look.choir, choir++);
    }
    return out;
  }, [score, look.main, look.second, look.choir]);

  const painter = useRef<ScorePainter | null>(null);
  useEffect(() => {
    painter.current = score && new ScorePainter(score, score.voiceList.filter((v) => !hidden[v.id]).map((v) => ({ id: v.id, color: colors[v.id] })));
  }, [score, hidden, colors]);
  const lookRef = useRef(look);
  lookRef.current = look;
  const paint = useCallback((ctx: CanvasRenderingContext2D, scale: GlowScale) => {
    if (!painter.current) return false;
    painter.current.draw(ctx, scale, { ...lookRef.current, shape: lookRef.current.scoreShape });
    return true;
  }, []);

  return {
    score, busy, error, separation, hidden, singing, colors, paint, fit, forget, setSinging,
    toggle: (id: string) => setHidden((h) => ({ ...h, [id]: !h[id] })),
    clearError: () => setError(null),
    /** The words of the verse at `section`; the rest stays. */
    choose: (section: number, stanza: number) => void fit({ chosen: { ...(score?.chosen ?? {}), [section]: stanza } }),
    pin: (line: number, at: number) => void (score && fit({ pins: pinLine(score, line, at) })),
    different: score && songRef.current ? differentWords(songRef.current, score) : [],
  };
}
export type ScoreState = ReturnType<typeof useScore>;
export type { ScoreVoice };
