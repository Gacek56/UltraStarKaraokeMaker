import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

/** A toolbar button with a small window under it. */
export default function MenuButton({ label, title, children }: { label: string; title?: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLSpanElement>(null);
  const [place, setPlace] = useState<CSSProperties>({});

  useEffect(() => {
    if (!open) return;
    const out = (e: MouseEvent) => !root.current?.contains(e.target as Node) && setOpen(false);
    const key = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      setOpen(false);
    };
    window.addEventListener("mousedown", out, true);
    window.addEventListener("keydown", key, true);
    return () => {
      window.removeEventListener("mousedown", out, true);
      window.removeEventListener("keydown", key, true);
    };
  }, [open]);

  return (
    <span className="menu-button" ref={root}>
      <button
        title={title} aria-haspopup="true" aria-expanded={open}
        onClick={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          const left = Math.max(4, Math.min(r.left, window.innerWidth - 330));
          const up = r.bottom > window.innerHeight * 0.65; // at the bottom of a window: above the button
          setPlace(up ? { left, bottom: window.innerHeight - r.top + 4, maxHeight: r.top - 12 } : { left, top: r.bottom + 4, maxHeight: window.innerHeight - r.bottom - 12 });
          setOpen((v) => !v);
        }}
      >
        {label} ▾
      </button>
      {open && (
        <div className="menu-box" style={place} onKeyDown={(e) => e.stopPropagation()}>
          {children}
        </div>
      )}
    </span>
  );
}
