import { t } from "@/lib/i18n";
import type { MarkId } from "@/components/ui/Parts";
import { ExpenditureCompare } from "./ExpenditureCompare";
import { comparePickMsgs, comparePrefs, comparePrefsAll } from "@/lib/compare";

export interface ExpenditureBarChartDatum {
  /** 識別子（費目の日本語名。React の key と絵の割当に使う。画面には出さない＝表示は label） */
  id: string;
  label: string;
  valuePerCapita: number;
  /** 全国平均_円/人（データセット未整備の場合はnull） */
  nationalAverage: number | null;
  /** 県内平均_円/人（県のページ・データセット未整備の場合はnull） */
  prefectureAverage: number | null;
}

/** 費目の絵（UIプロトタイプ） */
const MARKS: Record<string, MarkId> = { 民生費: "home", 教育費: "school", 土木費: "bridge", 普通建設事業費: "tool" };

/** 住民一人あたり分野別支出（サーバー側：文言と県の一覧を辞書から引いて渡す）。棒と選択欄は ExpenditureCompare */
export function ExpenditureBarChart({ data, selfLabel, compare }: { data: ExpenditureBarChartDatum[]; selfLabel: string; compare?: { selfCode: string; mode?: "muni" | "pref" } }) {
  return (
    <ExpenditureCompare
      categories={data.map((d, i) => ({ id: d.id, label: d.label, mark: MARKS[d.id], col: i, self: d.valuePerCapita, pref: d.prefectureAverage, nat: d.nationalAverage }))}
      selfLabel={selfLabel}
      selfCode={compare?.selfCode}
      mode={compare?.mode ?? "muni"}
      prefs={compare ? (compare.mode === "pref" ? comparePrefsAll() : comparePrefs()) : undefined}
      msgs={{
        ...comparePickMsgs(),
        prefAvg: t("ex-row-pref-avg"),
        natAvg: t("col-national-avg"),
        yen: t("p-yen"),
        yearDiffers: t("cmp-year-differs"),
        liveSummary: t("cmp-live"),
        noValue: t("val-data-not-available"),
      }}
    />
  );
}
