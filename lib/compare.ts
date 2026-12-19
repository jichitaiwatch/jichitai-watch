// lib/compare.ts — 「他の市町村と比べる」（components/ComparePicker.tsx）に渡す県の一覧と文言（サーバー側）。
// 分野別支出・介護保険料・子ども医療費のカードで共通（2026-12-15 UI改修(2)）。
import { prefLabel } from "@/lib/place-names";
import { MUNICIPALITIES } from "@/lib/municipalities";
import type { MunicipalityConfig } from "@/lib/municipalities";
import { PREFECTURES } from "@/lib/prefectures";
import { REGIONS } from "@/lib/regions";
import { t } from "@/lib/i18n";
import type { ComparePickMsgs, ComparePref } from "@/components/ComparePicker";
import { compareOn } from "@/lib/multi-max";
import type { MultiPref } from "@/components/MultiCompare";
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

// ---- まちを並べて見る（app/compare・components/MultiCompare.tsx。2026-12-19 L-20 の4） ----

/** 並べるページへのリンク（そのまち1つだけを入れた形。12-14 運営者裁定④：比べる相手の初期値は置かない）。市町村でなければ（県・政令市の区）null */
export function multiCompareHref(areaCode: string | undefined): string | null {
  if (!compareOn()) return null; // まだ公開しない間は入口を出さない（lib/multi-max.ts）
  const m = areaCode ? MUNICIPALITIES.find((x) => x.areaCode === areaCode) : undefined;
  return m && m.kind !== "ward" ? `/compare#${m.prefSlug}/${m.slug}` : null;
}

/** 並べるページで選べる県（このビルドにある県で、並べられるまちがあるもの） */
export function multiComparePrefs(): MultiPref[] {
  const heads = new Map(comparePrefs().map((p) => [p.code, p]));
  return PREFECTURES.flatMap((p) => {
    const h = heads.get(p.prefCode);
    return h && multiMunis(p.prefCode).length > 0 ? [{ ...h, slug: p.prefSlug }] : [];
  });
}

/** 並べられるまち（その県の市区町村。政令市の区は除く＝区のページは「まちのすがた」だけのため） */
export function multiMunis(prefCode: string): MunicipalityConfig[] {
  return MUNICIPALITIES.filter((m) => m.areaCode.startsWith(prefCode) && m.kind !== "ward");
}
