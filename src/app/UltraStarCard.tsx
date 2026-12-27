import { useState } from "react";
import { useI18n } from "../i18n";
import { findGames, pickGame, runUltraStar, savedGame, saveGame } from "./ultrastar";

/** "UltraStar Deluxe" in the main window: tests the songs of the output folder (mod. PL). */
export default function UltraStarCard({ outDir }: { outDir: string }) {
  const { t, lang } = useI18n();
  const [exe, setExe] = useState(savedGame);
  const [found, setFound] = useState<string[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ text: string; error?: boolean } | null>(null);

  async function work(job: () => Promise<string | null>) {
    setBusy(true);
    setNote(null);
    try {
      const text = await job();
      if (text) setNote({ text });
    } catch (e) {
      setNote({ text: typeof e === "string" ? e : t("unknownError"), error: true });
    } finally {
      setBusy(false);
    }
  }
  const use = (path: string) => {
    saveGame(path);
    setExe(path);
    setFound(null);
  };
  const find = () => work(async () => {
    const games = await findGames();
    if (games.length === 0) throw t("usNotFound");
    if (games.length === 1) use(games[0]);
    else setFound(games);
    return null;
  });
  const pick = () => work(async () => {
    const path = await pickGame(t, lang);
    if (path) use(path);
    return null;
  });
  const start = () => work(() => runUltraStar(outDir, t, lang));

  return (
    <div className="card ultrastar-card">
      <h3 className="card-title">UltraStar Deluxe</h3>
      <label>
        {t("usProgram")}
        <span className="tip-mark" title={t("usProgramHint")} aria-label={t("usProgramHint")}>?</span>
      </label>
      <div className="file-picker">
        <input type="text" value={exe} title={exe} readOnly placeholder={t("usProgramNone")} />
        <button onClick={() => void find()} disabled={busy} title={t("usFindHint")}>{t("usFind")}</button>
        <button onClick={() => void pick()} disabled={busy} title={t("usPickHint")}>{t("usPick")}</button>
        <button
          className="submit-button compact" onClick={() => void start()} disabled={busy || !exe || !outDir.trim()}
          title={!exe ? t("usProgramNone") : !outDir.trim() ? t("valNeedOutDir") : t("usRunHint")}
        >
          ▶ {t("usRun")}
        </button>
      <p className={`ultrastar-hint field-hint ${note?.error ? "warn" : ""}`} role="status">{note?.text ?? t("usHint")}</p>
      </div>
      {found && (
        <div className="mod-overlay">
          <div className="mod-dialog ask-dialog" role="dialog" aria-label={t("usChoose")}>
            <h2>{t("usChoose")}</h2>
            <div className="ultrastar-found">
              {found.map((f) => <button key={f} onClick={() => use(f)}>{f}</button>)}
            </div>
            <div className="mod-actions">
              <button className="secondary" onClick={() => setFound(null)}>{t("aboutClose")}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
