// lib/expansion-series.ts
//
// 次版の拡充（docs/launch-backlog.md L-18）で作った長期系列 data/exp_*[_県コード].json を area_code で引く（サーバー側＝ビルド時専用）。
// 岐阜（21）は data/{group}.json、他県は data/{group}_{県コード}.json で、試作県は TRIAL_PREF_CODES にある県だけ読む（trial-datasets.ts と同じ規律）。
// 系列は [年, 値][]。値が null の年は「機械が読み取れなかった／原資料に無い」点で、0 にも補間にもしない（D-25）。
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { TRIAL_PREF_CODES } from "@/lib/trial";

export type ExpPoint = [number, number | null];

export interface ExpSeriesSet {
  series: Record<string, ExpPoint[]>;
  updated: string;
}

interface ExpFile {
  updated: string;
  data: { area_code: string; series: Record<string, unknown> }[];
}

const cache = new Map<string, Map<string, ExpFile["data"][number]>>();

function load(group: string, pref: string): Map<string, ExpFile["data"][number]> {
  const key = `${group}_${pref}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const map = new Map<string, ExpFile["data"][number]>();
  const isDefault = pref === "21";
  if (isDefault || TRIAL_PREF_CODES.includes(pref)) {
    const path = join(process.cwd(), "data", isDefault ? `${group}.json` : `${group}_${pref}.json`);
    if (existsSync(path)) {
      const f = JSON.parse(readFileSync(path, "utf-8")) as ExpFile;
      for (const r of f.data) map.set(r.area_code, r);
      (map as unknown as { updated: string }).updated = f.updated;
    }
  }
  cache.set(key, map);
  return map;
}

/** group（例 "exp_juki"）の areaCode（6桁）の系列。ファイルも団体も無ければ null（＝未整備）。 */
export function getExpSeries(group: string, areaCode: string): ExpSeriesSet | null {
  const map = load(group, areaCode.slice(0, 2));
  const row = map.get(areaCode);
  if (!row) return null;
  const series: Record<string, ExpPoint[]> = {};
  for (const [k, v] of Object.entries(row.series)) {
    if (Array.isArray(v) && v.every((p) => Array.isArray(p) && p.length === 2)) series[k] = v as ExpPoint[];
  }
  return { series, updated: (map as unknown as { updated: string }).updated };
}
