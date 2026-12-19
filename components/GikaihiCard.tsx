import { t, tf } from "@/lib/i18n";
import { RingBreak } from "@/components/ui/RingBreak";
import { MoneyBig, moneySmall, yearOnYear } from "@/components/FinanceOverviewCard";
import { formatThousandYenExact } from "@/lib/format-yen";
import { toFixedHalfUp } from "@/lib/format-decimal";
import type { CouncilBreakdown } from "@/lib/council-breakdown";
import ComparisonNote, { type ComparisonNoteProps } from "./ComparisonNote";

/**
 * 議会費（2026-12-15 運営者指示）：総額と前年度との差｜円グラフ（中央に最も大きい項目）｜内訳。
 * 内訳は、同じ年度の総額と一致するときだけ（lib/council-breakdown.ts）。増減に評価色・矢印を付けない（D-6）。
 */
export function GikaihiCard({ current, prior, breakdown, comparisons }: { current: number | null; prior: number | null; breakdown?: CouncilBreakdown | null; comparisons?: ComparisonNoteProps[] }) {
  if (current === null) return <p className="ui-value">{t("val-not-confirmed")}</p>;
  const yoy = yearOnYear(current, prior);
  const lead = (
    <>
      <p className="ui-value"><MoneyBig thousandYen={current} /></p>
      {yoy && <p>{yoy}</p>}
      {comparisons?.map((c) => <ComparisonNote key={c.rankText} {...c} />)}
    </>
  );
  if (!breakdown || current <= 0) return lead;
  const pct = (v: number) => (v / current) * 100;
  return (
    <RingBreak
      lead={lead}
      parts={breakdown.items.map((x) => ({
        key: x.id,
        label: t(x.id === "tl-staff" ? "gh-staff" : x.id === "tl-other" ? "val-other" : x.id),
        pct: pct(x.thousandYen),
        pctText: `${toFixedHalfUp(pct(x.thousandYen), 1)}%`,
        amount: moneySmall(x.thousandYen),
        color: x.id === "tl-other" ? 4 : undefined,
      }))}
    />
  );
}

/** 「＋」の中：正確な金額と内訳の説明 */
export function GikaihiDetails({ current, breakdown }: { current: number | null; breakdown?: CouncilBreakdown | null }) {
  return (
    <>
      <p>{t("gh-label")}{t("ui-label-sep")}{t("fin-note-1")}{t("fin-note-2")}</p>
      {current !== null && <p>{t("gh-exact")}{formatThousandYenExact(current)}</p>}
      {breakdown && <p>{tf("gh-breakdown", { y: String(breakdown.fy) })}{t("ui-label-sep")}{t("gh-breakdown-note")}</p>}
    </>
  );
}
