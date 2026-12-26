import { useEffect } from "react";
import { currentMonitor, getCurrentWindow, PhysicalPosition, PhysicalSize } from "@tauri-apps/api/window";
import { WINDOW_KEY } from "./storage";

// Janela do Tauri (null no navegador do `npm run dev`).
export const appWindow = "__TAURI_INTERNALS__" in window ? getCurrentWindow() : null;

// Same values as minWidth/minHeight in tauri.conf.json.
const MIN_WIDTH = 960;
const MIN_HEIGHT = 700;

// Restaura tamanho/posição salvos na abertura e grava as mudanças (com debounce).
export function useWindowState() {
  useEffect(() => {
    (async () => {
      try {
        if (!appWindow) return;
        const w = JSON.parse(localStorage.getItem(WINDOW_KEY) ?? "null");
        const saved = w && w.width > 400 && w.height > 300;
        if (saved && typeof w.x === "number" && typeof w.y === "number" && w.x > -50 && w.y > -50) {
          await appWindow.setPosition(new PhysicalPosition(w.x, w.y));
        }
        // Never larger than the screen it is on (title bar and taskbar
        // included): the default would not fit a small laptop.
        const monitor = await currentMonitor();
        const inner = await appWindow.innerSize();
        const outer = await appWindow.outerSize();
        const want = saved ? { width: w.width, height: w.height } : inner;
        const area = monitor?.workArea;
        const maxW = area ? area.size.width - (outer.width - inner.width) : want.width;
        const maxH = area ? area.size.height - (outer.height - inner.height) : want.height;
        const width = Math.min(want.width, maxW);
        const height = Math.min(want.height, maxH);
        const scale = monitor?.scaleFactor ?? 1;
        if (maxW < MIN_WIDTH * scale || maxH < MIN_HEIGHT * scale) {
          await appWindow.setMinSize(
            new PhysicalSize(Math.min(MIN_WIDTH * scale, maxW), Math.min(MIN_HEIGHT * scale, maxH))
          );
        }
        if (width !== inner.width || height !== inner.height) {
          await appWindow.setSize(new PhysicalSize(width, height));
        }
        if (!saved && area) {
          await appWindow.setPosition(
            new PhysicalPosition(
              Math.round(area.position.x + (maxW - width) / 2),
              Math.round(area.position.y + (maxH - height) / 2)
            )
          );
        }
      } catch {
        /* estado de janela corrompido - ignora e usa o padrão */
      }
    })();

    if (!appWindow) return;
    let timer: ReturnType<typeof setTimeout>;
    const persistWindow = async () => {
      try {
        const size = await appWindow.innerSize();
        const pos = await appWindow.outerPosition();
        localStorage.setItem(
          WINDOW_KEY,
          JSON.stringify({ width: size.width, height: size.height, x: pos.x, y: pos.y })
        );
      } catch {
        /* janela pode estar fechando */
      }
    };
    const debounced = () => {
      clearTimeout(timer);
      timer = setTimeout(persistWindow, 400);
    };
    const unlistenResize = appWindow.onResized(debounced);
    const unlistenMove = appWindow.onMoved(debounced);
    return () => {
      clearTimeout(timer);
      unlistenResize.then((f) => f());
      unlistenMove.then((f) => f());
    };
  }, []);
}
