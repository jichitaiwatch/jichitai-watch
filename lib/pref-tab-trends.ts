// lib/pref-tab-trends.ts
//
// 県庁ページの「くらし」の推移（/{県}/{県庁}/trends/kurashi・L-18・2026-11-08）。市町村のタブ別の推移（lib/tab-trends.ts）に合わせた形。
// 系列は data/exp_pref_kurashi.json（scripts/build_exp_pref_series_api.py）。「ある項目だけ」出す（D-25）。
// 人口10万人あたりは県と全国（同じ年）を同じグラフに重ねる（事実の並べ方のみ・評価語なし）。サーバー側（ビルド時）専用。
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import type { ExpPoint } from "@/lib/expansion-series";
import { t } from "@/lib/i18n";
import { buildMachiPage, type TabTrendPage, type TabTrendSection } from "@/lib/tab-trends";

type Series = Record<string, ExpPoint[]>;
interface Row { area_code: string; series: Series }
interface File { updated: string; data: Row[] }

let cache: File | null | undefined;
function load(): File | null {
  if (cache !== undefined) return cache;
  const p = join(process.cwd(), "data", "exp_pref_kurashi.json");
  cache = existsSync(p) ? (JSON.parse(readFileSync(p, "utf-8")) as File) : null;
  return cache;
}

const only = (pts: ExpPoint[] | undefined) => (pts && pts.some((p) => p[1] !== null) ? pts : undefined);

export function buildPrefKurashiTrend(prefCode: string): TabTrendPage | null {
  const f = load();
  const me = f?.data.find((r) => r.area_code === `${prefCode}000`);
  const nat = f?.data.find((r) => r.area_code === "00000");
  if (!f || !me) return null;
  const s = me.series;
  const sections: TabTrendSection[] = [];
  const add = (id: string, titleId: string, unitId: string, lines: { label: string; points: ExpPoint[] | undefined }[], noteId: string) => {
    const ok = lines.filter((l): l is { label: string; points: ExpPoint[] } => l.points !== undefined);
    if (ok.length === 0) return;
    sections.push({ id, chart: { title: t(titleId), unit: t(unitId), decimals: unitId.startsWith("tu-p100k") ? 2 : 0, lines: ok }, noteIds: [noteId] });
  };
  const one = (titleId: string, key: string) => [{ label: t(titleId), points: only(s[key]) }];
  const vs = (key: string) => [
    { label: t("tl-this-pref"), points: only(s[`${key}_per100k`]) },
    { label: t("tl-national"), points: only(nat?.series[`${key}_per100k`]) },
  ];

  add("nurses", "tt-p-nurses", "tu-persons", [
    { label: t("tl-nurses"), points: only(s.nurses_medical) },
    { label: t("tl-assistant-nurses"), points: only(s.assistant_nurses_medical) },
    { label: t("tl-phn"), points: only(s.public_health_nurses) },
  ], "pn-nursing");
  add("nurses-100k", "tt-p-nurses-100k", "tu-p100k-persons", vs("nurses_medical"), "pn-nursing");

  add("fire-stations", "tt-p-fire-stations", "tu-stations", one("tt-p-fire-stations", "fire_stations"), "pn-fire");
  add("fire-corps", "tt-p-fire-corps", "tu-units", one("tt-p-fire-corps", "fire_corps_units"), "pn-fire");
  add("ambulances", "tt-p-ambulances", "tu-vehicles", one("tt-p-ambulances", "ambulances"), "pn-fire");
  add("dispatch", "tt-p-dispatch", "tu-cases", one("tt-p-dispatch", "ambulance_dispatches"), "pn-fire");
  add("dispatch-100k", "tt-p-dispatch-100k", "tu-p100k-cases", vs("ambulance_dispatches"), "pn-fire");
  add("bfires", "tt-p-bfires", "tu-cases", one("tt-p-bfires", "building_fires"), "pn-fire");
  add("bfires-100k", "tt-p-bfires-100k", "tu-p100k-cases", vs("building_fires"), "pn-fire");
  add("fcas", "tt-p-fcas", "tu-persons", one("tt-p-fcas", "fire_casualties"), "pn-fire");
  add("fdamage", "tt-p-fdamage", "tu-kjpy", one("tt-p-fdamage", "fire_damage_kjpy"), "pn-fire");

  add("police", "tt-p-police", "tu-persons", one("tt-p-police", "police_officers"), "pn-police");
  add("police-100k", "tt-p-police-100k", "tu-p100k-persons", vs("police_officers"), "pn-police");
  add("crimes", "tt-p-crimes", "tu-cases", one("tt-p-crimes", "criminal_offenses_known"), "pn-police");
  add("crimes-100k", "tt-p-crimes-100k", "tu-p100k-cases", vs("criminal_offenses_known"), "pn-police");
  add("tacc", "tt-p-tacc", "tu-cases", one("tt-p-tacc", "traffic_accidents"), "pn-police");
  add("tacc-100k", "tt-p-tacc-100k", "tu-p100k-cases", vs("traffic_accidents"), "pn-police");
  add("tcas", "tt-p-tcas", "tu-persons", one("tt-p-tcas", "traffic_casualties"), "pn-police");

  if (sections.length === 0) return null;
  return { leadId: "tr-lead-pref-kurashi", yearPatternId: "p-cal-year", sourceIds: ["src-ssds-estat"], updated: f.updated, sections };
}

// 県庁ページの「議会のすがた」の推移（L-18）。系列は data/exp_pref_council_cost.json。市町村と同じく総額と内訳（4系列がそろう年だけ）。
let costCache: File | null | undefined;
export function buildPrefGikaiTrend(prefCode: string): TabTrendPage | null {
  if (costCache === undefined) {
    const p = join(process.cwd(), "data", "exp_pref_council_cost.json");
    costCache = existsSync(p) ? (JSON.parse(readFileSync(p, "utf-8")) as File) : null;
  }
  const row = costCache?.data.find((r) => r.area_code === `${prefCode}000`);
  if (!costCache || !row) return null;
  const c = row.series;
  const sections: TabTrendSection[] = [];
  const total = only(c.council_total);
  if (total) sections.push({ id: "council-total", chart: { title: t("tt-council-total"), unit: t("tu-kjpy"), decimals: 0, lines: [{ label: t("tt-council-total"), points: total }] }, noteIds: ["tn-council"] });
  const parts: [string, string][] = [["tl-member", "council_member_pay"], ["tl-staff", "council_staff_pay"], ["tl-supplies", "council_supplies"], ["tl-other", "council_other"]];
  if (parts.every(([, k]) => only(c[k]))) {
    sections.push({ id: "council-breakdown", chart: { title: t("tt-council-breakdown"), unit: t("tu-kjpy"), decimals: 0, lines: parts.map(([id, k]) => ({ label: t(id), points: c[k] })) }, noteIds: ["tn-council"] });
  }
  if (sections.length === 0) return null;
  return { leadId: "tr-lead-gikai", yearPatternId: "p-fy", sourceIds: ["ts-zaisei"], updated: costCache.updated, sections };
}

// 県庁ページの「行政のすがた」の推移（L-18）。系列は data/exp_pref_finance.json（歳入・歳出総額と主な費目の歳出額。金額のみ）。
let finCache: File | null | undefined;
export function buildPrefGyoseiTrend(prefCode: string): TabTrendPage | null {
  if (finCache === undefined) {
    const p = join(process.cwd(), "data", "exp_pref_finance.json");
    finCache = existsSync(p) ? (JSON.parse(readFileSync(p, "utf-8")) as File) : null;
  }
  const row = finCache?.data.find((r) => r.area_code === `${prefCode}000`);
  if (!finCache || !row) return null;
  const c = row.series;
  const sections: TabTrendSection[] = [];
  const lines = (defs: [string, string][]) => defs.flatMap(([id, k]) => (only(c[k]) ? [{ label: t(id), points: c[k] }] : []));
  const scale = lines([["revenue", "revenue_total"], ["expenditure", "expenditure_total"]]);
  if (scale.length) sections.push({ id: "finance-scale", chart: { title: t("tt-p-fin-scale"), unit: t("tu-kjpy"), decimals: 0, lines: scale }, noteIds: ["tn-pref-finance"] });
  const purpose = lines([["exp-public-welfare", "welfare"], ["exp-education", "education"], ["exp-civil-eng", "civil_eng"], ["exp-ordinary-construction", "ordinary_construction"]]);
  if (purpose.length) sections.push({ id: "finance-purpose", chart: { title: t("tt-p-fin-purpose"), unit: t("tu-kjpy"), decimals: 0, lines: purpose }, noteIds: ["tn-pref-finance"] });
  // 健全化判断比率（総務省「健全化判断比率及び資金不足比率の概要」）。系列のある県だけ節にする（D-25）
  const kz = loadDataFile("exp_pref_kenzenka.json")?.data.find((r) => r.area_code === `${prefCode}000`);
  const kzOne = (id: string, titleId: string, k: string) => {
    if (kz && only(kz.series[k])) sections.push({ id, chart: { title: t(titleId), unit: t("tu-pct"), decimals: 1, lines: [{ label: t(titleId), points: kz.series[k] }] }, noteIds: ["tn-pref-kenzenka"] });
  };
  kzOne("finance-debt-service", "tt-p-fin-health", "real_debt_service_pct");
  kzOne("finance-future-burden", "tt-p-fin-burden", "future_burden_pct");
  const kzLines = sections.filter((x) => x.id.startsWith("finance-") && x.noteIds.includes("tn-pref-kenzenka"));
  if (sections.length === 0) return null;
  const sourceIds = ["ts-zaisei", ...(kzLines.length ? ["ts-kenzenka"] : [])];
  return { leadId: "tr-lead-pref-gyosei", yearPatternId: "p-fy", sourceIds, updated: finCache.updated, sections };
}

// 県庁ページの「まち」の推移。系列は data/exp_pref_juki.json（住基）・data/exp_pref_machi_census.json（国勢調査・課税）。節の構成は市町村と同じ（buildMachiPage）。
const dataFileCache = new Map<string, File | null>();
function loadDataFile(name: string): File | null {
  if (!dataFileCache.has(name)) {
    const p = join(process.cwd(), "data", name);
    dataFileCache.set(name, existsSync(p) ? (JSON.parse(readFileSync(p, "utf-8")) as File) : null);
  }
  return dataFileCache.get(name) ?? null;
}
export function buildPrefMachiTrend(prefCode: string): TabTrendPage | null {
  const pick = (name: string) => {
    const f = loadDataFile(name);
    const row = f?.data.find((r) => r.area_code === `${prefCode}000`);
    return f && row ? { series: row.series, updated: f.updated } : null;
  };
  return buildMachiPage(pick("exp_pref_juki.json"), pick("exp_pref_machi_census.json"));
}

/** 県庁ページの推移（くらし・議会・行政）。系列のあるタブだけ */
export const PREF_TAB_TREND_KEYS = ["machi", "kurashi", "gikai", "gyosei"] as const;
export type PrefTabTrendKey = (typeof PREF_TAB_TREND_KEYS)[number];
export function buildPrefTabTrend(tab: PrefTabTrendKey, prefCode: string): TabTrendPage | null {
  return tab === "machi" ? buildPrefMachiTrend(prefCode) : tab === "kurashi" ? buildPrefKurashiTrend(prefCode) : tab === "gikai" ? buildPrefGikaiTrend(prefCode) : buildPrefGyoseiTrend(prefCode);
}
