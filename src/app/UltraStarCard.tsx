import { useEffect, useState } from "react";
import { useI18n } from "../i18n";
import Section from "./Section";
import { GAME_EVENT, findGames, pickGame, savedGame, saveGame } from "./ultrastar";

/** "UltraStar Deluxe" in the main window: the game that "Test" starts (mod. PL). */
export default function UltraStarCard() {
  const { t, lang } = useI18n();
  const [exe, setExe] = useState(savedGame);
  const [found, setFound] = useState<string[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const changed = (e: Event) => setExe((e as CustomEvent<string>).detail);
    window.addEventListener(GAME_EVENT, changed);
    return () => window.removeEventListener(GAME_EVENT, changed);
  }, []);

  async function work(job: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await job();
    } catch (e) {
      setError(typeof e === "string" ? e : t("unknownError"));
    } finally {
      setBusy(false);
    }
  }
  const find = () => work(async () => {
    const games = await findGames();
    if (games.length === 0) throw t("usNotFound");
    if (games.length === 1) saveGame(games[0]);
    else setFound(games);
  });

  return (
    <Section id="ultrastar" title="UltraStar Deluxe" className="ultrastar-card" summary={exe || t("usProgramNone")}>
      <label>
        {t("usProgram")}
        <span className="tip-mark" title={t("usProgramHint")} aria-label={t("usProgramHint")}>?</span>
      </label>
      <div className="file-picker">
        <input type="text" value={exe} title={exe} readOnly placeholder={t("usProgramNone")} />
        <button onClick={() => void find()} disabled={busy} title={t("usFindHint")}>{t("usFind")}</button>
        <button onClick={() => void work(() => pickGame(t, lang))} disabled={busy} title={t("usPickHint")}>{t("usPick")}</button>
      </div>
      <p className={`field-hint ${error ? "warn" : ""}`} role="status">{error || t("usHint")}</p>
      {found && (
        <div className="mod-overlay">
          <div className="mod-dialog ask-dialog" role="dialog" aria-label={t("usChoose")}>
            <h2>{t("usChoose")}</h2>
            <div className="ultrastar-found">
              {found.map((f) => <button key={f} onClick={() => { saveGame(f); setFound(null); }}>{f}</button>)}
            </div>
            <div className="mod-actions">
              <button className="secondary" onClick={() => setFound(null)}>{t("aboutClose")}</button>
            </div>
          </div>
        </div>
      )}
    </Section>
  );
}
