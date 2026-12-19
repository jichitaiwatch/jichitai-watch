import ComparisonNote, { type ComparisonNoteProps } from "./ComparisonNote";
import { ManText, TrendPlot } from "@/components/ui/Parts";
import { formatManUnit } from "@/lib/format-count";
import { toFixedHalfUp } from "@/lib/format-decimal";
import { t, tf } from "@/lib/i18n";

export interface CountSeriesPoint {
  year: string;
  value: number;
}

/** 「前年より 1,763人減（−0.4%）」。増減に評価の色・矢印を付けない（D-4/D-6/D-18）。前年が無ければ null（欠損規律） */
function deltaText(now: number, prior: number | null, unitId: string): string | null {
  if (prior === null) return null;
  const diff = now - prior;
  const n = tf(unitId, { n: formatManUnit(Math.abs(diff)) });
  const sign = diff > 0 ? "+" : diff < 0 ? "−" : "±";
  const rate = prior > 0 ? tf("p-delta-rate", { sign, pct: toFixedHalfUp((Math.abs(diff) / prior) * 100, 1) }) : "";
  return `${tf(diff > 0 ? "p-count-up" : diff < 0 ? "p-count-down" : "p-count-same", { n })}${rate}`;
}

/**
 * 人口・世帯数のカード（UIプロトタイプ）：大きな数字、前年との差、男女の割合の帯と人数（人口だけ。2026-12-16 運営者指示で復活。色は見分けるための淡い青と赤）、全国順位と平均、目盛りつきの折れ線。
 * 線は実測の年だけを直線で結ぶ。縦軸は0からとは限らないので、目盛りに数字を出す。
 */
export function CountCard({
  kind,
  total,
  prior,
  male,
  female,
  comparison,
  series,
}: {
  kind: "population" | "household";
  total: number;
  prior: number | null;
  male?: number;
  female?: number;
  comparison?: ComparisonNoteProps;
  series: CountSeriesPoint[];
}) {
  const pop = kind === "population";
  const unitId = pop ? "p-people" : "p-households";
  const delta = deltaText(total, prior, unitId);
  const unit = t(pop ? "u-people" : "u-households");
  const title = t(pop ? "pop-total" : "card-households");
  return (
    <>
      <p className={`ui-value ${pop ? "ui-self" : "ui-second"}`}>
        <ManText text={formatManUnit(total)} />
        {unit && <em>{unit}</em>}
      </p>
      {delta && (
        <p>
          {t("p-from-last-year")} <b>{delta}</b>
        </p>
      )}
      {pop && male !== undefined && female !== undefined && male + female > 0 ? (
        <div className="ui-sexbar">
          {([["p-sex-male", male], ["p-sex-female", female]] as const).map(([id, v]) => (
            <span key={id} style={{ width: `${((v / (male + female)) * 100).toFixed(2)}%` }}>
              <b>{tf(id, { n: tf("p-people", { n: formatManUnit(v) }) })}</b> <small>{toFixedHalfUp((v / (male + female)) * 100, 1)}%</small>
            </span>
          ))}
        </div>
      ) : (
        <div className="ui-sex">
          <span>{t("src-juki")}</span>
          <span>{t("pop-each-jan1")}</span>
        </div>
      )}
      <TrendPlot
        points={series}
        ink={pop ? "var(--green)" : "var(--blue)"}
        label={`${title}${t("ui-label-sep")}${series.map((p) => `${tf("p-year", { y: p.year })} ${tf(unitId, { n: formatManUnit(p.value) })}`).join(t("ui-list-sep"))}`}
      />
      {comparison && <ComparisonNote {...comparison} />}
    </>
  );
}

/** 「＋」の中：年ごとの値の表 */
export function CountSeriesTable({ series, unitId, caption }: { series: CountSeriesPoint[]; unitId: string; caption: string }) {
  return (
    <table className="ui-table">
      <caption className="sr-only">{caption}</caption>
      <tbody>
        {series.map((p) => (
          <tr key={p.year}>
            <th scope="row">{tf("p-jan1", { y: p.year })}</th>
            <td>{tf(unitId, { n: formatManUnit(p.value) })}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
