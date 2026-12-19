import { t } from "@/lib/i18n";
import ComparisonNote, { type ComparisonNoteProps } from "./ComparisonNote";
import { toFixedHalfUp } from "@/lib/format-decimal";

/** 目盛り（5つ）。既定は90〜130。値が外れる団体は、値と平均と100が入るまで広げる（端に丸めて描かない） */
function scale(values: number[]): number[] {
  const min = Math.min(...values, 100);
  const max = Math.max(...values, 100);
  if (min >= 90 && max <= 130) return [90, 100, 110, 120, 130];
  for (let step = 10; ; step += step < 50 ? 10 : 50) {
    const low = Math.floor(min / step) * step;
    if (low + 4 * step >= max) return [0, 1, 2, 3, 4].map((i) => low + i * step);
  }
}

/**
 * 昼夜間人口比率（UIプロトタイプ）：数字、意味の説明、目盛りの上にこの団体の位置（塗りの丸）と平均の位置（白抜きの丸）。
 * 100の位置に破線を引く（昼と夜の人口が同じ）。高い・低いの評価はしない（D-4/D-6/D-18）。
 */
export function DaynightRatioStat({ ratio, average, averageLabel, comparison }: { ratio: number; average?: number; averageLabel?: string; comparison?: ComparisonNoteProps }) {
  const ticks = scale(average === undefined ? [ratio] : [ratio, average]);
  const pos = (v: number) => `${(((v - ticks[0]) / (ticks[4] - ticks[0])) * 100).toFixed(1)}%`;
  return (
    <>
      <p className="ui-value ui-self">{toFixedHalfUp(ratio, 1)}</p>
      <p>{t("dn-note")}</p>
      <div className="ui-day" aria-hidden="true">
        {ticks.map((v) => <span key={v} style={{ left: pos(v) }}>{v}</span>)}
        <u style={{ left: pos(100) }} />
        {average !== undefined && <i className="is-avg" style={{ left: pos(average) }} />}
        <i style={{ left: pos(ratio) }} />
      </div>
      {average !== undefined && averageLabel && (
        <p className="ui-daykey" aria-hidden="true">
          <span><i />{t("dn-this")}</span>
          <span><i className="is-avg" />{averageLabel}</span>
        </p>
      )}
      {comparison && <ComparisonNote {...comparison} />}
    </>
  );
}
