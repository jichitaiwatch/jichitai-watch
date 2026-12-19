import { t, tf } from "@/lib/i18n";
import ComparisonNote, { type ComparisonNoteProps } from "./ComparisonNote";

/**
 * 議員定数（UIプロトタイプの「議員数」）：条例定数、現員と欠員、1つ＝1議席の四角（塗り＝現員、枠だけ＝欠員）。
 * 全国平均と類似団体平均は小さく添える（2026-12-15）。多い・少ないの評価はしない（D-4/D-6/D-18）。
 * 現員数が資料に無い団体（null）は、現員・欠員を「確認できず」とし、四角は定数の数だけ枠で描く（D-25：推定で埋めない）。
 */
export function CouncilSeatsCard({ teisu, genin, asOf, averages, comparison }: { teisu: number; genin: number | null; /** 現員がいつの人数か（「2026年9月24日現在」） */ asOf?: string; averages?: { label: string; value: number | null }[]; comparison?: ComparisonNoteProps }) {
  const people = (v: number) => tf("p-people", { n: v.toLocaleString("ja-JP") });
  const avgs = (averages ?? []).filter((a): a is { label: string; value: number } => a.value !== null);
  return (
    <>
      <div className="ui-sum">
        <p className="ui-value ui-self">
          {teisu}
          {t("u-people") && <em>{t("u-people")}</em>}
        </p>
        <span>
          {t("cs-current")} {genin === null ? t("val-not-confirmed") : people(genin)}
          {genin !== null && <>{t("ui-gap")}{t("gov-vacancy")} {people(Math.max(0, teisu - genin))}</>}
          {genin !== null && asOf && <small className="ui-asof">{asOf}</small>}
        </span>
      </div>
      <div className="ui-seats" aria-hidden="true">
        {Array.from({ length: teisu }, (_, i) => <i key={i} className={genin === null || i >= genin ? "is-empty" : undefined} />)}
      </div>
      {avgs.length > 0 && (
        <p className="ui-cmp">
          {avgs.map((a) => <span key={a.label}>{a.label}{t("ui-label-sep")}{people(a.value)}</span>)}
        </p>
      )}
      {comparison && <ComparisonNote {...comparison} />}
    </>
  );
}
