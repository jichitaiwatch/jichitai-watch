// lib/pref-fact-cards.ts
//
// 県版くらし3枚（看護・消防と救急・警察と安全）の最新値を data/exp_pref_kurashi.json（L-18）から作る。サーバー側（ビルド時）専用。
// 各項目は系列の最新の年。人口10万人あたり＝同じ年の総人口で割った派生値（スクリプト側で算出済み）。全国値は地域コード 00000 の同じ年の値、
// 順位は47都道府県の同じ年の人口10万人あたりの大きい順（単一指標の実測値の並び）。値の無い項目は出さない（D-25）。
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { tf } from "@/lib/i18n";
import type { PrefFactItem } from "@/components/PrefFactCard";
import type { DataMeta } from "@/lib/metrics";

type Pts = [number, number | null][];
interface PrefRow { area_code: string; series: Record<string, Pts | Record<string, unknown>> }
interface File { updated: string; data: PrefRow[] }

let cache: File | null | undefined;
function load(): File | null {
  if (cache !== undefined) return cache;
  const p = join(process.cwd(), "data", "exp_pref_kurashi.json");
  cache = existsSync(p) ? (JSON.parse(readFileSync(p, "utf-8")) as File) : null;
  return cache;
}

const pts = (row: PrefRow | undefined, key: string) => (row?.series[key] as Pts | undefined);
const at = (p: Pts | undefined, y: number) => p?.find((q) => q[0] === y)?.[1] ?? null;

type Spec = { labelId: string; key: string; unitId: string; per100k: boolean };
const SSDS_URL = "https://www.e-stat.go.jp/regional-statistics/ssdsview/prefecture";

function build(prefCode: string, specs: Spec[]): { row: { items: PrefFactItem[] }; meta: DataMeta } | null {
  const f = load();
  if (!f) return null;
  const me = f.data.find((r) => r.area_code === `${prefCode}000`);
  const nat = f.data.find((r) => r.area_code === "00000");
  const prefs = f.data.filter((r) => r.area_code !== "00000");
  if (!me) return null;
  const items: PrefFactItem[] = [];
  for (const sp of specs) {
    const p = pts(me, sp.key);
    const last = p ? [...p].reverse().find((q) => q[1] !== null) : undefined;
    if (!last) continue;
    const [y, v] = last as [number, number];
    const item: PrefFactItem = { labelId: sp.labelId, value: v, unitId: sp.unitId, when: tf("p-cal-year", { y: String(y) }) };
    if (sp.per100k) {
      const mine = at(pts(me, `${sp.key}_per100k`), y);
      if (mine !== null) {
        const all = prefs.map((r) => at(pts(r, `${sp.key}_per100k`), y)).filter((x): x is number => x !== null);
        item.per100k = {
          value: mine,
          national: at(pts(nat, `${sp.key}_per100k`), y),
          rank: all.length === prefs.length ? all.filter((x) => x > mine).length + 1 : null,
          total: all.length,
        };
      }
    }
    items.push(item);
  }
  if (items.length === 0) return null;
  return { row: { items }, meta: { sourceUrl: SSDS_URL, updated: f.updated, fetchedAt: f.updated } };
}

export const getNursingCard = (c: string) =>
  build(c, [
    { labelId: "pl-nurses", key: "nurses_medical", unitId: "tu-persons", per100k: true },
    { labelId: "pl-assistant-nurses", key: "assistant_nurses_medical", unitId: "tu-persons", per100k: true },
    { labelId: "pl-phn", key: "public_health_nurses", unitId: "tu-persons", per100k: true },
  ]);

export const getFireCard = (c: string) =>
  build(c, [
    { labelId: "pl-fire-stations", key: "fire_stations", unitId: "tu-stations", per100k: false },
    { labelId: "pl-fire-corps", key: "fire_corps_units", unitId: "tu-units", per100k: false },
    { labelId: "pl-ambulances", key: "ambulances", unitId: "tu-vehicles", per100k: true },
    { labelId: "pl-ambulance-dispatch", key: "ambulance_dispatches", unitId: "tu-cases", per100k: true },
    { labelId: "pl-building-fires", key: "building_fires", unitId: "tu-cases", per100k: true },
    { labelId: "pl-fire-casualties", key: "fire_casualties", unitId: "tu-persons", per100k: true },
    { labelId: "pl-fire-damage", key: "fire_damage_kjpy", unitId: "tu-kjpy", per100k: false },
  ]);

export const getPoliceCard = (c: string) =>
  build(c, [
    { labelId: "pl-police", key: "police_officers", unitId: "tu-persons", per100k: true },
    { labelId: "pl-crimes", key: "criminal_offenses_known", unitId: "tu-cases", per100k: true },
    { labelId: "pl-traffic-accidents", key: "traffic_accidents", unitId: "tu-cases", per100k: true },
    { labelId: "pl-traffic-casualties", key: "traffic_casualties", unitId: "tu-persons", per100k: true },
  ]);
