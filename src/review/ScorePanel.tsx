import { useEffect, useMemo, useState } from "react";
import { open as openDialog } from "@tauri-apps/plugin-dialog";
import { useI18n } from "../i18n";
import { sameWords, songTextAt, type ApplyOptions, type ScoreLine, type ScoreVoice } from "./score";
import type { ScoreState } from "./useScore";
import type { USSong } from "./songTypes";

export const SCORE_EXTS = ["musicxml", "xml", "mxl", "mscz"];
const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const ROLE = { main: "curveMain", second: "curveSecond", choir: "scoreChoir" } as const;

export function useVoiceName() {
  const { t } = useI18n();
  return (v: ScoreVoice, all: ScoreVoice[]) => {
    if (v.name) return v.name;
    const same = all.filter((x) => !x.name && x.role === v.role);
    return same.length > 1 ? `${t(ROLE[v.role])} ${same.indexOf(v) + 1}` : t(ROLE[v.role]);
  };
}

/** Which voice is drawn and which is sung. */
export function VoiceTable({ state }: { state: ScoreState }) {
  const { t } = useI18n();
  const nameOf = useVoiceName();
  const { score, singing } = state;
  if (!score) return <p className="field-hint">{t("scoreNone")}</p>;
  const setRole = (id: string, role: string) => {
    let { first, second } = singing;
    if (first === id) first = null;
    if (second === id) second = null;
    if (role === "1") first = id;
    if (role === "2") second = id;
    // somebody has to sing P1
    if (first === null) first = second !== null && second !== id ? second : score.voice === id && role !== "1" ? score.voiceList.find((v) => v.id !== id)?.id ?? id : score.voice;
    if (first === second) second = null;
    state.setSinging({ first, second });
  };
  return (
    <table className="voice-table">
      <thead><tr><th>{t("scoreVoice")}</th><th>{t("scoreShow")}</th><th>{t("scoreSing")}</th></tr></thead>
      <tbody>
        {score.voiceList.map((v) => (
          <tr key={v.id}>
            <td><span className="legend-tube" style={{ borderColor: state.colors[v.id] }} /> {nameOf(v, score.voiceList)}</td>
            <td><input type="checkbox" checked={!state.hidden[v.id]} aria-label={`${t("scoreShow")}: ${nameOf(v, score.voiceList)}`} onChange={() => state.toggle(v.id)} /></td>
            <td>
              <select value={singing.first === v.id ? "1" : singing.second === v.id ? "2" : ""} aria-label={`${t("scoreSing")}: ${nameOf(v, score.voiceList)}`}
                      onChange={(e) => setRole(v.id, e.target.value)}>
                <option value="">–</option>
                <option value="1">P1</option>
                <option value="2">P2</option>
              </select>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** What was found in the recording, line by line, and what to take from it. */
export default function ScorePanel({ state, song, playhead, onJump, onApply, onClose }: {
  state: ScoreState;
  song: USSong;
  playhead: () => number;
  onJump: (t: number) => void;
  onApply: (o: ApplyOptions) => string;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const nameOf = useVoiceName();
  const { score, busy } = state;
  const [off, setOff] = useState<Set<number>>(new Set());
  const [mode, setMode] = useState<"pitch" | "all" | null>(null);
  const [protect, setProtect] = useState(true);
  const [done, setDone] = useState<string | null>(null);
  const [current, setCurrent] = useState<number | null>(null);

  // An uncertain line is not taken unless the user says so - except where the
  // song has the words of another line, which is certainly wrong.
  useEffect(() => {
    const good = (l: ScoreLine) => !l.missing && (l.sure || (l.fit >= 0.4 && sameWords(songTextAt(song, l), l.text) < 0.6));
    setOff(new Set((score?.lines ?? []).map((l, i) => (good(l) ? -1 : i)).filter((i) => i >= 0)));
    setDone(null);
    setCurrent(null);
    // only for a new score: not after every change of the song
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [score]);

  const words = useMemo(() => (score ? score.lines.map((l) => songTextAt(song, l)) : []), [score, song]);
  const other = score ? score.lines.map((l, i) => !l.missing && sameWords(words[i], l.text) < 0.6) : [];
  const taken = mode ?? (other.some(Boolean) ? "all" : "pitch");

  async function pick(kind: "score" | "text") {
    const file = await openDialog({
      multiple: false,
      filters: [kind === "score" ? { name: t("scoreFiles"), extensions: SCORE_EXTS } : { name: t("scoreTextFiles"), extensions: ["txt"] }],
    });
    if (typeof file === "string") await state.fit(kind === "score" ? { file } : { text: file });
  }

  const missing = score?.sections.some((s) => s.how === "missing");
  return (
    <aside className="score-panel" role="dialog" aria-label={t("scoreTitle")} onKeyDown={(e) => e.stopPropagation()}>
      <header>
        <h2>{t("scoreTitle")}{score?.title ? `: ${score.title}` : ""}</h2>
        <button className="mini-button" onClick={onClose}>{t("aboutClose")}</button>
      </header>
      <div className="score-buttons">
        <button className="mini-button" disabled={busy} onClick={() => void pick("score")}>{t(score ? "scoreOther" : "scoreLoad")}</button>
        {score && <button className="mini-button" disabled={busy} title={t("scoreTextHint")} onClick={() => void pick("text")}>{t("scoreText")}</button>}
        {score && <button className="mini-button" disabled={busy} title={t("scoreAgainHint")} onClick={() => void state.fit()}>{t("scoreAgain")}</button>}
        {score && <button className="mini-button" disabled={busy} title={t("scoreForgetHint")} onClick={() => void state.forget()}>{t("scoreForget")}</button>}
      </div>
      {!score && !busy && <p className="field-hint">{t("scoreIntro")}</p>}
      {busy && <p className="score-note" role="status"><span className="spinner" /> {t("scoreBusy")}</p>}
      {state.separation && !busy && (
        <p className="score-note">{t("curveNoVoice")}{" "}
          <button className="mini-button" onClick={() => void state.fit({ ...state.separation!, separate: true })}>{t("scoreSeparate")}</button>
        </p>
      )}
      {state.error && <p className="score-note err" role="alert">{state.error}</p>}
      {score && (
        <>
          <VoiceTable state={state} />
          {score.match < 0.4 && <p className="score-note err" role="alert">{t("scorePoor")}</p>}
          {missing && <p className="score-note warn">{t("scoreMissing")}</p>}
          {score.other.length > 0 && <p className="score-note warn">{t("scoreOtherSinging", { list: score.other.map(([a, b]) => `${mmss(a)}–${mmss(b)}`).join(", ") })}</p>}
          <div className="score-lines">
            {score.sections.map((s, si) => (
              <section key={si}>
                <h3>
                  <button className="link-button" onClick={() => onJump(s.t0)}>{mmss(s.t0)}</button>
                  {s.kind === "refrain" ? t("scoreRefrain") : score.stanzas.length > 0 ? (
                    <select value={s.stanza ?? -1} disabled={busy} aria-label={t("scoreVerse")} title={t(s.how === "heard" ? "scoreHowHeard" : "scoreHowOrder")}
                            onChange={(e) => state.choose(si, Number(e.target.value))}>
                      {s.how === "missing" && <option value={-1}>{t("scoreNoWords")}</option>}
                      {score.stanzas.map((v, k) => <option key={k} value={k}>{`${t("scoreVerse")} ${k + 1}: ${v[0].slice(0, 28)}`}</option>)}
                    </select>
                  ) : t("scoreVerse")}
                </h3>
                {score.lines.map((l, i) => l.section === si && (
                  <div key={i} className={`score-line ${l.sure ? "" : "unsure"} ${current === i ? "on" : ""}`}>
                    <input type="checkbox" checked={!off.has(i)} aria-label={l.text || t("scoreNoWords")}
                           onChange={() => setOff((o) => { const n = new Set(o); if (!n.delete(i)) n.add(i); return n; })} />
                    <button className="link-button" onClick={() => { setCurrent(i); onJump(l.t0); }}>
                      {mmss(l.t0)} {l.missing ? t("scoreNoWords") : l.text}
                    </button>
                    <span className="score-mark" title={l.sure ? t("scoreSure") : t("scoreUnsure")}>{l.sure ? "✓" : "⚠"}</span>
                    {current === i && (
                      <div className="score-more">
                        {other[i] && <p>{t("scoreInSong", { text: words[i] || "—" })}</p>}
                        {!l.fits && <p>{t("scoreNotFit")}</p>}
                        <button className="mini-button" disabled={busy} title={t("scorePinHint")} onClick={() => state.pin(i, playhead())}>{t("scorePin")}</button>
                        {score.voiceList.length > 1 && score.voiceList.filter((v) => l.voices[v.id]).map((v) => (
                          <button key={v.id} className="mini-button" title={t("scoreTakeHint")}
                                  onClick={() => setDone(onApply({ lines: [i], voice: v.id, mode: "all", protect }))}>
                            {t("scoreTake", { voice: nameOf(v, score.voiceList) })}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </section>
            ))}
          </div>
          <footer>
            <div className="score-mode" role="radiogroup" aria-label={t("scoreWhat")}>
              <label><input type="radio" name="score-mode" checked={taken === "pitch"} onChange={() => setMode("pitch")} /> {t("scorePitch")}</label>
              <label title={t("scoreAllHint")}><input type="radio" name="score-mode" checked={taken === "all"} onChange={() => setMode("all")} /> {t("scoreAll")}</label>
            </div>
            <label className="checkbox-line"><input type="checkbox" checked={protect} onChange={(e) => setProtect(e.target.checked)} /> {t("scoreProtect")}</label>
            <button className="submit-button compact" disabled={busy || off.size === score.lines.length}
                    onClick={() => setDone(onApply({
                      lines: score.lines.map((_, i) => i).filter((i) => !off.has(i)), voice: state.singing.first ?? score.voice,
                      second: state.singing.second, mode: taken, protect,
                    }))}>
              {t("scoreApply", { n: score.lines.length - off.size })}
            </button>
            {done && <p className="score-note" role="status">{done}</p>}
          </footer>
        </>
      )}
    </aside>
  );
}
