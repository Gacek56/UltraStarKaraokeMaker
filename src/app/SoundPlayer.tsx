import { useEffect, useRef, useState, type ReactNode } from "react";
import { convertFileSrc } from "@tauri-apps/api/core";
import { useI18n } from "../i18n";

const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** A sound file with a play/pause button; the bar shows once it was started. */
export default function SoundPlayer({
  file, path, version, disabled, children,
}: {
  file: string;
  path: string;
  version: number; // changes when the files were rebuilt
  disabled: boolean;
  children: ReactNode;
}) {
  const { t } = useI18n();
  const audio = useRef<HTMLAudioElement>(null);
  const [started, setStarted] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [length, setLength] = useState(0);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setStarted(false);
    setPlaying(false);
    setFailed(false);
    setTime(0);
  }, [path, version]);

  // the files are about to be replaced
  useEffect(() => {
    if (disabled) audio.current?.pause();
  }, [disabled]);

  function toggle() {
    const a = audio.current;
    if (!a) return;
    if (!a.paused) return a.pause();
    if (!started) a.src = `${convertFileSrc(path)}?v=${version}`;
    setStarted(true);
    setFailed(false);
    a.play().catch((e: unknown) => {
      if (!(e instanceof DOMException && e.name === "AbortError")) setFailed(true);
    });
  }

  const label = t(playing ? "soundPause" : "soundPlay", { file });
  return (
    <div className="sound-row">
      <button type="button" className={playing ? "play-button on" : "play-button"} title={label} aria-label={label}
              disabled={disabled} onClick={toggle}>
        <svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14" fill="currentColor">
          <path d={playing ? "M3 1h3v12H3zM8 1h3v12H8z" : "M3 1l9 6-9 6z"} />
        </svg>
      </button>
      {children}
      <audio
        ref={audio} preload="none"
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
        onEnded={() => { setPlaying(false); setTime(0); }}
        onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
        onLoadedMetadata={(e) => setLength(Number.isFinite(e.currentTarget.duration) ? e.currentTarget.duration : 0)}
      />
      {failed ? <small className="sound-fail" role="alert">{t("soundNoPlay")}</small> : started && length > 0 && (
        <span className="sound-seek">
          <input type="range" min={0} max={length} step={0.1} value={Math.min(time, length)} aria-label={t("soundSeek")}
                 onChange={(e) => { if (audio.current) audio.current.currentTime = Number(e.target.value); setTime(Number(e.target.value)); }} />
          {mmss(time)} / {mmss(length)}
        </span>
      )}
    </div>
  );
}
