// The user's UltraStar Deluxe: where it is and how to test songs in it (mod. PL).
import { invoke } from "@tauri-apps/api/core";
import { ask, open } from "@tauri-apps/plugin-dialog";
import type { useI18n } from "../i18n";
import { APP_SHORT_NAME } from "./appName";

type T = ReturnType<typeof useI18n>["t"];
const KEY = "uskmaker-ultrastar";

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

/** Starts the game with the songs of `folder` only. Returns what to tell the
 *  user, null when he changed his mind. */
export async function runUltraStar(folder: string, t: T, lang: string): Promise<string | null> {
  let exe = savedGame();
  if (!exe) {
    const found = await findGames();
    if (found.length === 1) saveGame(exe = found[0]);
    else exe = await pickGame(t, lang);
    if (!exe) return null;
  }
  const run = (plain: boolean) =>
    invoke<{ started?: boolean; running?: boolean; notReady?: string }>("run_ultrastar", { exe, folder, plain, lang });
  let r = await run(false);
  if (r.notReady) {
    if (!(await ask(t("usPlainAsk", { err: r.notReady }), { title: APP_SHORT_NAME, kind: "warning" }))) return null;
    r = await run(true);
  }
  return t(r.running ? "usRunning" : "usStarted");
}
