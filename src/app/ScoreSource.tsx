import { useState, type ReactNode } from "react";
import { invoke } from "@tauri-apps/api/core";
import { open as openDialog } from "@tauri-apps/plugin-dialog";
import { useI18n } from "../i18n";
import Tip from "./Tip";
import { SCORE_EXTS, useVoiceName } from "../review/ScorePanel";
import type { ScoreVoice } from "../review/score";

export interface ScoreForm {
  file: string;
  textFile: string;
  voices: ScoreVoice[];
  voice: string;
  second: string;
  /** quarter notes per minute, used only without a recording */
  tempo: string;
  sound: "youtube" | "file" | "none";
}
export const EMPTY_SCORE: ScoreForm = { file: "", textFile: "", voices: [], voice: "", second: "", tempo: "100", sound: "youtube" };
interface Info { title: string; author: string; tempo: number | null; voices: ScoreVoice[]; lyrics: string }

const short = (path: string) => path.split(/[\\/]/).pop() ?? path;

/** The third source of a new song: a score, with or without a recording. */
export default function ScoreSource({ form, onChange, language, disabled, onRead, field }: {
  form: ScoreForm;
  onChange: (f: ScoreForm) => void;
  language: string;
  disabled: boolean;
  onRead: (r: { title: string; author: string; lyrics: string; newScore: boolean }) => void;
  /** the link or the file, next to the choice of the source */
  field: ReactNode;
}) {
  const { t, lang } = useI18n();
  const nameOf = useVoiceName();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function pick(kind: "file" | "textFile") {
    const picked = await openDialog({
      multiple: false,
      filters: [kind === "file" ? { name: t("scoreFiles"), extensions: SCORE_EXTS } : { name: t("scoreTextFiles"), extensions: ["txt"] }],
    });
    if (typeof picked !== "string") return;
    const file = kind === "file" ? picked : form.file;
    const text = kind === "textFile" ? picked : "";
    setBusy(true);
    setError(null);
    try {
      const r = await invoke<Info>("score_info", { file, text: text || null, language, lang });
      const main = r.voices.find((v) => v.role === "main") ?? r.voices[0];
      onChange(kind === "file"
        ? { ...form, file, textFile: "", voices: r.voices, voice: main.id, second: "", tempo: String(Math.round(r.tempo ?? 100)) }
        : { ...form, textFile: text });
      onRead({ title: r.title, author: r.author, lyrics: r.lyrics, newScore: kind === "file" });
    } catch (e) {
      setError(typeof e === "string" ? e : t("unknownError"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="field-group score-source">
      <label htmlFor="f-score" title={t("scoreSourceHint")}>{t("scoreFiles")} <Tip text={t("scoreSourceHint")} /></label>
      <div className="file-picker">
        <input id="f-score" type="text" value={form.file ? short(form.file) : ""} title={form.file} readOnly placeholder={t("scorePlaceholder")} />
        <button onClick={() => void pick("file")} disabled={disabled || busy}>{t("browse")}</button>
        <button onClick={() => void pick("textFile")} disabled={disabled || busy || !form.file} title={t("scoreTextHint")}>
          {t("scoreTextShort")}{form.textFile ? " ✓" : ""}
        </button>
      </div>
      {error && <p className="field-hint warn" role="alert">{error}</p>}
      {form.voices.length > 1 && (
        <div className="score-row">
          <label>{t("scoreSingFirst")}
            <select value={form.voice} disabled={disabled} onChange={(e) => onChange({ ...form, voice: e.target.value, second: form.second === e.target.value ? "" : form.second })}>
              {form.voices.map((v) => <option key={v.id} value={v.id}>{nameOf(v, form.voices)}</option>)}
            </select>
          </label>
          <label>{t("scoreSingSecond")}
            <select value={form.second} disabled={disabled} onChange={(e) => onChange({ ...form, second: e.target.value })}>
              <option value="">{t("scoreNobody")}</option>
              {form.voices.filter((v) => v.id !== form.voice).map((v) => <option key={v.id} value={v.id}>{nameOf(v, form.voices)}</option>)}
            </select>
          </label>
        </div>
      )}
      <label htmlFor="score-sound" title={t("scoreSoundHint")}>{t("scoreSound")} <Tip text={t("scoreSoundHint")} /></label>
      <div className="score-sound">
        <select id="score-sound" value={form.sound} disabled={disabled} onChange={(e) => onChange({ ...form, sound: e.target.value as ScoreForm["sound"] })}>
          <option value="youtube">{t("tabYoutube")}</option>
          <option value="file">{t("tabFile")}</option>
          <option value="none">{t("scoreSoundNone")}</option>
        </select>
        {form.sound === "none" ? (
          <label title={t("scoreTempoHint")}>{t("scoreTempo")}
            <input type="number" min={30} max={300} value={form.tempo} disabled={disabled} onChange={(e) => onChange({ ...form, tempo: e.target.value })} />
          </label>
        ) : field}
      </div>
      {form.sound === "none" && <p className="field-hint">{t("scoreSoundNoneHint")}</p>}
    </div>
  );
}
