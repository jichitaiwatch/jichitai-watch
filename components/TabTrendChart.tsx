"use client";

import { useRef } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ReferenceLine } from "recharts";
import { SrOnlyDataTable } from "./SrOnlyDataTable";
import { useScrollRegion, SCROLL_REGION_FOCUS } from "./useScrollRegion";
import { useBoxWidth } from "./useBoxWidth";

/**
 * タブ単位の推移ページ（/{県}/{市}/trends/{machi|gikai|kurashi}）の折れ線グラフ1枚。
 * 文言（見出し・系列名・単位・年の書式・「データなし」・読み上げ用の名前）はすべてサーバー側が辞書から引いて文字列で渡す
 * （辞書全体をブラウザ用ファイルに入れない・frontend-architecture §5.8 7）。
 * 規律: 線は実測点を直線で結ぶ（補間なし）・値の無い年は線をつながない（D-25）・色は中立（評価色を使わない・D-4/D-18）。
 */
export interface TrendLine {
  label: string;
  points: [number, number | null][];
  /** 線の色（男女など識別色が決まっている系列だけ。無ければ順番の中立色） */
  color?: string;
}
export interface TrendChartProps {
  title: string;
  /** 値の後ろに付ける単位（「人」「％」など。無ければ空） */
  unit: string;
  /** 「単位：人」のような見出し下の表示（辞書 p-unit-note） */
  unitNote: string;
  decimals: number;
  lines: TrendLine[];
  /** 「2020年」「FY2023」のような年の表示（"{y}"を差し込んだ書式の文字列。呼び出し側は yearPattern を渡す） */
  yearPattern: string;
  noData: string;
  scrollLabel: string;
  graphLabel: string;
  yearHeader: string;
}

const COLORS = ["#087569", "#426994", "#d79336", "#90668d"]; // 線は細いので、円の色（app/ui.css の --c1〜--c4）より濃くする
const PITCH = 14; // 1年あたりの最小の幅。カードの幅に収まるときは、カードの幅いっぱいに描く

function fmtNum(v: number, decimals: number) {
  return v.toLocaleString("ja-JP", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}

export function TabTrendChart(p: TrendChartProps) {
  const ref = useRef<HTMLDivElement>(null);
  const region = useScrollRegion(ref, p.scrollLabel);
  const box = useBoxWidth(ref);

  const years = [...new Set(p.lines.flatMap((l) => l.points.map((q) => q[0])))].sort((a, b) => a - b);
  const data = years.map((y) => {
    const row: Record<string, number | null> = { year: y };
    p.lines.forEach((l, i) => {
      const hit = l.points.find((q) => q[0] === y);
      row[`s${i}`] = hit ? hit[1] : null;
    });
    return row;
  });
  const nums = data.flatMap((r) => p.lines.map((_, i) => r[`s${i}`]).filter((v): v is number => v !== null));
  const min = nums.length ? Math.min(...nums) : 0;
  // 全部が0以上なら0から（傾きを誇張しない）。負が含まれるときはその範囲＋0の基準線
  const domain: [number | string, number | string] = min >= 0 ? [0, "auto"] : ["auto", "auto"];
  const yearText = (y: unknown) => p.yearPattern.replace("{y}", String(y));
  const fmt = (v: unknown) => (typeof v === "number" ? `${fmtNum(v, p.decimals)}${p.unit}` : p.noData);
  const width = Math.max(years.length * PITCH + 110, 280, box);

  return (
    <div className="flex flex-col gap-1">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h2>{p.title}</h2>
        <span className="fs-note text-stone-600">{p.unitNote}</span>
      </div>
      <div ref={ref} className={`overflow-x-auto ${SCROLL_REGION_FOCUS}`} {...region}>
        <LineChart accessibilityLayer={false} width={width} height={240} data={data} margin={{ top: 12, right: 24, left: 4, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e4" />
          <XAxis dataKey="year" tick={{ fontSize: 14, fill: "#57534e" }} tickFormatter={yearText} />
          <YAxis width={88} domain={domain} tick={{ fontSize: 14, fill: "#57534e" }} tickFormatter={(v: number) => fmtNum(v, 0)} />
          <Tooltip formatter={fmt} labelFormatter={yearText} />
          {min < 0 && <ReferenceLine y={0} stroke="#57534e" strokeWidth={1} />}
          {p.lines.length > 1 && <Legend />}
          {p.lines.map((l, i) => (
            <Line
              key={l.label}
              type="linear" // 実測点を直線で結ぶ（曲線補間は根拠のない値を描くため使わない）
              dataKey={`s${i}`}
              name={l.label}
              stroke={l.color ?? COLORS[i % COLORS.length]}
              strokeWidth={2}
              connectNulls={false}
              dot={{ r: 2.5 }}
              activeDot={{ r: 4 }}
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </div>
      <SrOnlyDataTable
        caption={p.graphLabel}
        yearHeader={p.yearHeader}
        columns={p.lines.map((l) => l.label)}
        rows={data.map((r) => ({ label: yearText(r.year), cells: p.lines.map((_, i) => fmt(r[`s${i}`])) }))}
      />
    </div>
  );
}
