"use client";

import { useState, type ReactNode } from "react";
import { Donut, PALETTE } from "@/components/ui/Parts";

// components/ui/RingBreak.tsx — 円グラフと内訳の一覧（UIプロトタイプの歳入・歳出）。
// 円の中央には、いちばん大きい項目の名前と割合を出す。一覧の項目に乗せる（またはさわる）と、その項目に替わる。
// 色は項目を見分けるための色（歳出は費目ごとに決まった色、ほかは大きい順に機械的に割り当て）で、評価の色ではない（D-4/D-6/D-18）。

export interface RingPart {
  key: string;
  label: ReactNode;
  pct: number;
  pctText: string;
  amount: ReactNode;
  /** 色の番号（PALETTE）。無ければ並び順 */
  color?: number;
  /** 決まった色（歳出の費目）。color より優先 */
  ink?: string;
}

export function RingBreak({ parts, lead }: { parts: RingPart[]; lead?: ReactNode }) {
  const max = parts.reduce((m, p, i) => (p.pct > parts[m].pct ? i : m), 0);
  const [hover, setHover] = useState<number | null>(null);
  const on = hover ?? max;
  const colors = parts.map((p, i) => p.ink ?? PALETTE[p.color ?? i]);
  const ring = <Donut parts={parts.map((p) => p.pct)} colors={colors} small={parts[on].label} big={parts[on].pctText} hot={hover ?? undefined} />;
  const list = (
    <ul>
      {parts.map((p, i) => (
        <li key={p.key} className="ui-part" onPointerEnter={() => setHover(i)} onPointerLeave={() => setHover(null)}>
          <div>
            <i className="ui-key" style={{ background: colors[i] }} />
            <span>{p.label}</span>
            <b>{p.pctText}</b>
          </div>
          <small>{p.amount}</small>
        </li>
      ))}
    </ul>
  );
  if (lead)
    return (
      <div className="ui-cost">
        <div>{lead}</div>
        {ring}
        {list}
      </div>
    );
  return (
    <div className="ui-break">
      {ring}
      {list}
    </div>
  );
}
