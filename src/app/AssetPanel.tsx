import { useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { useI18n } from "../i18n";
import SoundPanel from "./SoundPanel";
import type { PackageAnalysis } from "./types";

// Painel de análise do pacote escolhido: sugere baixar capa/fundo/vídeo que
// faltam e abre o editor de notas, inclusive para charts importados do .txt.
export default function AssetPanel({
  analysis,
  assetMsg,
  fetchingAssets,
  ytCookiesBrowser,
  onDownloadMissing,
  onEditNotes,
  onClose,
}: {
  analysis: PackageAnalysis & { dir: string };
  assetMsg: string | null;
  fetchingAssets: boolean;
  ytCookiesBrowser: string;
  onDownloadMissing: () => void;
  onEditNotes: () => void;
  onClose: () => void;
}) {
  const { t, lang } = useI18n();
  const [soundBusy, setSoundBusy] = useState(false);
  const missing = [
    !analysis.hasCover && t("assetCover"),
    !analysis.hasBg && t("assetBg"),
    !analysis.hasVideo && t("assetVideo"),
  ].filter(Boolean) as string[];
  return (
    <div className="asset-panel">
      <h2>{analysis.artist || "—"} — {analysis.title || "—"}</h2>
      <p className="subtitle">
        {analysis.source === "txt" ? t("reviewThirdParty") : t("reviewOurs")}
      </p>
      <ul className="asset-list">
        <li className={analysis.hasCover ? "have" : "miss"}>{analysis.hasCover ? "✓" : "○"} {t("assetCover")}</li>
        <li className={analysis.hasBg ? "have" : "miss"}>{analysis.hasBg ? "✓" : "○"} {t("assetBg")}</li>
        <li className={analysis.hasVideo ? "have" : "miss"}>{analysis.hasVideo ? "✓" : "○"} {t("assetVideo")}</li>
      </ul>
      {assetMsg && <p className="field-hint">{assetMsg}</p>}
      {missing.length > 0 && (
        <div className="asset-actions">
          <button className="submit-button compact" onClick={onDownloadMissing} disabled={fetchingAssets || soundBusy}>
            {fetchingAssets ? t("assetDownloading") : t("assetDownloadMissing", { list: missing.join(", ") })}
          </button>
        </div>
      )}

      <SoundPanel
        dir={analysis.dir}
        ytCookiesBrowser={ytCookiesBrowser}
        busy={fetchingAssets}
        onBusy={setSoundBusy}
      />

      <div className="asset-actions">
        <button className="submit-button compact" onClick={onEditNotes} disabled={soundBusy}>
          {t("assetEditNotes")}
        </button>
        <button className="secondary" onClick={() => invoke("open_folder", { path: analysis.dir, lang })}>
          {t("resultOpenFolder")}
        </button>
        <button className="secondary" onClick={onClose} disabled={soundBusy}>
          {t("aboutClose")}
        </button>
      </div>
    </div>
  );
}
