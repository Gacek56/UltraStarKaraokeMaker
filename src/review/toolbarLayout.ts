// Order and visibility of the toolbars of the editor (mod. PL).
export interface ToolbarLayout {
  bars: { id: string; items: string[] }[];
  /** hidden bars and items ("bar:<id>" and "<item id>") */
  hidden: string[];
  locked: boolean;
}
export interface ItemPlace { id: string; bar: string }
const KEY = "uskmaker-review-toolbars";

export function defaultLayout(items: ItemPlace[], bars: string[], hidden: string[] = []): ToolbarLayout {
  return { bars: bars.map((id) => ({ id, items: items.filter((i) => i.bar === id).map((i) => i.id) })), hidden: [...hidden], locked: true };
}

/** A saved layout with everything this version has: nothing lost, nothing twice. */
export function completeLayout(saved: unknown, def: ToolbarLayout, fixed: string[] = []): ToolbarLayout {
  const s = saved as Partial<ToolbarLayout> | null;
  if (!s || !Array.isArray(s.bars)) return def;
  const known = new Set(def.bars.flatMap((b) => b.items));
  const seen = new Set<string>();
  const bars: ToolbarLayout["bars"] = [];
  for (const b of s.bars) {
    if (!b || !def.bars.some((d) => d.id === b.id) || bars.some((x) => x.id === b.id) || !Array.isArray(b.items)) continue;
    const items = b.items.filter((i) => typeof i === "string" && known.has(i) && !seen.has(i));
    items.forEach((i) => seen.add(i));
    bars.push({ id: b.id, items });
  }
  // what a newer version added comes where it is by default
  def.bars.forEach((d, at) => {
    let bar = bars.find((b) => b.id === d.id);
    if (!bar) {
      bar = { id: d.id, items: [] };
      bars.splice(Math.min(at, bars.length), 0, bar);
    }
    d.items.forEach((i, k) => {
      if (seen.has(i)) return;
      const before = d.items.slice(0, k).reverse().find((x) => bar.items.includes(x));
      bar.items.splice(before ? bar.items.indexOf(before) + 1 : 0, 0, i);
      seen.add(i);
    });
  });
  const names = new Set([...known, ...def.bars.map((b) => `bar:${b.id}`)]);
  const hidden = Array.isArray(s.hidden) ? s.hidden.filter((h) => typeof h === "string" && names.has(h) && !fixed.includes(h)) : def.hidden;
  return { bars, hidden, locked: s.locked !== false };
}

/** `before` = null: at the end. */
export function moveBar(l: ToolbarLayout, id: string, before: string | null): ToolbarLayout {
  if (id === before) return l;
  const bar = l.bars.find((b) => b.id === id);
  if (!bar) return l;
  const rest = l.bars.filter((b) => b !== bar);
  const at = before === null ? rest.length : rest.findIndex((b) => b.id === before);
  rest.splice(at < 0 ? rest.length : at, 0, bar);
  return { ...l, bars: rest };
}

export function moveItem(l: ToolbarLayout, id: string, bar: string, before: string | null): ToolbarLayout {
  if (id === before || !l.bars.some((b) => b.id === bar)) return l;
  return {
    ...l,
    bars: l.bars.map((b) => {
      const items = b.items.filter((i) => i !== id);
      if (b.id === bar) {
        const at = before === null ? items.length : items.indexOf(before);
        items.splice(at < 0 ? items.length : at, 0, id);
      }
      return { ...b, items };
    }),
  };
}

export function toggleHidden(l: ToolbarLayout, name: string): ToolbarLayout {
  return { ...l, hidden: l.hidden.includes(name) ? l.hidden.filter((h) => h !== name) : [...l.hidden, name] };
}

export function readLayout(def: ToolbarLayout, fixed: string[]): ToolbarLayout {
  try {
    return completeLayout(JSON.parse(localStorage.getItem(KEY) ?? "null"), def, fixed);
  } catch {
    return def;
  }
}
export function storeLayout(l: ToolbarLayout): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(l));
  } catch {
    /* no storage: just not remembered */
  }
}
