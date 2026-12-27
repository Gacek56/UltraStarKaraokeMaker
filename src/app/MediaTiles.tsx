import { useEffect, useState, type ReactNode } from "react";
import { convertFileSrc, invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { ask, open as openDialog } from "@tauri-apps/plugin-dialog";
import { useI18n } from "../i18n";
import { APP_SHORT_NAME } from "./appName";
import type { PackageAnalysis } from "./types";

type Kind = "cover" | "background" | "video";
const LABEL = { cover: "assetCover", background: "assetBg", video: "assetVideo" } as const;
const IMAGE_EXTS = ["jpg", "jpeg", "png"];
const VIDEO_EXTS = ["mp4", "m4v", "mkv", "webm", "avi", "mov", "mpg", "mpeg", "wmv", "flv", "divx"];
const CANCELLED_MSG = "__CANCELADO__"; // main.rs
const LAST_STEP = 97; // from here on the files are being swapped: no cancelling
const fileName = (path: string) => path.split(/[\\/]/).pop() ?? path;
const mb = (bytes: number) => (bytes / 1e6).toFixed(1);

export interface Notice {
  error?: boolean;
  text: string;
}

// Cover, background and video of a finished song: preview (or a crossed-out
// empty box), enlarging, the user's own file and the video conversion.
export default function MediaTiles({
  analysis, busy, onBusy, onChanged, onNotice,
}: {
  analysis: PackageAnalysis & { dir: string };
  busy: boolean;
  onBusy: (busy: boolean) => void;
  onChanged: () => Promise<void>;
  onNotice: (n: Notice | null) => void;
}) {
  const { t, lang } = useI18n();
  const { dir } = analysis;
  // A replaced file may keep its name: the number makes the window reload it.
  const [version, setVersion] = useState(0);
  const [zoom, setZoom] = useState<{ src: string; label: string } | null>(null);
  const [unplayable, setUnplayable] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);

  useEffect(() => {
    if (!zoom) return;
    const close = (e: KeyboardEvent) => e.key === "Escape" && setZoom(null);
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [zoom]);

  useEffect(() => {
    const un = listen<number>("convert-progress", (e) => setProgress(e.payload));
    return () => {
      un.then((f) => f()).catch(() => {});
    };
  }, []);

  const srcOf = (path: string) => `${convertFileSrc(path)}?v=${version}`;
  const failed = (e: unknown) => onNotice({ error: true, text: typeof e === "string" ? e : t("unknownError") });
  async function changed(text: string) {
    await onChanged();
    setUnplayable(null);
    setVersion((v) => v + 1);
    onNotice({ text });
  }

  async function pick(kind: Kind, present: boolean) {
    const what = t(LABEL[kind]);
    const picked = await openDialog({
      multiple: false,
      filters: [kind === "video" ? { name: t("assetVideo"), extensions: VIDEO_EXTS } : { name: t("mediaImages"), extensions: IMAGE_EXTS }],
    });
    if (typeof picked !== "string") return;
    if (present && !(await ask(t("mediaReplaceAsk", { what }), { title: APP_SHORT_NAME }))) return;
    onBusy(true);
    onNotice({ text: t("mediaSaving") });
    try {
      const r = await invoke<{ file: string; previous: string | null }>("set_song_media", { dir, kind, source: picked, lang });
      await changed([t("mediaSet", { what, file: r.file }), r.previous && t("mediaKept", { file: r.previous })].filter(Boolean).join(" "));
    } catch (e) {
      failed(e);
    } finally {
      onBusy(false);
    }
  }

  async function convert(allowLoss = false): Promise<void> {
    onBusy(true);
    onNotice(null);
    setProgress(0);
    try {
      const r = await invoke<{
        needsConfirm?: string; file: string; org: string; lossless: boolean; sizeBefore: number; sizeAfter: number;
      }>("convert_song_video", { dir, allowLoss, lang });
      if (r.needsConfirm) {
        setProgress(null);
        const ok = await ask(t("videoConvertLossAsk", { codec: r.needsConfirm }), { title: APP_SHORT_NAME, kind: "warning" });
        if (ok) return await convert(true);
        return;
      }
      await changed(r.lossless
        ? t("videoRepacked", { file: r.file, org: r.org })
        : t("videoConverted", { file: r.file, org: r.org, before: mb(r.sizeBefore), after: mb(r.sizeAfter) }));
    } catch (e) {
      if (e === CANCELLED_MSG) onNotice({ text: t("videoCancelled") });
      else failed(e);
    } finally {
      setProgress(null);
      onBusy(false);
    }
  }

  const tile = (kind: Kind, path: string | null, content: (path: string) => ReactNode) => (
    <figure className={`media-tile ${kind}`}>
      <figcaption>
        <span className={path ? "have" : "miss"}>{path ? "✓" : "○"} {t(LABEL[kind])}</span>
        <button className="mini-button" disabled={busy} title={path ? fileName(path) : undefined} onClick={() => void pick(kind, !!path)}>
          {t("mediaPick")}
        </button>
      </figcaption>
      <div className={path ? "media-box" : "media-box empty"}>
        {path ? content(path) : <span className="media-missing">{t("mediaMissing")}</span>}
      </div>
    </figure>
  );

  const picture = (label: string) => function Picture(path: string) {
    const src = srcOf(path);
    if (unplayable === src) return <p className="media-note">{t("mediaBadImage")}</p>;
    return (
      <button className="media-zoom" title={t("mediaZoom")} aria-label={`${t("mediaZoom")}: ${label}`} onClick={() => setZoom({ src, label })}>
        <img src={src} alt={label} onError={() => setUnplayable(src)} />
      </button>
    );
  };

  const video = (path: string) => {
    if (progress !== null) {
      return (
        <div className="media-note" role="status">
          <p>{t("videoConverting", { pct: progress })}</p>
          <progress max={100} value={progress} />
          {progress < LAST_STEP && (
            <button className="mini-button" onClick={() => void invoke("cancel_video_conversion", { lang }).catch(failed)}>{t("cancel")}</button>
          )}
        </div>
      );
    }
    const src = srcOf(path);
    if (unplayable === src) {
      return (
        <div className="media-note" title={t("videoNoPreviewHint")}>
          <p><strong>{t("videoNoPreview")}</strong></p>
          <p className="media-hint">{t("videoNoPreviewHint")}</p>
          <button className="mini-button" onClick={() => void invoke("open_song_file", { dir, file: fileName(path), lang }).catch(failed)}>
            {t("videoOpenExternal")}
          </button>
          <button className="mini-button" disabled={busy} title={t("videoConvertHint")} onClick={() => void convert()}>
            {t("videoConvert")}
          </button>
        </div>
      );
    }
    return (
      <video
        key={src} src={src} controls preload="metadata" disablePictureInPicture
        controlsList="nodownload noremoteplayback noplaybackrate"
        onError={() => setUnplayable(src)}
        // sound without a picture: the window has no decoder for this video
        onLoadedMetadata={(e) => e.currentTarget.videoWidth === 0 && setUnplayable(src)}
      />
    );
  };

  return (
    <>
      <div className="media-tiles">
        {tile("cover", analysis.coverPath, picture(t("assetCover")))}
        {tile("background", analysis.bgPath, picture(t("assetBg")))}
        {tile("video", analysis.videoPath, video)}
      </div>
      {zoom && (
        <div className="media-lightbox" role="dialog" aria-label={zoom.label} onClick={() => setZoom(null)}>
          <div>
            <strong>{zoom.label}</strong>
            <button className="secondary" autoFocus onClick={() => setZoom(null)}>{t("aboutClose")}</button>
          </div>
          <img src={zoom.src} alt={zoom.label} />
          <p>{t("mediaZoomHint")}</p>
        </div>
      )}
    </>
  );
}
