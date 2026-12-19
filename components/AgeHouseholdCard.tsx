import { t } from "@/lib/i18n";
import { comparePickMsgs, comparePrefs, comparePrefsAll } from "@/lib/compare";
import ComparisonNote, { type ComparisonNoteProps } from "@/components/ComparisonNote";
import { RatioCompare } from "@/components/RatioCompare";

export interface RatioValue {
  value: number;
  period: string;
  average: number | null;
  comparison?: ComparisonNoteProps;
}

/** 「年齢と世帯構成」（サーバー側：文言と県の一覧を辞書から引いて渡す）。円と選択欄は RatioCompare */
export function AgeHouseholdCard({ aging, single, avgLabel, selfLabel, selfCode, mode }: { aging: RatioValue; single: RatioValue; avgLabel: string; selfLabel: string; selfCode?: string; mode?: "muni" | "pref" }) {
  const note = (c?: ComparisonNoteProps) => (c ? <ComparisonNote {...c} /> : null);
  return (
    <RatioCompare
      items={[
        { id: "aging", heading: t("sha-ageing-label"), period: aging.period, self: aging.value, avg: aging.average, note: note(aging.comparison) },
        { id: "single", heading: t("pop-one-person-share"), period: single.period, self: single.value, avg: single.average, note: note(single.comparison) },
      ]}
      avgLabel={avgLabel}
      selfLabel={selfLabel}
      selfCode={selfCode}
      mode={mode}
      prefs={selfCode ? (mode === "pref" ? comparePrefsAll() : comparePrefs()) : undefined}
      msgs={{ ...comparePickMsgs(), noValue: t("val-data-not-available"), live: t("cmp-live") }}
    />
  );
}
