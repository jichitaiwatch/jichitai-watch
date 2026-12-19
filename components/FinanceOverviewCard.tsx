import { EnMoneyText } from "@/components/MoneyText";
import { EXP_COLORS, ManText } from "@/components/ui/Parts";
import { RingBreak } from "@/components/ui/RingBreak";
import { LOCALE } from "@/lib/locale";
import type { FinanceSection } from "@/lib/metrics";
import { formatManOku, formatThousandYenExact } from "@/lib/format-yen";
import { toFixedHalfUp } from "@/lib/format-decimal";
import { t, tf } from "@/lib/i18n";
import { financeItemLabel } from "@/lib/finance-labels";

/** 千円の値を、画面用の金額（兆・億・万円。英語は ¥ と billion など）に */
export function MoneyBig({ thousandYen }: { thousandYen: number }) {
  return LOCALE === "en" ? <EnMoneyText thousandYen={thousandYen} /> : <ManText text={formatManOku(thousandYen)} />;
}
export const moneySmall = (thousandYen: number) => (LOCALE === "en" ? <EnMoneyText thousandYen={thousandYen} /> : formatManOku(thousandYen));

/** 「前年度より +104億2,345万円（+5.5%）」。増減に評価の色・矢印を付けない（D-6） */
export function yearOnYear(now: number, prior: number | null): string | null {
  if (prior === null || prior <= 0) return null;
  const diff = now - prior;
  const sign = diff >= 0 ? "+" : "−";
  return tf("p-fy-change", { pct: `${sign}${toFixedHalfUp((Math.abs(diff) / prior) * 100, 1)}%` });
}

const TOP = 4;
function rowsOf(section: FinanceSection) {
  const rest = section.items.slice(TOP).reduce((s, x) => s + x.value, 0);
  return [
    ...section.items.slice(0, TOP).map((x) => ({ key: x.name, label: financeItemLabel(x.name), value: x.value, color: undefined as number | undefined, ink: EXP_COLORS[x.name] as string | undefined })),
    ...(rest > 0 ? [{ key: "その他", label: t("val-other"), value: rest, color: 4, ink: undefined }] : []),
  ];
}

/** 歳入または歳出の1枚（UIプロトタイプ）：総額・前年度との差・円グラフ（中央に最も大きい項目）・上位4項目とその他 */
export function FinanceCard({ section }: { section: FinanceSection }) {
  const yoy = yearOnYear(section.total, section.priorTotal);
  const pct = (v: number) => (section.total > 0 ? (v / section.total) * 100 : 0);
  return (
    <>
      <div className="ui-sum">
        <p className="ui-value"><MoneyBig thousandYen={section.total} /></p>
        {yoy && <span>{yoy}</span>}
      </div>
      <RingBreak parts={rowsOf(section).map((r) => ({ key: r.key, label: r.label, pct: pct(r.value), pctText: `${toFixedHalfUp(pct(r.value), 1)}%`, amount: moneySmall(r.value), color: r.color, ink: r.ink }))} />
    </>
  );
}

/** 「＋」の中：普通会計の説明と、全項目の正確な金額（千円） */
export function FinanceDetails({ section, caption }: { section: FinanceSection; caption: string }) {
  return (
    <>
      <p>{t("fin-ordinary-accounts")}{t("ui-label-sep")}{t("fin-note-1")}{t("fin-note-2")}</p>
      <table className="ui-table">
        <caption className="sr-only">{caption}{t("fin-caption-tail")}</caption>
        <tbody>
          {section.items.filter((x) => x.value > 0).map((x) => (
            <tr key={x.name}>
              <th scope="row">{financeItemLabel(x.name)}</th>
              <td>{formatThousandYenExact(x.value)}</td>
            </tr>
          ))}
          <tr>
            <th scope="row">{t("row-total")}</th>
            <td className="is-main">{formatThousandYenExact(section.total)}</td>
          </tr>
        </tbody>
      </table>
    </>
  );
}
