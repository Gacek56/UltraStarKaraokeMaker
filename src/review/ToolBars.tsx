import { useEffect, useMemo, useRef, useState, type CSSProperties, type PointerEvent as ReactPointerEvent, type ReactNode } from "react";
import { useI18n } from "../i18n";
import {
  completeLayout, defaultLayout, moveBar, moveItem, readLayout, storeLayout, toggleHidden, type ToolbarLayout,
} from "./toolbarLayout";

export interface ToolItem { id: string; bar: string; label: string; node: ReactNode }
export interface ToolBar { id: string; label: string }
interface Drag { kind: "bar" | "item"; id: string; x: number; y: number; on: boolean }
interface Drop { kind: "bar" | "item"; bar: string; before: string | null }

/**
 * Toolbars like in Excel: the right button shows what is visible, unlocked
 * bars and buttons can be dragged. While unlocked the buttons do nothing, so
 * that dragging never starts anything.
 */
export default function ToolBars({ title, bars, items, fixed, hiddenByDefault }: {
  title: ReactNode;
  bars: ToolBar[];
  items: ToolItem[];
  /** cannot be hidden */
  fixed: string[];
  hiddenByDefault?: string[];
}) {
  const { t } = useI18n();
  const ids = items.map((i) => i.id).join();
  const def = useMemo(() => defaultLayout(items, bars.map((b) => b.id), hiddenByDefault),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ids]);
  const [saved, setSaved] = useState<ToolbarLayout>(() => readLayout(def, fixed));
  const layout = useMemo(() => completeLayout(saved, def, fixed), [saved, def, fixed]);
  const change = (l: ToolbarLayout) => { setSaved(l); storeLayout(l); };
  const [menu, setMenu] = useState<{ x: number; y: number } | null>(null);
  const [drop, setDrop] = useState<Drop | null>(null);
  const dropRef = useRef<Drop | null>(null);
  const drag = useRef<Drag | null>(null);
  const root = useRef<HTMLDivElement>(null);
  const byId = new Map(items.map((i) => [i.id, i]));

  function down(e: ReactPointerEvent, kind: "bar" | "item", id: string) {
    if (layout.locked || e.button !== 0) return;
    e.stopPropagation();
    e.preventDefault();
    root.current?.setPointerCapture(e.pointerId);
    drag.current = { kind, id, x: e.clientX, y: e.clientY, on: false };
  }
  /** Where it would land: before the element under the pointer, or after it. */
  function target(kind: "bar" | "item", x: number, y: number): Drop | null {
    const under = document.elementsFromPoint(x, y);
    const barEl = under.find((el) => el instanceof HTMLElement && el.dataset.bar) as HTMLElement | undefined;
    if (!barEl || !root.current?.contains(barEl)) return null;
    const bar = barEl.dataset.bar!;
    const list = kind === "bar"
      ? [...root.current.querySelectorAll<HTMLElement>("[data-bar]")]
      : [...barEl.querySelectorAll<HTMLElement>("[data-item]")];
    const name = (el: HTMLElement) => (kind === "bar" ? el.dataset.bar! : el.dataset.item!);
    const at = kind === "bar" ? list.indexOf(barEl) : list.findIndex((el) => {
      const r = el.getBoundingClientRect();
      return y < r.bottom && x < r.right + 3;
    });
    if (at < 0) return { kind, bar, before: null };
    const r = list[at].getBoundingClientRect();
    const next = x < r.left + r.width / 2 ? list[at] : list[at + 1];
    return { kind, bar, before: next ? name(next) : null };
  }
  function move(e: ReactPointerEvent) {
    const d = drag.current;
    if (!d) return;
    if (!d.on && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 5) return;
    d.on = true;
    dropRef.current = target(d.kind, e.clientX, e.clientY);
    setDrop(dropRef.current);
  }
  function up() {
    const d = drag.current;
    const to = dropRef.current;
    drag.current = null;
    dropRef.current = null;
    setDrop(null);
    if (!d?.on || !to) return;
    change(d.kind === "bar" ? moveBar(layout, d.id, to.before) : moveItem(layout, d.id, to.bar, to.before));
  }

  const isHidden = (name: string) => layout.hidden.includes(name);
  const holdsFixed = (barItems: string[]) => barItems.some((i) => fixed.includes(i));
  const mark = (on: boolean): CSSProperties | undefined => (on ? { boxShadow: "-3px 0 0 #38f0ff" } : undefined);
  return (
    <div className={`tool-bars ${layout.locked ? "" : "unlocked"}`} ref={root}
         onPointerMove={move} onPointerUp={up} onPointerCancel={up}
         onContextMenu={(e) => { e.preventDefault(); setMenu({ x: e.clientX, y: e.clientY }); }}>
      {title}
      {layout.bars.map((b) => {
        if (isHidden(`bar:${b.id}`) && !holdsFixed(b.items)) return null;
        const shown = b.items.filter((i) => !isHidden(i) && byId.get(i)?.node);
        if (shown.length === 0 && layout.locked) return null;
        const name = bars.find((x) => x.id === b.id)!.label;
        return (
          <div key={b.id} data-bar={b.id} className="tool-bar" role="toolbar" aria-label={name} style={mark(drop?.kind === "bar" && drop.before === b.id)}>
            <span className="tool-grip" title={layout.locked ? t("barsRightClick") : t("barsDrag")} onPointerDown={(e) => down(e, "bar", b.id)}>
              {!layout.locked && <span aria-hidden="true">⠿</span>}{name}
            </span>
            {shown.map((i) => (
              <span key={i} data-item={i} className="tool-item" style={mark(drop?.kind === "item" && drop.before === i)} onPointerDown={(e) => down(e, "item", i)}>
                {byId.get(i)!.node}
              </span>
            ))}
            {drop?.kind === "item" && drop.bar === b.id && drop.before === null && <span className="tool-end" />}
          </div>
        );
      })}
      {!layout.locked && (
        <div className="tool-unlocked" role="status">
          {t("barsUnlocked")} <button className="mini-button" onClick={() => change({ ...layout, locked: true })}>{t("barsLock")}</button>
        </div>
      )}
      {menu && (
        <BarsMenu
          at={menu} layout={layout} bars={bars} items={byId} fixed={fixed} holdsFixed={holdsFixed}
          onChange={change} onReset={() => change({ ...def, locked: false })} onClose={() => setMenu(null)}
        />
      )}
    </div>
  );
}

function BarsMenu({ at, layout, bars, items, fixed, holdsFixed, onChange, onReset, onClose }: {
  at: { x: number; y: number };
  layout: ToolbarLayout;
  bars: ToolBar[];
  items: Map<string, ToolItem>;
  fixed: string[];
  holdsFixed: (items: string[]) => boolean;
  onChange: (l: ToolbarLayout) => void;
  onReset: () => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const [open, setOpen] = useState<string | null>(null);
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const out = (e: MouseEvent) => !root.current?.contains(e.target as Node) && onClose();
    const key = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      onClose();
    };
    window.addEventListener("mousedown", out, true);
    window.addEventListener("keydown", key, true);
    return () => {
      window.removeEventListener("mousedown", out, true);
      window.removeEventListener("keydown", key, true);
    };
  }, [onClose]);

  const sub = layout.bars.find((b) => b.id === open);
  const wide = 600; // both columns
  const left = Math.max(4, Math.min(at.x, window.innerWidth - (open ? wide : 300) - 8));
  const row = (name: string, label: string, canHide: boolean, more?: ReactNode) => (
    <div key={name} className="bars-row" onMouseEnter={() => more !== undefined && setOpen(name.slice(4))}>
      <label className={layout.locked || !canHide ? "off" : ""}>
        <input type="checkbox" checked={!layout.hidden.includes(name) || !canHide} disabled={layout.locked || !canHide}
               onChange={() => onChange(toggleHidden(layout, name))} />
        {label}
      </label>
      {more}
    </div>
  );
  return (
    <div className="bars-menu" ref={root} style={{ left, top: Math.min(at.y, window.innerHeight - 420) }} role="menu"
         onPointerDown={(e) => e.stopPropagation()} onContextMenu={(e) => e.preventDefault()} onKeyDown={(e) => e.stopPropagation()}>
      <div className="bars-column">
        {layout.bars.map((b) => row(
          `bar:${b.id}`, bars.find((x) => x.id === b.id)!.label, !holdsFixed(b.items),
          <button className={`bars-more ${open === b.id ? "on" : ""}`} aria-label={t("barsMore")} aria-expanded={open === b.id} onClick={() => setOpen(b.id)}>▸</button>,
        ))}
        <hr />
        <button className="bars-command" onClick={() => { onChange({ ...layout, locked: !layout.locked }); if (!layout.locked) onClose(); }}>
          {layout.locked ? `🔓 ${t("barsUnlock")}` : `🔒 ${t("barsLock")}`}
        </button>
        <button className="bars-command" disabled={layout.locked} onClick={onReset}>{t("colorsReset")}</button>
        {layout.locked && <p className="field-hint">{t("barsLockedHint")}</p>}
      </div>
      {sub && (
        <div className="bars-column">
          {sub.items.filter((i) => items.has(i)).map((i) => row(i, items.get(i)!.label, !fixed.includes(i)))}
        </div>
      )}
    </div>
  );
}
