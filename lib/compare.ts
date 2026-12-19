// lib/compare.ts — 「他の市町村と比べる」（components/ComparePicker.tsx）に渡す県の一覧と文言（サーバー側）。
// 分野別支出・介護保険料・子ども医療費のカードで共通（2026-12-15 UI改修(2)）。
import { prefLabel } from "@/lib/place-names";
import { PREFECTURES } from "@/lib/prefectures";
import { REGIONS } from "@/lib/regions";
import { t } from "@/lib/i18n";
import type { ComparePickMsgs, ComparePref } from "@/components/ComparePicker";
import placeNamesEn from "@/i18n/place-names-en.json";

/** 都道府県（地方の見出しつき） */
export function comparePrefs(): ComparePref[] {
  return PREFECTURES.map((p) => {
    const r = REGIONS.find((x) => x.prefectures.includes(p.prefectureName));
    return { code: p.prefCode, name: prefLabel(p.prefectureName), heading: r ? t(`region-${r.id}-heading`) : "" };
  });
}

/** 47都道府県すべて（県と県の比較。ビルドに含めていない県も選べる＝値は public/compare/pref.json）。コードは i18n/place-names-en.json */
export function comparePrefsAll(): ComparePref[] {
  const codeOf = new Map(Object.entries((placeNamesEn as { prefectures: Record<string, { ja: string }> }).prefectures).map(([code, v]) => [v.ja, code]));
  return REGIONS.flatMap((r) =>
    r.prefectures.flatMap((name) => {
      const code = codeOf.get(name);
      return code ? [{ code, name: prefLabel(name), heading: t(`region-${r.id}-heading`) }] : [];
    }),
  );
}

export function comparePickMsgs(): ComparePickMsgs {
  return {
    compareWith: t("cmp-with"),
    choosePref: t("cmp-choose-pref"),
    chooseMuni: t("cmp-choose-muni"),
    loading: t("cmp-loading"),
    failed: t("cmp-failed"),
  };
}
