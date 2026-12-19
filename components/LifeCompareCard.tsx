import { t } from "@/lib/i18n";
import { comparePickMsgs, comparePrefs } from "@/lib/compare";
import type { KodomoIryohiRow } from "@/lib/metrics";
import type { KaigoAverages } from "@/components/KaigoPremiumSummary";
import { LifeCompare } from "@/components/LifeCompare";

/** 「助成の対象年齢と介護保険料」（サーバー側：文言と県の一覧を辞書から引いて渡す）。表・棒・選択欄は LifeCompare */
export function LifeCompareCard({ selfLabel, selfCode, kodomo: k, kaigo, averages, kodomoPeriod, kaigoPeriod }: { selfLabel: string; selfCode: string; kodomo: KodomoIryohiRow | null; kaigo: number | null; averages: KaigoAverages; kodomoPeriod: string; kaigoPeriod: string }) {
  const simple = (s: "official" | "unweighted_mean") => (s === "official" ? "" : t("kp-simple-avg"));
  return (
    <LifeCompare
      selfLabel={selfLabel}
      selfCode={selfCode}
      prefs={comparePrefs()}
      kodomo={k ? [k.対象年齢_通院, k.対象年齢_入院, k.所得制限_通院, k.所得制限_入院, k.一部自己負担_通院, k.一部自己負担_入院] : null}
      kaigo={kaigo}
      averages={[
        ...(averages.prefecture ? [{ key: "pref", label: `${t("ex-row-pref-avg")}${simple(averages.prefecture.premium_average_source)}`, value: averages.prefecture.premium_9th_yen }] : []),
        ...(averages.national ? [{ key: "nat", label: `${t("col-national-avg")}${simple(averages.national.premium_average_source)}`, value: averages.national.premium_9th_yen }] : []),
      ]}
      kodomoPeriod={kodomoPeriod}
      kaigoPeriod={kaigoPeriod}
      msgs={{
        ...comparePickMsgs(),
        kodomo: t("card-child-medical"),
        kaigo: t("lc-kaigo"),
        gov: t("lc-gov"),
        outpatient: t("cm-outpatient"),
        inpatient: t("cm-inpatient"),
        incomeLimit: t("cm-income-limit"),
        copay: t("cm-copay"),
        yes: t("cm-has"),
        no: t("cm-hasnt"),
        ageTpl: t("p-cm-age-list"),
        yen: t("p-yen"),
        periodDiffers: t("cmp-year-differs"),
        liveSummary: t("cmp-live"),
        noValue: t("val-data-not-available"),
      }}
    />
  );
}
