// lib/gov-head.ts — 市町村・県のページの頭（components/GovPageHead.tsx）に渡す、4つのタブの列と名前の横のボタン。
// 4分野のページ以外（議案と議決結果・推移）でも同じ頭にする（2026-12-14 UI改修・運営者指示）。サーバー側だけで使う。
import { ENTRANCE_TABS, entranceTabsFor } from "@/lib/card-registry";
import type { MunicipalityConfig } from "@/lib/municipalities";
import type { GovTabLink } from "@/components/GovPageHead";
import { t } from "@/lib/i18n";

/** base＝/{pref}/{gov}。muni を渡すと、その団体にあるタブだけ（区など）。県は4つとも */
export function govTabLinks(base: string, muni?: MunicipalityConfig): GovTabLink[] {
  const tabs = muni ? entranceTabsFor(muni) : ENTRANCE_TABS;
  return tabs.map((x) => ({ tab: x.tab, label: x.label, href: `${base}/${x.tab}` }));
}

/** 名前の横のボタン（市町村＝「市町村を変更」、県＝「県内の市町村を見る」。行き先はどちらも県のページ） */
export function govChange(prefSlug: string, isPref: boolean): { changeHref: string; changeLabel: string } {
  return { changeHref: `/${prefSlug}/`, changeLabel: t(isPref ? "gv-pref-munis" : "gv-change-muni") };
}
