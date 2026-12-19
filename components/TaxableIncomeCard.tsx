import { LOCALE } from "@/lib/locale";
import { manYenAmount } from "@/lib/format-units";
import { t, tf } from "@/lib/i18n";
import { Bars } from "@/components/ui/Parts";
import ComparisonNote, { type ComparisonNoteProps } from "./ComparisonNote";
import { toFixedHalfUp } from "@/lib/format-decimal";

/** 一人あたり課税対象所得（UIプロトタイプ）：数字、意味の説明、この団体と平均の2本の棒。評価の色は付けない（D-4/D-6/D-18） */
export function TaxableIncomeCard({ value, selfLabel, average, averageLabel, comparison }: { value: number; selfLabel: string; average?: number; averageLabel?: string; comparison?: ComparisonNoteProps }) {
  const amount = (v: number) => manYenAmount(toFixedHalfUp(v, 1));
  const text = (v: number) => tf("p-man-yen", { amount: amount(v) });
  return (
    <>
      <p className="ui-value ui-self">
        {LOCALE === "en" ? text(value) : <>{amount(value)}<em>{t("u-man-yen")}</em></>}
      </p>
      <p>{t("ti-desc")}</p>
      {average !== undefined && averageLabel && (
        <Bars
          rows={[
            { key: "self", label: selfLabel, value, text: text(value) },
            { key: "avg", label: averageLabel, value: average, text: text(average), kind: "avg" },
          ]}
        />
      )}
      {comparison && <ComparisonNote {...comparison} />}
    </>
  );
}
