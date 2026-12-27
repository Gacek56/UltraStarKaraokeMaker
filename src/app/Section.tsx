import { useEffect, useState, type ReactNode } from "react";
import { useI18n } from "../i18n";

const KEY = "uskmaker-closed-sections";
const OPEN_EVENT = "uskmaker-open-section";
export type SectionId = "ultrastar" | "package" | "options" | "songs";

/** Until the user chooses: everything open, in a low window without the
 *  options, so that the list of songs fits. */
const firstTime = () => (window.innerHeight < 1010 ? '["options"]' : "[]");

function closedSections(): string[] {
  try {
    const list: unknown = JSON.parse(localStorage.getItem(KEY) ?? firstTime());
    return Array.isArray(list) ? list.filter((x) => typeof x === "string") : [];
  } catch {
    return [];
  }
}

function remember(id: SectionId, closed: boolean) {
  const rest = closedSections().filter((x) => x !== id);
  try {
    localStorage.setItem(KEY, JSON.stringify(closed ? [...rest, id] : rest));
  } catch { /* only for this time then */ }
}

/** Opens a section from outside, e.g. when something in it is missing. */
export function openSection(id: SectionId) {
  remember(id, false);
  window.dispatchEvent(new CustomEvent(OPEN_EVENT, { detail: id }));
}

/** Is the section open? Remembered between the starts of the program. */
export function useSection(id: SectionId): [boolean, () => void] {
  const [open, setOpen] = useState(() => !closedSections().includes(id));
  useEffect(() => {
    const show = (e: Event) => { if ((e as CustomEvent).detail === id) setOpen(true); };
    window.addEventListener(OPEN_EVENT, show);
    return () => window.removeEventListener(OPEN_EVENT, show);
  }, [id]);
  return [open, () => {
    remember(id, open);
    setOpen(!open);
  }];
}

export function SectionToggle({ open, onToggle, children }: { open: boolean; onToggle: () => void; children?: ReactNode }) {
  const { t } = useI18n();
  return (
    <button type="button" className="section-toggle" aria-expanded={open} onClick={onToggle} title={t(open ? "sectionClose" : "sectionOpen")}>
      <span className="section-arrow" aria-hidden="true">{open ? "▾" : "▸"}</span>{children}
    </button>
  );
}

/** A part of the right column that can be closed; `summary` is what stays (mod. PL). */
export default function Section({ id, title, summary, className = "", children }: {
  id: SectionId;
  title: string;
  summary: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  const [open, toggle] = useSection(id);
  return (
    <div className={`card ${className} ${open ? "" : "closed"}`}>
      <h3 className="card-title">
        <SectionToggle open={open} onToggle={toggle}>{title}</SectionToggle>
        {!open && <span className="section-summary">{summary}</span>}
      </h3>
      {open && children}
    </div>
  );
}
