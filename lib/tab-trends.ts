// lib/tab-trends.ts
//
// タブ単位の推移ページ（B方式・docs/launch-backlog.md L-18／frontend-architecture.md §5.6.3 追記）の組み立て。
// URL は /{県}/{市}/trends/{tab}（tab ∈ machi）。カードの経年（trends/{cardKey}）とは別の名前空間で、cardKey と同じ綴りにはしない。
// 系列は data/exp_*.json（scripts/build_*_series*.py の出力）。節ごとに「あるものだけ」出し、全く無い節は出さない（D-25）。
// サーバー側（ビルド時）専用。文言は辞書（tt-/tl-/tu-/tn-/ts-）から引いた文字列にして TrendChartProps へ渡す。
import { getExpSeries, type ExpPoint } from "@/lib/expansion-series";
import { t } from "@/lib/i18n";
import { getKaigoPremium, getPopulationTimeseries, type PopulationTimeseriesRow } from "@/lib/metrics";
import { getKaigoPremiumTrial, getPopulationTimeseriesTrial } from "@/lib/trial-datasets";
import type { TrendChartProps } from "@/components/TabTrendChart";

export const TAB_TREND_KEYS = ["machi", "gikai", "kurashi", "gyosei"] as const;
export type TabTrendKey = (typeof TAB_TREND_KEYS)[number];

export interface TabTrendSection {
  id: string;
  /** 節ごとの年の書式（無ければページの yearPatternId）。介護保険料の「第{y}期」など */
  yearPatternId?: string;
  /** この節の出典（辞書 id。ページ下部にまとめて出す） */
  sourceIds?: string[];
  chart: Omit<TrendChartProps, "unitNote" | "scrollLabel" | "graphLabel" | "yearPattern" | "noData" | "yearHeader">;
  noteIds: string[];
}

export interface TabTrendPage {
  leadId: string;
  /** 年の表示の辞書 id（暦年＝p-cal-year／年度＝p-fy） */
  yearPatternId: string;
  sourceIds: string[];
  updated: string;
  sections: TabTrendSection[];
}

const only = (pts: ExpPoint[] | undefined) => (pts && pts.some((p) => p[1] !== null) ? pts : undefined);

function line(id: string, pts: ExpPoint[] | undefined) {
  return pts ? [{ label: t(id), points: pts }] : [];
}

/** 3区分の就業者数 → 構成比（％）。3区分すべてがある年だけ（分類不能は含めない） */
function industryShares(s: Record<string, ExpPoint[]>) {
  const keys = ["industry_1st", "industry_2nd", "industry_3rd"];
  if (!keys.every((k) => s[k])) return undefined;
  const maps = keys.map((k) => new Map(s[k].map((p) => [p[0], p[1]] as const)));
  const years = [...maps[0].keys()].filter((y) => maps.every((m) => m.get(y) != null)).sort((a, b) => a - b);
  if (years.length === 0) return undefined;
  return keys.map((_, i) => years.map((y): ExpPoint => {
    const sum = maps.reduce((a, m) => a + (m.get(y) as number), 0);
    return [y, Math.round(((maps[i].get(y) as number) * 1000) / sum) / 10];
  }));
}

type ExpSeriesResult = { series: Record<string, ExpPoint[]>; updated: string } | null;

/** 「まち」の推移ページ（市町村・県で共通）。住民基本台帳系（juki）と国勢調査・課税系（census）の系列から、あるものだけ節にする（D-25） */
// 男女別の人口（住基・令和2〜8年。2026-12-14 運営者裁定：人口カードは総人口の線だけにし、男女は推移ページの別の図）
const SEX_YEARS = [
  ["r2_2020", 2020], ["r3_2021", 2021], ["r4_2022", 2022], ["r5_2023", 2023],
  ["r6_2024", 2024], ["r7_2025", 2025], ["r8_2026", 2026],
] as const;
export function sexSeries(row: PopulationTimeseriesRow | undefined | null): { male: ExpPoint[]; female: ExpPoint[] } | null {
  if (!row) return null;
  const male: ExpPoint[] = [];
  const female: ExpPoint[] = [];
  for (const [k, y] of SEX_YEARS) {
    const s = row[k];
    male.push([y, typeof s?.人口_男 === "number" ? s.人口_男 : null]);
    female.push([y, typeof s?.人口_女 === "number" ? s.人口_女 : null]);
  }
  return male.some((p) => p[1] !== null) || female.some((p) => p[1] !== null) ? { male, female } : null;
}

export function buildMachiPage(
  juki: ExpSeriesResult,
  census: ExpSeriesResult,
  sex?: { male: ExpPoint[]; female: ExpPoint[] } | null,
): TabTrendPage | null {
  if (!juki && !census) return null;
  const sections: TabTrendSection[] = [];
  const add = (id: string, titleId: string, unitId: string, decimals: number, lines: { label: string; points: ExpPoint[]; color?: string }[], noteIds: string[]) => {
    if (lines.length === 0) return;
    sections.push({ id, chart: { title: t(titleId), unit: t(unitId), decimals, lines }, noteIds });
  };
  const j = juki?.series ?? {};
  const c = census?.series ?? {};
  add("population", "tt-population", "tu-persons", 0, line("tt-population", only(j.population)), ["tn-juki"]);
  // 男女の線は識別色（男＝青・女＝赤紫。人口カードの帯と同じ）。評価の色ではない（D-4/D-18）
  if (sex) {
    add("sex", "tt-sex", "tu-persons", 0, [
      ...(only(sex.male) ? [{ label: t("tl-male"), points: sex.male, color: "var(--male-text)" }] : []),
      ...(only(sex.female) ? [{ label: t("tl-female"), points: sex.female, color: "var(--female-text)" }] : []),
    ], ["tn-juki"]);
  }
  add("natural", "tt-natural", "tu-persons", 0, [...line("tl-births", only(j.births)), ...line("tl-deaths", only(j.deaths))], ["tn-juki"]);
  add("social", "tt-social", "tu-persons", 0, [...line("tl-in", only(j.in_migration)), ...line("tl-out", only(j.out_migration))], ["tn-juki"]);
  add("households", "tt-households", "tu-households", 0, line("tt-households", only(j.households)), ["tn-juki"]);
  add("aging", "tt-aging", "tu-pct", 2, line("tt-aging", only(j.aging_rate_pct)), ["tn-juki"]);
  add("single", "tt-single", "tu-pct", 1, line("tt-single", only(c.single_household_ratio_pct)), ["tn-single"]);
  const sh = industryShares(c);
  add("industry", "tt-industry", "tu-pct", 1, sh ? ["tl-ind1", "tl-ind2", "tl-ind3"].map((id, i) => ({ label: t(id), points: sh[i] })) : [], ["tn-industry"]);
  add("income", "tt-income", "tu-man-yen", 1, line("tt-income", only(c.taxable_income_per_taxpayer_man)), ["tn-income"]);
  if (sections.length === 0) return null;
  return {
    leadId: "tr-lead-machi",
    yearPatternId: "p-cal-year",
    sourceIds: [...(juki ? ["ts-juki"] : []), ...(census ? ["ts-ssds"] : [])],
    updated: [juki?.updated, census?.updated].filter(Boolean).sort().slice(-1)[0] ?? "",
    sections,
  };
}

export interface TrendMunicipality {
  areaCode: string;
  prefectureName: string;
  kaigoInsurerName: string;
  kind?: "ward";
}

export function buildTabTrend(tab: TabTrendKey, muni: TrendMunicipality): TabTrendPage | null {
  if (tab === "gyosei") return null; // 行政は lib/gyosei-trend.ts（カード別の経年を節として並べる）
  const areaCode = muni.areaCode;
  if (tab === "machi") {
    const pop = getPopulationTimeseries(areaCode) ?? getPopulationTimeseriesTrial(areaCode);
    return buildMachiPage(getExpSeries("exp_juki", areaCode), getExpSeries("exp_machi_census", areaCode), sexSeries(pop?.row));
  }
  if (tab === "gikai") {
    const cost = getExpSeries("exp_council_cost", areaCode);
    if (!cost) return null;
    const c = cost.series;
    const sections: TabTrendSection[] = [];
    const total = only(c.council_total);
    if (total) {
      sections.push({ id: "council-total", chart: { title: t("tt-council-total"), unit: t("tu-kjpy"), decimals: 0, lines: line("tt-council-total", total) }, noteIds: ["tn-council"] });
    }
    // 内訳は4系列とも同じ年がそろう年だけ（総額だけの年は上の総額グラフで見える）
    const parts: [string, string][] = [["tl-member", "council_member_pay"], ["tl-staff", "council_staff_pay"], ["tl-supplies", "council_supplies"], ["tl-other", "council_other"]];
    if (parts.every(([, k]) => only(c[k]))) {
      sections.push({ id: "council-breakdown", chart: { title: t("tt-council-breakdown"), unit: t("tu-kjpy"), decimals: 0, lines: parts.map(([id, k]) => ({ label: t(id), points: c[k] })) }, noteIds: ["tn-council"] });
    }
    if (sections.length === 0) return null;
    return { leadId: "tr-lead-gikai", yearPatternId: "p-fy", sourceIds: ["ts-zaisei"], updated: cost.updated, sections };
  }
  if (tab === "kurashi") {
    const sections: TabTrendSection[] = [];
    const sourceIds = new Set<string>();
    const add = (sec: Omit<TabTrendSection, "chart"> & { title: string; unit: string; decimals: number; lines: { label: string; points: ExpPoint[] }[] }, src: string) => {
      if (sec.lines.length === 0) return;
      const { title, unit, decimals, lines, ...rest } = sec;
      sections.push({ ...rest, sourceIds: [src], chart: { title, unit, decimals, lines } });
      sourceIds.add(src);
    };
    // 介護保険料：第8・9期の2点（第7期以前は機械が探せなかった）
    const kaigo = muni.kind === "ward" ? null : (getKaigoPremium(areaCode) ?? getKaigoPremiumTrial(muni));
    if (kaigo) {
      const pts: ExpPoint[] = [[8, kaigo.row.第8期月額基準保険料_円], [9, kaigo.row.第9期月額基準保険料_円]];
      add({ id: "kaigo", yearPatternId: "p-kaigo-term", title: t("tt-kaigo"), unit: t("tu-yen"), decimals: 0, lines: line("tt-kaigo", pts), noteIds: ["tn-kaigo"] }, "ts-mhlw-kaigo");
    }
    const fu = getExpSeries("exp_furusato", areaCode)?.series ?? {};
    add({ id: "furusato-amount", yearPatternId: "p-fy", title: t("tt-furusato-amount"), unit: t("tu-kjpy"), decimals: 0, lines: line("tt-furusato-amount", only(fu.furusato_amount_kjpy)), noteIds: ["tn-furusato"] }, "ts-furusato");
    add({ id: "furusato-count", yearPatternId: "p-fy", title: t("tt-furusato-count"), unit: t("tu-cases"), decimals: 0, lines: line("tt-furusato-count", only(fu.furusato_count)), noteIds: ["tn-furusato"] }, "ts-furusato");
    const iryo = getExpSeries("exp_iryo", areaCode)?.series ?? {};
    add({ id: "med-facilities", title: t("tt-med-facilities"), unit: t("tu-sites"), decimals: 0, lines: [...line("tl-hospitals", only(iryo.hospitals)), ...line("tl-clinics", only(iryo.clinics)), ...line("tl-dental", only(iryo.dental_clinics))], noteIds: ["tn-iryo"] }, "ts-ssds");
    add({ id: "doctors", title: t("tt-doctors"), unit: t("tu-persons"), decimals: 0, lines: line("tt-doctors", only(iryo.doctors)), noteIds: ["tn-iryo"] }, "ts-ssds");
    const hoiku = getExpSeries("exp_hoiku", areaCode)?.series ?? {};
    add({ id: "nursery", title: t("tt-nursery"), unit: t("tu-sites"), decimals: 0, lines: line("tt-nursery", only(hoiku.nursery_facilities)), noteIds: ["tn-nursery"] }, "ts-ssds");
    const cap = getExpSeries("exp_nursery_capacity", areaCode)?.series ?? {};
    add({ id: "nursery-cap", title: t("tt-nursery-cap"), unit: t("tu-persons"), decimals: 0, lines: line("tt-nursery-cap", only(cap.nursery_capacity)), noteIds: ["tn-nursery-cap"] }, "ts-cfa");
    const ky = getExpSeries("exp_kyoiku", areaCode)?.series ?? {};
    add({ id: "schools", title: t("tt-schools"), unit: t("tu-sites"), decimals: 0, lines: [...line("tl-kinder", only(ky.kindergartens)), ...line("tl-elem", only(ky.elementary_schools)), ...line("tl-junior", only(ky.junior_high_schools))], noteIds: ["tn-school"] }, "ts-ssds");
    add({ id: "pupils", title: t("tt-pupils"), unit: t("tu-persons"), decimals: 0, lines: [...line("tl-kinder-children", only(ky.kindergarten_children)), ...line("tl-elem-pupils", only(ky.elementary_pupils)), ...line("tl-junior-pupils", only(ky.junior_high_pupils))], noteIds: ["tn-school"] }, "ts-ssds");
    const fo = getExpSeries("exp_forest_tax", areaCode)?.series ?? {};
    add({ id: "forest", yearPatternId: "p-fy", title: t("tt-forest"), unit: t("tu-kjpy"), decimals: 0, lines: line("tt-forest", only(fo.forest_tax_kjpy)), noteIds: ["tn-forest"] }, "ts-forest");
    if (sections.length === 0) return null;
    return { leadId: "tr-lead-kurashi", yearPatternId: "p-cal-year", sourceIds: [...sourceIds], updated: "", sections };
  }
  return null;
}
