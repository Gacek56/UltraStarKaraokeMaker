import { useI18n } from "../i18n";
import { SINGER_COLORS } from "./duet";
import { DEFAULT_NOTE_COLOR, LOW_CONFIDENCE_COLOR, SOURCE_COLORS } from "./noteFlags";

type Item = readonly [colors: string[], label: string];
const chips = (items: Item[]) => items.map(([colors, label]) => (
  <span key={label} className="legend-item">
    {colors.map((c) => <span key={c} className="legend-chip" style={{ background: c }} />)}
    {label}
  </span>
));

/** The colours of the notes: three states and the two kinds of the game. The
 *  details of a note are at the bottom, after a click on it (mod. PL). */
export default function TimingLegend({ duet = false }: { duet?: boolean }) {
  const { t } = useI18n();
  return (
    <div className="review-legend">
      <span className="legend-title">{t("revLegendTiming")}</span>
      {chips([
        [[DEFAULT_NOTE_COLOR], t("chkFine")],
        [[LOW_CONFIDENCE_COLOR, SOURCE_COLORS.interpolated], t("chkCheck")],
        [[SOURCE_COLORS.confirmed], t("chkChecked")],
        [["#c9a227"], t("revLegendGolden")],
        [["#4a4a58"], t("revLegendFreestyle")],
      ])}
      {duet && (
        <>
          <span aria-hidden="true">|</span>
          <span className="legend-title">{t("revSinger")}:</span>
          {chips([
            [[SINGER_COLORS[1]], t("revSingerP1")],
            [[SINGER_COLORS[2]], t("revSingerP2")],
            [[SINGER_COLORS[3]], t("revSingerBoth")],
          ])}
        </>
      )}
    </div>
  );
}
