"use client";

import type { ReactNode } from "react";
import { Donut } from "@/components/ui/Parts";
import { COL_AGING, COL_SINGLE, fillTpl, rowName, useCompare, type ComparePickMsgs, type ComparePref } from "@/components/ComparePicker";

// components/RatioCompare.tsx — 「年齢と世帯構成」（UIプロトタイプ）。高齢化率と単身世帯割合を、それぞれ円2つで並べる。
// 1つ目＝この団体。2つ目＝選んだ相手。選んでいない間は平均（市町村＝類似団体平均、県＝全国平均）を灰色で置く。
// 色は指標の識別（高齢化率＝からし色、単身世帯割合＝紫。どちらも淡く）。相手は同じ色をさらに淡く、平均は灰色。
// 良し悪しの色ではない（D-4/D-6/D-18）。

export interface RatioItem {
  id: "aging" | "single";
  heading: string;
  period: string;
  self: number;
  /** 平均（比較を止めているときは null） */
  avg: number | null;
  /** 全国順位と平均の1行 */
  note: ReactNode;
}
export interface RatioMsgs extends ComparePickMsgs {
  noValue: string;
  live: string; // 「比べる相手 {name}：{values}」
}

const pct = (v: number) => `${v.toFixed(2).replace(/\.?0+$/, "")}%`;

export function RatioCompare({ items, avgLabel, selfLabel, selfCode, prefs, msgs, mode = "muni" }: { items: RatioItem[]; avgLabel: string; selfLabel: string; selfCode?: string; prefs?: ComparePref[]; msgs: RatioMsgs; mode?: "muni" | "pref" }) {
  const { picker, target } = useCompare({ selfCode, selfLabel, prefs, msgs, mode });
  const peerOf = (id: RatioItem["id"]) => (target ? (target[id === "aging" ? COL_AGING : COL_SINGLE] as number | null) : null);
  return (
    <>
      {picker}
      <div className="ui-pickbody ui-pair">
        {items.map((it) => {
          const peer = peerOf(it.id);
          const second = target ? { v: peer, name: rowName(target), ink: `var(--ring-${it.id}-peer)` } : it.avg !== null ? { v: it.avg, name: avgLabel, ink: "#bcc7c2" } : null;
          return (
            <div key={it.id}>
              <h4>{it.heading}</h4>
              <span className="ui-small">{it.period}</span>
              <div className={`ui-rings${second ? "" : " is-one"}`}>
                <Donut parts={[it.self, 100 - it.self]} colors={[`var(--ring-${it.id})`, "var(--ring-rest)"]} small={selfLabel} big={pct(it.self)} />
                {second && <Donut parts={second.v === null ? [0, 100] : [second.v, 100 - second.v]} colors={[second.ink, "var(--ring-rest)"]} small={second.name} big={second.v === null ? msgs.noValue : pct(second.v)} />}
              </div>
              {it.note}
            </div>
          );
        })}
      </div>
      <p className="sr-only" aria-live="polite">
        {target ? fillTpl(msgs.live, { name: rowName(target), values: items.map((it) => `${it.heading} ${peerOf(it.id) === null ? msgs.noValue : pct(peerOf(it.id) as number)}`).join("、") }) : ""}
      </p>
    </>
  );
}
