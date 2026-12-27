import { useEffect, useRef, useState, type ReactNode } from "react";

/** A toolbar button with a small window under it. */
export default function MenuButton({ label, title, children }: { label: string; title?: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLSpanElement>(null);
  const [place, setPlace] = useState({ left: 0, top: 0 });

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
          setPlace({ left: Math.min(r.left, window.innerWidth - 330), top: r.bottom + 4 });
          setOpen((v) => !v);
        }}
      >
        {label} ▾
      </button>
      {open && (
        <div className="menu-box" style={{ left: Math.max(4, place.left), top: place.top, maxHeight: `calc(100vh - ${place.top + 8}px)` }} onKeyDown={(e) => e.stopPropagation()}>
          {children}
        </div>
      )}
    </span>
  );
}
