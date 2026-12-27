import { useState } from "react";
import { useI18n, type StrKey } from "../i18n";
import ColorsDialog from "./ColorsDialog";
import { SHAPES, type CurveLook } from "./curveLook";
import MenuButton from "./MenuButton";
import { useVoiceName, VoiceTable } from "./ScorePanel";
import type { ToolItem } from "./ToolBars";
import type { ScoreState } from "./useScore";
import type { VoiceCurveState, VoiceName } from "./useVoiceCurve";

const LABEL = { main: "curveMain", second: "curveSecond", unknown: "curveUnknown" } as const;
const SHAPE_LABEL = { core: "shapeCore", outline: "shapeOutline", glow: "shapeGlow" } as const;
const WITH_SCORE = { full: "withScoreFull", dim: "withScoreDim", hidden: "withScoreHidden" } as const;

function LookMenu({ look, onChange }: { look: CurveLook; onChange: (l: CurveLook) => void }) {
  const { t } = useI18n();
  const group = <K extends "scoreShape" | "curveShape" | "curveWithScore">(name: K, title: StrKey, values: [CurveLook[K], StrKey][]) => (
    <div role="radiogroup" aria-label={t(title)}>
      <p>{t(title)}</p>
      {values.map(([v, label]) => (
        <label key={v}>
          <input type="radio" name={name} checked={look[name] === v} onChange={() => onChange({ ...look, [name]: v })} /> {t(label)}
        </label>
      ))}
    </div>
  );
  return (
    <>
      {group("scoreShape", "lookScore", SHAPES.map((s) => [s, SHAPE_LABEL[s]]))}
      {group("curveShape", "lookCurve", SHAPES.map((s) => [s, SHAPE_LABEL[s]]))}
      {group("curveWithScore", "lookWithScore", (["full", "dim", "hidden"] as const).map((s) => [s, WITH_SCORE[s]]))}
    </>
  );
}

function Colors({ curve }: { curve: VoiceCurveState }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  return (
    <>
      <button onClick={() => setOpen((v) => !v)} aria-expanded={open} title={t("colorsHint")}>{t("colorsButton")}</button>
      {open && <ColorsDialog look={curve.look} onChange={curve.setLook} onClose={() => setOpen(false)} />}
    </>
  );
}

/** The toolbar "Voices and notes". */
export function voiceTools({ curve, score, scoreOpen, onOpenScore, scoreListen, onListen, t }: {
  curve: VoiceCurveState;
  score: ScoreState;
  scoreOpen: boolean;
  onOpenScore: () => void;
  scoreListen: boolean;
  onListen: () => void;
  t: (k: StrKey) => string;
}): ToolItem[] {
  const item = (id: string, label: string, node: ToolItem["node"]): ToolItem => ({ id, bar: "voices", label, node });
  return [
    item("score", t("scoreButton"), (
      <button className={scoreOpen ? "synth-on" : undefined} aria-pressed={scoreOpen} title={t("scoreButtonHint")} onClick={onOpenScore}>
        {t("scoreButton")}
      </button>
    )),
    item("scoreAgain", t("scoreAgain"), score.score && (
      <button disabled={score.busy} title={t("scoreAgainHint")} onClick={() => void score.fit()}>{t(score.busy ? "scoreBusyShort" : "scoreAgain")}</button>
    )),
    item("scoreVoices", t("scoreVoices"), score.score && (
      <MenuButton label={t("scoreVoices")} title={t("scoreVoicesHint")}><VoiceTable state={score} /></MenuButton>
    )),
    item("scoreListen", t("scoreListen"), score.score && (
      <button className={scoreListen ? "synth-on" : undefined} aria-pressed={scoreListen} title={t("scoreListenHint")} onClick={onListen}>
        {t("scoreListen")}
      </button>
    )),
    item("curve", t("curveLabel"), (
      <label className="checkbox-line" title={t("curveHint")}>
        <input type="checkbox" checked={curve.show} onChange={(e) => curve.setShow(e.target.checked)} />
        {t("curveLabel")}
      </label>
    )),
    item("median", t("curveMedian"), (
      <label className="checkbox-line" title={t("curveMedianHint")}>
        <input type="checkbox" checked={curve.median} disabled={!curve.show} onChange={(e) => curve.setMedian(e.target.checked)} />
        {t("curveMedian")}
      </label>
    )),
    item("second", t("curveSecondFind"), curve.show && curve.present && !curve.present.second && (
      <button disabled={curve.busy !== null} title={t("curveSecondHint")} onClick={curve.findSecond}>
        {t(curve.busy === "second" ? "curveSecondBusy" : "curveSecondFind")}
      </button>
    )),
    item("look", t("lookButton"), (
      <MenuButton label={t("lookButton")} title={t("lookHint")}><LookMenu look={curve.look} onChange={curve.setLook} /></MenuButton>
    )),
    item("colors", t("colorsButton"), <Colors curve={curve} />),
  ];
}

/** Next to the colours of the notes: which voices there are; a click hides one. */
export function VoiceCurveLegend({ curve, score }: { curve: VoiceCurveState; score: ScoreState }) {
  return (
    <>
      <ScoreLegend score={score} />
      <CurveLegend curve={curve} />
    </>
  );
}

function ScoreLegend({ score }: { score: ScoreState }) {
  const { t } = useI18n();
  const nameOf = useVoiceName();
  if (!score.score) return null;
  return (
    <div className="review-legend">
      <span className="legend-title">{t("scoreLegend")}:</span>
      {score.score.voiceList.map((v) => (
        <button key={v.id} className={`legend-voice ${score.hidden[v.id] ? "off" : ""}`} aria-pressed={!score.hidden[v.id]}
                title={t("curveToggleHint")} onClick={() => score.toggle(v.id)}>
          <span className="legend-tube" style={{ borderColor: score.colors[v.id] }} />
          {nameOf(v, score.score!.voiceList)}
        </button>
      ))}
      {score.score.lines.some((l) => !l.sure) && <span className="legend-item" title={t("scoreUnsure")}><span className="legend-tube dashed" /> {t("scoreDashed")}</span>}
    </div>
  );
}

function CurveLegend({ curve }: { curve: VoiceCurveState }) {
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
