// lib/gyosei-trend.ts
//
// 「行政のすがた」の推移ページ（/{県}/{市}/trends/gyosei）の組み立て（L-18・2026-11-08）。
// 他のタブ（まち・議会・くらし）と同じく、タブ単位の1ページにまとめる。中身は既存のカード別の経年（財政規模・財政健全化・歳出）
// をそのまま節として並べる（描画はカード定義の trends.render を使い、系列・チャートは変えない）。
// 既存のカード別URL（trends/finance など）は公開済みのため残す。サーバー側（ビルド時）専用。
import type { ReactNode } from "react";
import { getTrendsCard, listTrendsCategories } from "@/lib/card-registry";
import type { MunicipalityConfig } from "@/lib/municipalities";
import { buildTabTrend, TAB_TREND_KEYS, type TabTrendKey, type TrendMunicipality } from "@/lib/tab-trends";
import { shouldSuppressComparison } from "@/lib/staleness";

export interface GyoseiTrendSection {
  category: string;
  title: string;
  lead: string;
  sourceLabel: string;
  note: string;
  chart: ReactNode;
  sourceUrl?: string;
  updated: string;
  suppressed: boolean;
}

/** 系列のある節だけを返す。無ければ空配列（ページを作らない・D-25） */
export function gyoseiTrendSections(m: MunicipalityConfig): GyoseiTrendSection[] {
  return listTrendsCategories()
    .filter((c) => c.tab === "gyosei")
    .flatMap((c) => {
      const card = getTrendsCard(c.category);
      const rendered = card?.trends?.render(m);
      if (!card?.trends || !rendered) return [];
      const data = card.resolve(m);
      return [{
        category: c.category,
        title: c.cardTitle,
        lead: card.trends.lead,
        sourceLabel: card.trends.sourceLabel,
        note: card.trends.note,
        chart: rendered.chart,
        sourceUrl: rendered.sourceUrl,
        updated: rendered.updated,
        suppressed: data ? shouldSuppressComparison(data.meta.fetchedAt, card.updateFrequency) : false,
      }];
    });
}

/** そのタブの推移ページを作るか（県庁・区には作らない）。gyosei はカード別の経年、他は系列から */
export function hasTabTrend(tab: TabTrendKey, m: MunicipalityConfig): boolean {
  if (tab === "gyosei") return gyoseiTrendSections(m).length > 0;
  return buildTabTrend(tab, m as TrendMunicipality) !== null;
}

export { TAB_TREND_KEYS };
