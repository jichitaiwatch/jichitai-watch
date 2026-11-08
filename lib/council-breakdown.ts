// lib/council-breakdown.ts
//
// 議会費カードに出す内訳（議員報酬等・職員給・物件費・その他）。系列は data/exp_council_cost*.json（L-18）。
// カード本体の議会費（年度＝最新）と、系列の同じ年度の総額が一致するときだけ内訳を出す（一致しなければ null＝出さない）。
// サーバー側（ビルド時）専用。
import { getExpSeries } from "@/lib/expansion-series";

export interface CouncilBreakdown {
  fy: number;
  items: { id: "tl-member" | "tl-staff" | "tl-supplies" | "tl-other"; thousandYen: number }[];
}

export function getCouncilBreakdown(areaCode: string, currentTotal: number | null): CouncilBreakdown | null {
  const s = getExpSeries("exp_council_cost", areaCode)?.series;
  if (!s || currentTotal === null) return null;
  const at = (k: string, fy: number) => s[k]?.find((p) => p[0] === fy)?.[1] ?? null;
  const fys = (s.council_total ?? []).map((p) => p[0]).sort((a, b) => b - a);
  const fy = fys[0];
  if (fy === undefined || at("council_total", fy) !== currentTotal) return null;
  const parts = [
    ["tl-member", at("council_member_pay", fy)],
    ["tl-staff", at("council_staff_pay", fy)],
    ["tl-supplies", at("council_supplies", fy)],
    ["tl-other", at("council_other", fy)],
  ] as const;
  if (parts.some(([, v]) => v === null)) return null;
  return { fy, items: parts.map(([id, v]) => ({ id, thousandYen: v as number })) };
}
