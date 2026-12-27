import { useState } from "react";
import { useI18n } from "../i18n";
import ColorsDialog from "./ColorsDialog";
import type { VoiceCurveState, VoiceName } from "./useVoiceCurve";

const LABEL = { main: "curveMain", second: "curveSecond", unknown: "curveUnknown" } as const;

/** Toolbar part: the curve, its filter, the second voice and the colours. */
export function VoiceCurveTools({ curve }: { curve: VoiceCurveState }) {
  const { t } = useI18n();
  const [colors, setColors] = useState(false);
  return (
    <>
      <label className="checkbox-line" title={t("curveHint")}>
        <input type="checkbox" checked={curve.show} onChange={(e) => curve.setShow(e.target.checked)} />
        {t("curveLabel")}
      </label>
      <label className="checkbox-line" title={t("curveMedianHint")}>
        <input type="checkbox" checked={curve.median} disabled={!curve.show} onChange={(e) => curve.setMedian(e.target.checked)} />
        {t("curveMedian")}
      </label>
      {curve.show && curve.present && !curve.present.second && (
        <button disabled={curve.busy !== null} title={t("curveSecondHint")} onClick={curve.findSecond}>
          {t(curve.busy === "second" ? "curveSecondBusy" : "curveSecondFind")}
        </button>
      )}
      <button onClick={() => setColors((v) => !v)} aria-expanded={colors} title={t("colorsHint")}>{t("colorsButton")}</button>
      {colors && <ColorsDialog look={curve.look} onChange={curve.setLook} onClose={() => setColors(false)} />}
    </>
  );
}

/** Next to the colours of the notes: which voices there are; a click hides one. */
export function VoiceCurveLegend({ curve }: { curve: VoiceCurveState }) {
  const { t } = useI18n();
  if (!curve.show) return null;
  const { present } = curve;
  return (
    <div className="review-legend">
      <span className="legend-title">{t("curveLabel")}:</span>
      {present && (Object.keys(LABEL) as VoiceName[]).filter((v) => present[v]).map((v) => (
        <button key={v} className={`legend-voice ${curve.hidden[v] ? "off" : ""}`} aria-pressed={!curve.hidden[v]}
                title={t(v === "unknown" ? "curveUnknownHint" : "curveToggleHint")} onClick={() => curve.toggleVoice(v)}>
          <span className="legend-glow" style={{ background: curve.look[v], boxShadow: `0 0 7px 2px ${curve.look[v]}` }} />
          {t(LABEL[v])}
        </button>
      ))}
      {curve.busy && <span role="status">{t(curve.busy === "second" ? "curveSecondStatus" : "curveBusy")}</span>}
      {!curve.busy && curve.needsSeparation && !present && (
        <>
          <span>{t("curveNoVoice")}</span>
          <button className="mini-button" onClick={curve.separate}>{t("curveSeparate")}</button>
        </>
      )}
      {!curve.busy && curve.error && <span className="legend-error" role="alert">{t("curveFailed", { err: curve.error })}</span>}
    </div>
  );
}
