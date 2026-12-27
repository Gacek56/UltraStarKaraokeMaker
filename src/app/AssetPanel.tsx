import { useRef, useState, type SyntheticEvent } from "react";
import { invoke } from "@tauri-apps/api/core";
import { useI18n } from "../i18n";
import MediaTiles, { type Notice } from "./MediaTiles";
import SoundPanel from "./SoundPanel";
import SourceLink from "./SourceLink";
import type { PackageAnalysis } from "./types";
import { runUltraStar } from "./ultrastar";

// Painel de análise do pacote escolhido: sugere baixar capa/fundo/vídeo que
// faltam e abre o editor de notas, inclusive para charts importados do .txt.
// mod. PL: previews on top, sound below, everything on one screen.
export default function AssetPanel({
  analysis,
  assetMsg,
  fetchingAssets,
  ytCookiesBrowser,
  onDownloadMissing,
  onReload,
  onEditNotes,
  onClose,
}: {
  analysis: PackageAnalysis & { dir: string };
  assetMsg: string | null;
  fetchingAssets: boolean;
  ytCookiesBrowser: string;
  onDownloadMissing: (songLength: number) => void;
  onReload: () => Promise<void>;
  onEditNotes: () => void;
  onClose: () => void;
}) {
  const { t, lang } = useI18n();
  const [soundBusy, setSoundBusy] = useState(false);
  const [mediaBusy, setMediaBusy] = useState(false);
  const [songLength, setSongLength] = useState(0);
  const [notice, setNotice] = useState<Notice | null>(null);
  const root = useRef<HTMLDivElement>(null);
  const busy = soundBusy || mediaBusy || fetchingAssets;
  const missing = [
    !analysis.hasCover && t("assetCover"),
    !analysis.hasBg && t("assetBg"),
    !analysis.hasVideo && t("assetVideo"),
  ].filter(Boolean) as string[];
  const shown = notice ?? (assetMsg ? { text: assetMsg } : null);

  async function test() {
    root.current?.querySelectorAll<HTMLMediaElement>("audio, video").forEach((m) => m.pause());
    try {
      const text = await runUltraStar(analysis.dir, t, lang);
      if (text) setNotice({ text });
    } catch (e) {
      setNotice({ text: String(e), error: true });
    }
  }

  // One thing plays at a time, sound or video.
  const pauseOthers = (e: SyntheticEvent) =>
    root.current?.querySelectorAll<HTMLMediaElement>("audio, video").forEach((m) => m !== e.target && m.pause());

  return (
    <div className="asset-panel" ref={root} onPlayCapture={pauseOthers}>
      <header className="asset-head">
        <div>
          <h2>{analysis.artist || "—"} — {analysis.title || "—"}</h2>
          <p className="subtitle">
            {analysis.source === "txt" ? t("reviewThirdParty") : t("reviewOurs")}{" "}
            {analysis.sourceUrl && <SourceLink url={analysis.sourceUrl} />}
          </p>
        </div>
        <button className="secondary" onClick={() => void test()} disabled={busy} title={t("usTestHint")}>
          ▶ {t("usTest")}
        </button>
        <button className="secondary" onClick={() => invoke("open_folder", { path: analysis.dir, lang })}>
          {t("resultOpenFolder")}
        </button>
        {missing.length > 0 && (
          <button className="submit-button compact" onClick={() => { setNotice(null); onDownloadMissing(songLength); }} disabled={busy}>
            {fetchingAssets ? t("assetDownloading") : t("assetDownloadMissing", { list: missing.join(", ") })}
          </button>
        )}
      </header>

      <MediaTiles analysis={analysis} busy={busy} songLength={songLength} onBusy={setMediaBusy} onChanged={onReload} onNotice={setNotice} />
      {shown && (
        <p className={`asset-notice ${"error" in shown && shown.error ? "err" : ""}`} role="status">{shown.text}</p>
      )}

      <SoundPanel
        dir={analysis.dir}
        ytCookiesBrowser={ytCookiesBrowser}
        busy={fetchingAssets || mediaBusy}
        onBusy={setSoundBusy}
        onRebuilt={onReload}
        onLength={setSongLength}
      />

      <div className="asset-actions">
        <button className="submit-button compact" onClick={onEditNotes} disabled={busy}>
          {t("assetEditNotes")}
        </button>
        <button className="secondary" onClick={onClose} disabled={soundBusy || mediaBusy}>
          {t("aboutClose")}
        </button>
      </div>
    </div>
  );
}
