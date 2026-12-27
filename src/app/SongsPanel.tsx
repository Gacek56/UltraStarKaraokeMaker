import { useCallback, useEffect, useRef, useState, type ComponentProps } from "react";
import { invoke } from "@tauri-apps/api/core";
import { ask } from "@tauri-apps/plugin-dialog";
import { useI18n } from "../i18n";
import { APP_SHORT_NAME } from "./appName";
import QueuePanel from "./QueuePanel";
import { SectionToggle, useSection } from "./Section";
import { findSongs, sortSongs } from "./songSearch";
import type { LibrarySongItem } from "./types";
import { testSong } from "./ultrastar";

type Tab = "queue" | "songs";
const TAB_KEY = "uskmaker-songs-tab";

function savedTab(): Tab | null {
  try {
    const v = localStorage.getItem(TAB_KEY);
    return v === "queue" || v === "songs" ? v : null;
  } catch {
    return null;
  }
}

/** The queue, and every song that is in the output folder (mod. PL). */
export default function SongsPanel({ outDir, onOpen, ...queueProps }: Omit<ComponentProps<typeof QueuePanel>, "onTest"> & {
  outDir: string;
  /** the window of a song: cover, video, sound */
  onOpen: (dir: string) => void;
}) {
  const { t, lang } = useI18n();
  const { queue, isRunning, onReview } = queueProps;
  const [open, toggle] = useSection("songs");
  const [tab, setTab] = useState<Tab>(() => savedTab() ?? (queue.length ? "queue" : "songs"));
  const [songs, setSongs] = useState<LibrarySongItem[] | null>(null);
  const [query, setQuery] = useState("");
  const [note, setNote] = useState<{ text: string; error?: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);

  function show(next: Tab) {
    setTab(next);
    setNote(null);
    if (!open) toggle();
    try {
      localStorage.setItem(TAB_KEY, next);
    } catch { /* only for this time then */ }
  }

  const refresh = useCallback(async () => {
    const run = ++latest.current;
    if (!outDir) {
      setSongs([]);
      return;
    }
    const found = await invoke<LibrarySongItem[]>("scan_library", { rootDir: outDir }).catch(() => []);
    if (run === latest.current) setSongs(sortSongs(found)); // not an older answer
  }, [outDir]);

  // when the tab is opened, the folder changes or a song of the queue is ready
  const ready = queue.filter((q) => q.status === "done").length;
  useEffect(() => {
    if (open && tab === "songs") void refresh();
  }, [open, tab, refresh, ready, isRunning]);

  // what was just added to the queue is visible
  const size = useRef(queue.length);
  useEffect(() => {
    if (queue.length > size.current) setTab("queue");
    size.current = queue.length;
  }, [queue.length]);

  const failed = (e: unknown) => setNote({ text: typeof e === "string" ? e : t("unknownError"), error: true });

  async function test(dir: string) {
    setNote(null);
    try {
      const text = await testSong(dir, t, lang);
      if (text) setNote({ text });
    } catch (e) {
      failed(e);
    }
  }

  async function remove(song: LibrarySongItem) {
    const name = `${song.artist} – ${song.title}`;
    const say = (question: string) => ask(question, { title: APP_SHORT_NAME, kind: "warning" });
    setNote(null);
    if (!(await say(t("songsDeleteAsk", { name, path: song.dir })))) return;
    setBusy(true);
    try {
      const args = { root: outDir, dir: song.dir, lang };
      const r = await invoke<{ needsPermanent?: boolean }>("delete_song_folder", { ...args, permanent: false });
      if (r.needsPermanent) {
        if (!(await say(t("songsDeleteForeverAsk", { name })))) return;
        await invoke("delete_song_folder", { ...args, permanent: true });
        setNote({ text: t("songsDeleted", { name }) });
      } else {
        setNote({ text: t("songsInBin", { name }) });
      }
    } catch (e) {
      failed(e);
    } finally {
      setBusy(false);
      void refresh();
    }
  }

  const shown = songs ? findSongs(songs, query) : [];
  return (
    <div className={`queue-panel songs-panel ${open ? "" : "closed"}`}>
      <div className="songs-head">
        <SectionToggle open={open} onToggle={toggle} />
        <div className="songs-tabs" role="tablist">
          <button role="tab" aria-selected={tab === "queue"} onClick={() => show("queue")}>{t("queueHeader", { n: queue.length })}</button>
          <button role="tab" aria-selected={tab === "songs"} onClick={() => show("songs")} title={t("songsTabHint")}>
            {songs ? t("songsTabN", { n: songs.length }) : t("songsTab")}
          </button>
        </div>
        {open && tab === "songs" && (
          <div className="songs-tools">
            <input
              type="search" value={query} onChange={(e) => setQuery(e.target.value)}
              placeholder={t("songsSearch")} aria-label={t("songsSearch")}
            />
            {query.trim() && songs && <span className="songs-count">{t("songsFound", { n: shown.length, m: songs.length })}</span>}
            <button className="mini-button" onClick={() => void refresh()} title={t("songsRefreshHint")}>⟳ {t("songsRefresh")}</button>
          </div>
        )}
      </div>
      {open && note && <p className={`field-hint ${note.error ? "warn" : ""}`} role="status">{note.text}</p>}
      {open && tab === "queue" && (queue.length > 0
        ? <QueuePanel {...queueProps} onTest={(dir) => void test(dir)} />
        : <p className="songs-empty">{t("queueEmpty")}</p>)}
      {open && tab === "songs" && songs && (shown.length === 0
        ? <p className="songs-empty">{!outDir ? t("valNeedOutDir") : songs.length ? t("songsNoneFound") : t("songsNone")}</p>
        : (
          <ul className="queue-list">
            {shown.map((s) => (
              <li key={s.dir} className="queue-item">
                <button className="song-name" onClick={() => onOpen(s.dir)} title={t("songsOpenHint", { path: s.dir })}>
                  {s.artist || "—"} – {s.title || "—"}
                </button>
                <span className="queue-actions">
                  <button className="link-button" onClick={() => void test(s.dir)} title={t("usTestHint")}>{t("queueTest")}</button>
                  <button className="link-button" onClick={() => onReview(s.dir)}>{t("queueReview")}</button>
                  <button className="link-button" onClick={() => void invoke("open_folder", { path: s.dir, lang }).catch(failed)}>{t("queueOpen")}</button>
                  <button className="link-button danger" onClick={() => void remove(s)} disabled={isRunning || busy} title={t("songsDeleteHint")}>
                    {t("songsDelete")}
                  </button>
                </span>
              </li>
            ))}
          </ul>
        ))}
    </div>
  );
}
