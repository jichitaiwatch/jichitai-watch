// lib/pref-areas.ts — 県ページの地域区分（data/pref_areas.json。作り方は scripts/regions/gen_pref_areas.py）。
// 2026-12-14 運営者裁定（docs/launch-backlog.md L-19）：県ページの市町村は地域で分け、区分内は団体コード順。
// 区分の無い県は null を返し、呼び出し側は従来どおり県内の一覧を1つにまとめて出す（D-25：無いものは推定で作らない）。
// 照合キーは県コード2桁と団体コード6桁（D-17）。サーバー側でだけ使う。
import prefAreas from "@/data/pref_areas.json";
import { LOCALE } from "@/lib/locale";

export interface PrefArea {
  id: string;
  name: string;
  /** 方位と代表都市の補足（原則③） */
  sub: string;
  areaCodes: string[];
}

type Raw = { prefectures: Record<string, { areas: { id: string; name: { ja: string; en: string }; sub: { ja: string; en: string }; area_codes: string[] }[] }> };

export function getPrefAreas(prefCode: string): PrefArea[] | null {
  const p = (prefAreas as Raw).prefectures[prefCode];
  if (!p) return null;
  return p.areas.map((a) => ({ id: a.id, name: a.name[LOCALE], sub: a.sub[LOCALE], areaCodes: [...a.area_codes].sort() }));
}
