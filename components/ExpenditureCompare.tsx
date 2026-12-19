"use client";

import type { CSSProperties } from "react";
import { yenAmount } from "@/lib/format-units";
import { Bars, EXP_COLORS, Mark, type BarRow, type MarkId } from "@/components/ui/Parts";
import { COL_EXP, fillTpl as fill, rowName as name, useCompare, type ComparePickMsgs, type ComparePref } from "@/components/ComparePicker";

// components/ExpenditureCompare.tsx — 分野別支出の棒と、比べる相手の選択欄（UIプロトタイプ）。
// 棒の長さは費目の中の最大値を100%にする（費目の間では比べない）。色は費目の色（歳出の円・推移と同じ）：この団体＝濃い、相手＝同じ色の淡いもの、平均＝灰色の斜線（D-18）

export interface ExpCategory {
  id: string;
  label: string;
  mark: MarkId;
  /** 比較ファイルの列（gen-compare.mjs の KEYS の順） */
  col: number;
  self: number;
  pref: number | null;
  nat: number | null;
}
export interface ExpCompareMsgs extends ComparePickMsgs {
  prefAvg: string;
  natAvg: string;
  yen: string; // 「{amount}円」
  yearDiffers: string; // 「比べる相手の値は{year}です」
  liveSummary: string; // 「{name}：{values}」
  noValue: string;
}

export function ExpenditureCompare({ categories, selfLabel, selfCode, prefs, msgs, mode = "muni" }: { mode?: "muni" | "pref"; categories: ExpCategory[]; selfLabel: string; selfCode?: string; prefs?: ComparePref[]; msgs: ExpCompareMsgs }) {
  const { picker, target, file, selfFile } = useCompare({ selfCode, selfLabel, prefs, msgs, mode });
  const yen = (v: number) => fill(msgs.yen, { amount: yenAmount(v) });
  const valueOf = (c: ExpCategory) => (target ? (target[COL_EXP + c.col] as number | null) : null);
  return (
    <>
      {picker}
      <div className="ui-pickbody">
        <div className="ui-grid4">
          {categories.map((c) => {
            const tv = valueOf(c);
            const rows: BarRow[] = [
              { key: "self", label: selfLabel, value: c.self, text: yen(c.self) },
              ...(target ? [{ key: "peer", label: name(target), value: tv ?? 0, text: tv === null ? msgs.noValue : yen(tv), kind: "peer" as const }] : []),
              ...(c.pref !== null ? [{ key: "pref", label: msgs.prefAvg, value: c.pref, text: yen(c.pref), kind: "avg" as const }] : []),
              ...(c.nat !== null ? [{ key: "nat", label: msgs.natAvg, value: c.nat, text: yen(c.nat), kind: "avg" as const }] : []),
            ];
            return (
              <div key={c.id}>
                <h4 style={{ "--mark": EXP_COLORS[c.id] } as CSSProperties}><Mark k={c.mark} />{c.label}</h4>
                <Bars rows={rows} ink={EXP_COLORS[c.id]} />
              </div>
            );
          })}
        </div>
        {target && mode === "muni" && file?.year && selfFile?.year && file.year !== selfFile.year && <p className="ui-note" style={{ marginTop: 14 }}>{fill(msgs.yearDiffers, { year: file.year })}</p>}
      </div>
      <p className="sr-only" aria-live="polite">
        {target ? fill(msgs.liveSummary, { name: name(target), values: categories.map((c) => { const v = valueOf(c); return `${c.label} ${v !== null ? yen(v) : msgs.noValue}`; }).join("、") }) : ""}
      </p>
    </>
  );
}
