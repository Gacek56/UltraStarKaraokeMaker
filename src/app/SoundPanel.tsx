import { useCallback, useEffect, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { ask, open as openDialog } from "@tauri-apps/plugin-dialog";
import { useI18n } from "../i18n";
import Tip from "./Tip";
import { APP_SHORT_NAME } from "./appName";
import SoundPlayer from "./SoundPlayer";
import {
  SOUND_LABEL, SOUND_MODES, canRebuildFrom,
  type SongAudioFile, type SongAudioList, type SoundMode,
} from "./sound";

const LINK = "\0link";
const OTHER = "\0other";
const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

// "Sound" section of a finished song: rebuilds only the sound file, from the
// original kept in the folder, another file or a link. Notes are not touched.
export default function SoundPanel({
  dir, ytCookiesBrowser, busy, onBusy, onRebuilt, onLength,
}: {
  dir: string;
  ytCookiesBrowser: string;
  busy: boolean;
  onBusy: (busy: boolean) => void;
  onRebuilt: () => Promise<void>;
  onLength: (seconds: number) => void; // of the sound the game plays
}) {
  const { t, lang } = useI18n();
  const [files, setFiles] = useState<SongAudioFile[] | null>(null);
  const [source, setSource] = useState("");
  const [otherPath, setOtherPath] = useState("");
  const [link, setLink] = useState("");
  const [mode, setMode] = useState<SoundMode>("instrumental");
  const [format, setFormat] = useState<"mp3" | "ogg">("mp3");
  const [stems, setStems] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [working, setWorking] = useState(false);
  const [version, setVersion] = useState(0);

  // The first file that can be used: the [ORG] copy, or else the game file.
  const load = useCallback(async (first: boolean) => {
    try {
      const r = await invoke<SongAudioList>("list_song_audio", { dir, lang });
      const list = r?.files ?? [];
      setFiles(list);
      onLength(list.find((f) => f.inGame)?.duration ?? 0);
      setSource((current) =>
        current && (current === LINK || current === OTHER || list.some((f) => f.path === current))
          ? current
          : (list.find((f) => (f.org || f.inGame) && canRebuildFrom(f))?.path ?? ""));
      if (first) {
        setStems(!!r?.hasStems);
        if (list.find((f) => f.inGame)?.file.toLowerCase().endsWith(".ogg")) setFormat("ogg");
      }
    } catch (e) {
      setFiles([]);
      setError(String(e));
    }
  }, [dir, lang, onLength]);

  useEffect(() => {
    void load(true);
    // only when another song is opened
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dir]);

  async function pickOther() {
    const picked = await openDialog({
      multiple: false,
      filters: [{ name: t("fileFilterName"), extensions: ["mp3", "wav", "ogg", "flac", "m4a", "mp4", "mkv", "webm", "mov"] }],
    });
    if (typeof picked === "string") {
      setOtherPath(picked);
      setSource(OTHER);
    }
  }

  const from = source === LINK ? link.trim() : source === OTHER ? otherPath : source;
  const ready = from !== "" && (source !== LINK || /^https?:\/\//i.test(from));

  async function rebuild() {
    setMessage(null);
    setError(null);
    setWorking(true);
    onBusy(true);
    try {
      const run = (allowLength: boolean) =>
        invoke<{ file?: string; org?: string | null; previous?: string | null; lengthMismatch?: [number, number] }>(
          "rebuild_song_audio",
          { dir, source: from, mode, format, stems, allowLength, ytCookiesBrowser: ytCookiesBrowser || null, lang },
        );
      let r = await run(false);
      if (r.lengthMismatch) {
        const [now, next] = r.lengthMismatch;
        const ok = await ask(t("soundLengthConfirm", { now: mmss(now), next: mmss(next) }), {
          title: APP_SHORT_NAME, kind: "warning",
        });
        if (!ok) return;
        r = await run(true);
      }
      setMessage([
        t("soundDone", { file: r.file ?? "", kind: t(SOUND_LABEL[mode]) }),
        r.org && t("soundDoneOrg", { file: r.org }),
        r.previous && t("soundDonePrevious", { file: r.previous }),
      ].filter(Boolean).join("\n"));
      setSource("");
      setLink("");
      setOtherPath("");
      setVersion((v) => v + 1);
      await load(false);
      await onRebuilt();
    } catch (e) {
      setError(typeof e === "string" ? e : t("unknownError"));
    } finally {
      setWorking(false);
      onBusy(false);
    }
  }

  const kindText = (f: SongAudioFile) =>
    f.kind === "vocals" ? t("soundVocalsOnly") : f.kind === "unknown" ? "" : t(SOUND_LABEL[f.kind]);

  return (
    <section className="sound-panel">
      <fieldset disabled={busy || working}>
        <legend>{t("soundSource")}</legend>
        {files === null && <p className="field-hint">{t("soundLoading")}</p>}
        {files?.map((f) => (
          <SoundPlayer key={f.path} file={f.file} path={f.path} version={version} disabled={busy || working}>
          <label className={`sound-file ${canRebuildFrom(f) ? "" : "off"}`}
                 title={canRebuildFrom(f) ? f.path : t("soundNoVoice")}>
            <input type="radio" name="sound-source" checked={source === f.path}
                   disabled={!canRebuildFrom(f)} onChange={() => setSource(f.path)} />
            <span>
              {f.file}
              <small>
                {[f.duration ? mmss(f.duration) : "", kindText(f), f.inGame ? t("soundInGame") : "",
                  f === files[0] && f.org ? t("soundRecommended") : ""].filter(Boolean).join(" · ")}
              </small>
            </span>
          </label>
          </SoundPlayer>
        ))}
        <label className="sound-file no-player">
          <input type="radio" name="sound-source" checked={source === OTHER}
                 onChange={() => (otherPath ? setSource(OTHER) : void pickOther())} />
          <span>
            {t("soundOther")}{" "}
            <button type="button" className="mini-button" onClick={() => void pickOther()}>{t("browse")}</button>
            {otherPath && <small>{otherPath}</small>}
          </span>
        </label>
        <label className="sound-file no-player">
          <input type="radio" name="sound-source" checked={source === LINK} onChange={() => setSource(LINK)} />
          <span>{t("youtubeLabel")}</span>
        </label>
        {source === LINK && (
          <input type="text" value={link} onChange={(e) => setLink(e.target.value)}
                 placeholder="https://www.youtube.com/watch?v=..." aria-label={t("youtubeLabel")} />
        )}
        {(source === LINK || source === OTHER) && <p className="field-hint">{t("soundOtherHint")}</p>}
      </fieldset>

      <div className="sound-options">
        <h3>{t("soundNew")}</h3>
        <div className="field-group">
          <label>{t("soundLabel")}</label>
          <select value={mode} disabled={busy || working} onChange={(e) => setMode(e.target.value as SoundMode)}>
            {SOUND_MODES.map((m) => <option key={m} value={m}>{t(SOUND_LABEL[m])}</option>)}
          </select>
        </div>
        <div className="field-group">
          <label>{t("audioFormatLabel")}</label>
          <select value={format} disabled={busy || working} onChange={(e) => setFormat(e.target.value as "mp3" | "ogg")}>
            <option value="mp3">MP3</option>
            <option value="ogg">OGG (Vorbis)</option>
          </select>
        </div>
      <label className="checkbox-line" title={t("withStemsHint")}>
        <input type="checkbox" checked={stems} disabled={busy || working} onChange={(e) => setStems(e.target.checked)} />
        {t("withStemsLabel")}
        <Tip text={t("withStemsHint")} />
      </label>

      <button className="submit-button compact" onClick={() => void rebuild()} disabled={!ready || busy || working}>
        {working ? t("soundWorking") : t("soundRebuild")}
      </button>
      <p className="field-hint">{t(working ? "soundWorkingHint" : "soundRebuildHint")}</p>
      {message && <div className="result-box slim sound-message" role="status">{message}</div>}
      {error && <div className="error-box" role="alert"><strong>{t("errorPrefix")}</strong> {error}</div>}
      </div>
    </section>
  );
}
