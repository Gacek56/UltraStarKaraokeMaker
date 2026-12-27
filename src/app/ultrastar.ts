// The user's UltraStar Deluxe: where it is, and testing a song in it (mod. PL).
import { invoke } from "@tauri-apps/api/core";
import { ask, open } from "@tauri-apps/plugin-dialog";
import type { useI18n } from "../i18n";
import { APP_SHORT_NAME } from "./appName";

type T = ReturnType<typeof useI18n>["t"];
const KEY = "uskmaker-ultrastar";
/** The path was set somewhere else than in the card of the main window. */
export const GAME_EVENT = "uskmaker-ultrastar";

export function savedGame(): string {
  try {
    return localStorage.getItem(KEY) ?? "";
  } catch {
    return "";
  }
}

export function saveGame(exe: string) {
  try {
    localStorage.setItem(KEY, exe);
  } catch { /* only for this time then */ }
  window.dispatchEvent(new CustomEvent(GAME_EVENT, { detail: exe }));
}

export const findGames = () => invoke<string[]>("find_ultrastar");

/** Lets the user show the program; "" = cancelled. */
export async function pickGame(t: T, lang: string): Promise<string> {
  const exe = await open({ multiple: false, title: t("usPickTitle"), filters: [{ name: "UltraStar Deluxe", extensions: ["exe"] }] });
  if (typeof exe !== "string") return "";
  await invoke("check_ultrastar", { exe, lang });
  saveGame(exe);
  return exe;
}

/** "Test": the installed game sings the song of the folder `dir` and ends.
 *  Returns what to tell the user, null when he changed his mind. */
export async function testSong(dir: string, t: T, lang: string): Promise<string | null> {
  let exe = savedGame();
  if (!exe) {
    const found = await findGames();
    if (found.length === 1) saveGame(exe = found[0]);
    else exe = await pickGame(t, lang);
    if (!exe) return null;
  }
  const run = (plain: boolean) => invoke<{ started?: boolean; running?: boolean; old?: boolean }>("test_song", { exe, dir, plain, lang });
  let r = await run(false);
  if (r.old) {
    if (!(await ask(t("usOldAsk"), { title: APP_SHORT_NAME, kind: "warning" }))) return null;
    r = await run(true);
  }
  return t(r.running ? "usRunning" : "usStarted");
}
