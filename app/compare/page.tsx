import type { Metadata } from "next";
import { pageMeta, pageTitle } from "@/lib/site";
import { t, tf } from "@/lib/i18n";
import { multiComparePrefs } from "@/lib/compare";
import { multiItems } from "@/lib/multi-compare";
import { SitePageShell } from "@/components/SitePageShell";
import { MultiCompare } from "@/components/MultiCompare";
import { MULTI_MAX } from "@/lib/multi-max";

// app/compare/page.tsx — 「まちを並べて見る」（/compare#県のスラッグ/まちのスラッグ,…）。2026-12-19 L-20 の4・運営者了承。
// 1ページだけの固定ページ（日英で .html・.txt の4つ）と、県ごとの値のファイル（app/compare/data。日英で県の数×2）。
// 選んだまちは # の後ろに入れ、ブラウザ側で読む（components/MultiCompare.tsx）。
// 中立性（D-4/D-6）：評価・順位づけをしない。並べ方は1つの項目の実測値の大きい順・小さい順まで。欠けた値は推定で埋めない（D-25）。

export const metadata: Metadata = pageMeta({
  title: pageTitle(t("mc-title")),
  description: t("ui-desc-compare"),
  path: "/compare",
});

export default function ComparePage() {
  const { sections, items } = multiItems();
  return (
    <SitePageShell title={t("mc-title")} wide>
      <p className="ui-mc-lead">{tf("p-mc-lead", { n: `${MULTI_MAX}` })}</p>
      <MultiCompare
        prefs={multiComparePrefs()}
        sections={sections}
        items={items}
        msgs={{
          choosePref: t("cmp-choose-pref"),
          add: t("mc-add"),
          loading: t("cmp-loading"),
          failed: t("cmp-failed"),
          addArea: t("p-mc-add-area"),
          remove: t("mc-remove"),
          reset: t("mc-reset"),
          order: t("mc-order"),
          orderChosen: t("mc-order-chosen"),
          orderDesc: t("mc-order-desc"),
          orderAsc: t("mc-order-asc"),
          copy: t("mc-copy"),
          copied: t("mc-copied"),
          copyNote: t("mc-copy-note"),
          limit: t("p-mc-limit"),
          notFound: t("p-mc-not-found"),
          empty: t("mc-empty"),
          noValue: t("val-data-not-available"),
          labelSep: t("ui-label-sep"),
          listSep: t("ui-list-sep"),
          join: t("ui-join"),
          gov: t("lc-gov"),
          sections: t("ui-aria-sections"),
          source: t("dt-h-sources"),
          neutral: t("mc-neutral"),
        }}
      />
    </SitePageShell>
  );
}
