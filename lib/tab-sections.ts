// lib/tab-sections.ts — タブの中の番号つきの節と、カードの並び（2026-12-15 運営者指示「UIプロトタイプが正」）。
// 節ごとに並べるカードの id（市町村・県・区で共通。そのページに無いカードは飛ばし、カードが1枚も無い節は出さない＝番号は出た節で数える）。
// ・カードは横に2枚。配列でまとめた id は、1枚分の幅に縦に積む（議員定数と議長・副議長）
// ・横幅いっぱいのカード（gridSize: "wide"）の前や節の終わりで1枚余ったら、その1枚を横幅いっぱいにする（凸凹にしない）
// ・行政は首長を先頭（2026-12-15 運営者裁定）
// ・どの節にも入っていないカードは、最後に見出しなしで並べる（カードを足したときの取りこぼし防止）
import type { IaTab } from "@/lib/card-registry";

export type TabSection = { id: string; cards: (string | string[])[] };

export const TAB_SECTIONS: Record<IaTab, TabSection[]> = {
  machi: [
    { id: "sec-people", cards: ["m1-population", "m1-household", "m1-single-household-aging"] },
    { id: "sec-industry-income", cards: ["m1-industry-composition", "m1-top-industries", "m1-daynight-ratio", "m1-taxable-income"] },
  ],
  gyosei: [
    { id: "sec-chief", cards: ["m2-chief"] },
    { id: "sec-revenue", cards: ["m2-finance-overview", "m2-finance-expenditure"] },
    { id: "sec-spending", cards: ["m3-expenditure", "m2-fiscal-health"] },
  ],
  gikai: [
    { id: "sec-decisions", cards: ["gikai-giketsu", "gikai-gijiroku"] },
    { id: "sec-members", cards: [["gikai-teisu", "gikai-cho-fukucho"], "gikai-kaiha"] },
    { id: "sec-gikai-cost", cards: ["gikai-hi"] },
  ],
  kurashi: [
    { id: "sec-care", cards: ["m1-kodomo-iryohi", "m2-kaigo-premium", "kurashi-compare"] },
    { id: "sec-services", cards: ["l18-school", "l18-medical", "l18-nursery"] },
    // 県のページのくらし（看護。L-18）
    { id: "sec-medical", cards: ["l18-pref-nursing"] },
    { id: "sec-safety", cards: ["l18-pref-fire", "l18-pref-police"] },
    { id: "sec-tax", cards: ["m4-5-furusato", "l8-forest-tax"] },
  ],
};

/** 1マス（縦に積んだカードは複数）。wide＝横幅いっぱい */
export type TabCell<T> = { cards: T[]; wide: boolean };

function layout<T extends { gridSize?: string }>(groups: T[][]): TabCell<T>[] {
  const out: TabCell<T>[] = [];
  let open = false; // 左の列だけ埋まっている
  for (const cards of groups) {
    const wide = cards.some((c) => c.gridSize === "wide");
    if (wide && open) out[out.length - 1].wide = true;
    out.push({ cards, wide });
    open = wide ? false : !open;
  }
  if (open && out.length) out[out.length - 1].wide = true;
  return out;
}

/** カードを節とマスに分ける。最後の要素の id が null の組は、どの節にも無いカード */
export function groupBySection<T extends { id: string; gridSize?: string }>(tab: IaTab, cards: T[]): { id: string | null; cells: TabCell<T>[] }[] {
  const byId = new Map(cards.map((c) => [c.id, c]));
  const used = new Set<string>();
  const out: { id: string | null; cells: TabCell<T>[] }[] = [];
  for (const s of TAB_SECTIONS[tab] ?? []) {
    const groups = s.cards
      .map((x) => (Array.isArray(x) ? x : [x]).flatMap((id) => byId.get(id) ?? []))
      .filter((g) => g.length > 0);
    groups.flat().forEach((c) => used.add(c.id));
    if (groups.length) out.push({ id: s.id, cells: layout(groups) });
  }
  const rest = cards.filter((c) => !used.has(c.id));
  if (rest.length) out.push({ id: null, cells: layout(rest.map((c) => [c])) });
  return out;
}
