import { useEffect, useState } from "react";
import { convertFileSrc } from "@tauri-apps/api/core";
import { openUrl } from "@tauri-apps/plugin-opener";
import { useI18n } from "../i18n";
import { formatLength, lengthDifference } from "./length";

export interface FoundVideo { id: string; url: string; title: string; channel: string; duration: number | null; preview: string | null }
export interface FoundCover { url: string; label: string; preview: string }
export interface Found { videos: FoundVideo[]; covers: FoundCover[]; errors: string[] }

/** What was found for a song whose recording has no known link: the user picks. */
export default function MissingDialog({ found, want, songLength, onPick, onClose }: {
  found: Found;
  want: string[];
  songLength: number;
  onPick: (video: string | null, cover: string | null) => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const [video, setVideo] = useState<string | null>(null);
  const [cover, setCover] = useState<string | null>(null);
  const [linkError, setLinkError] = useState<string | null>(null);

  useEffect(() => {
    const key = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [onClose]);

  const about = (v: FoundVideo) => {
    if (!v.duration) return "";
    const diff = songLength > 0 ? lengthDifference(v.duration, songLength) : 0;
    const text = songLength <= 0 ? "" : diff === 0 ? t("lengthSame") : t(diff > 0 ? "lengthLonger" : "lengthShorter", { n: formatLength(Math.abs(diff)) });
    return [formatLength(v.duration), text].filter(Boolean).join(", ");
  };
  const none = (name: string, checked: boolean, pick: () => void) => (
    <label className={`found-none ${checked ? "on" : ""}`}>
      <input type="radio" name={name} checked={checked} onChange={pick} /> {t("missingNone")}
    </label>
  );

  return (
    <div className="mod-overlay" role="dialog" aria-modal="true" aria-label={t("missingTitle")}>
      <div className="mod-dialog missing-dialog">
        <h2>{t("missingTitle")}</h2>
        <p className="field-hint">{t("missingIntro")}</p>
        {want.includes("video") && (
          <section>
            <h3>{t("assetVideo")}</h3>
            <div className="found-list videos">
              {found.videos.map((v) => (
                <div key={v.id} className={`found ${video === v.url ? "on" : ""}`}>
                  <label>
                    <input type="radio" name="found-video" checked={video === v.url} onChange={() => setVideo(v.url)} />
                    {v.preview ? <img src={convertFileSrc(v.preview)} alt="" /> : <span className="found-blank" />}
                    <strong>{v.title}</strong>
                    <small>{v.channel}</small>
                    <small className="found-length">{about(v)}</small>
                  </label>
                  <a href={v.url} onClick={(e) => { e.preventDefault(); openUrl(v.url).then(() => setLinkError(null)).catch(() => setLinkError(v.url)); }}>
                    {t("missingWatch")}
                  </a>
                </div>
              ))}
              {none("found-video", video === null, () => setVideo(null))}
            </div>
            {found.videos.length === 0 && <p className="field-hint">{t("missingNoVideos")}</p>}
          </section>
        )}
        {want.includes("cover") && (
          <section>
            <h3>{t("assetCover")}</h3>
            <div className="found-list covers">
              {found.covers.map((c) => (
                <div key={c.url} className={`found ${cover === c.url ? "on" : ""}`}>
                  <label>
                    <input type="radio" name="found-cover" checked={cover === c.url} onChange={() => setCover(c.url)} />
                    <img src={convertFileSrc(c.preview)} alt="" />
                    <small>{c.label}</small>
                  </label>
                </div>
              ))}
              {none("found-cover", cover === null, () => setCover(null))}
            </div>
            {found.covers.length === 0 && <p className="field-hint">{t("missingNoCovers")}</p>}
          </section>
        )}
        {want.includes("bg") && <p className="field-hint">{t("missingBgHint")}</p>}
        {found.errors.length > 0 && <p className="asset-notice err" role="alert">{found.errors.join(" · ")}</p>}
        {linkError && <p className="asset-notice err" role="alert">{t("linkFailed", { url: linkError })}</p>}
        <div className="mod-actions">
          <button className="submit-button compact" disabled={!video && !cover} onClick={() => onPick(video, cover)}>{t("missingDownload")}</button>
          <button className="secondary" onClick={onClose}>{t("cancel")}</button>
        </div>
      </div>
    </div>
  );
}
