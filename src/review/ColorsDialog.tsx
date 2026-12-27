import { useEffect } from "react";
import { useI18n } from "../i18n";
import { COLOR_KEYS, DEFAULT_LOOK, PALETTE, PERCENT_MAX, PERCENT_MIN, type CurveLook } from "./curveLook";

const LABEL = { choir: "scoreChoir", main: "curveMain", second: "curveSecond", unknown: "curveUnknown", mic: "colorsMic" } as const;

/** Colours of the curves. Lies beside the notes, so every change is seen at once. */
export default function ColorsDialog({ look, onChange, onClose }: {
  look: CurveLook;
  onChange: (look: CurveLook) => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      onClose();
    };
    window.addEventListener("keydown", key, true);
    return () => window.removeEventListener("keydown", key, true);
  }, [onClose]);

  return (
    // the shortcuts of the editor must not react to keys pressed here
    <div className="mod-dialog colors-dialog" role="dialog" aria-label={t("colorsTitle")} onKeyDown={(e) => e.stopPropagation()}>
      <h2>{t("colorsTitle")}</h2>
      {COLOR_KEYS.map((k) => (
        <div key={k} className="colors-row" role="group" aria-label={t(LABEL[k])}>
          <span className="colors-name">{t(LABEL[k])}</span>
          <span className="colors-swatches">
            {PALETTE.map((c) => (
              <button key={c} className={look[k].toLowerCase() === c ? "on" : ""} style={{ background: c }} title={c}
                      aria-label={c} aria-pressed={look[k].toLowerCase() === c} onClick={() => onChange({ ...look, [k]: c })} />
            ))}
            <input type="color" value={look[k]} title={t("colorsOther")} aria-label={`${t(LABEL[k])}: ${t("colorsOther")}`}
                   onChange={(e) => onChange({ ...look, [k]: e.target.value })} />
          </span>
        </div>
      ))}
      {(["brightness", "width"] as const).map((k) => (
        <label key={k} className="colors-row">
          <span className="colors-name">{t(k === "brightness" ? "colorsBrightness" : "colorsWidth")}</span>
          <input type="range" min={PERCENT_MIN} max={PERCENT_MAX} step={5} value={look[k]}
                 onChange={(e) => onChange({ ...look, [k]: Number(e.target.value) })} />
          <span className="colors-value">{look[k]}%</span>
        </label>
      ))}
      <label className="checkbox-line" title={t("colorsGlowHint")}>
        <input type="checkbox" checked={look.glow} onChange={(e) => onChange({ ...look, glow: e.target.checked })} />
        {t("colorsGlow")}
      </label>
      <div className="mod-actions">
        <button className="secondary" onClick={() => onChange({ ...DEFAULT_LOOK })}>{t("colorsReset")}</button>
        <button className="secondary" onClick={onClose}>{t("aboutClose")}</button>
      </div>
    </div>
  );
}
