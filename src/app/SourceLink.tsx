import { useState } from "react";
import { openUrl } from "@tauri-apps/plugin-opener";
import { useI18n } from "../i18n";

// The opener is only allowed to open these (capabilities/default.json); any
// other address is shown as plain text.
const YOUTUBE = /^https:\/\/(www\.|m\.|music\.)?(youtube\.com|youtu\.be)\//;
export const isYouTubeLink = (url: string) => YOUTUBE.test(url);

/** Link the recording of a finished song came from. */
export default function SourceLink({ url }: { url: string }) {
  const { t } = useI18n();
  const [failed, setFailed] = useState(false);
  const label = url.replace(/^https?:\/\/(www\.)?/, "");
  return (
    <span className="source-link">
      {t("songSource")}{" "}
      {YOUTUBE.test(url) ? (
        <a href={url} title={url} onClick={(e) => { e.preventDefault(); openUrl(url).then(() => setFailed(false)).catch(() => setFailed(true)); }}>
          {label}
        </a>
      ) : label}
      {failed && <span role="alert"> {t("linkFailed", { url })}</span>}
    </span>
  );
}
