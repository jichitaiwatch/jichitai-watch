import { type CSSProperties, type ReactNode } from "react";

// components/ui/Parts.tsx — 図と線画の共通部品（2026-12-15 運営者指示「UIプロトタイプが正」）。
// 形・寸法・線の太さは、UIプロトタイプ（20261214 の prototypes/UI-records の app.js・atlas.js・records.js）から写した。
// 見た目のクラスは app/ui.css。文言は持たない（呼び出し側が辞書から引いて渡す）。サーバー側でもブラウザ側でも使える。
// 色はどれも識別の色（この団体・比べる相手・費目・産業）で、良し悪しの色ではない（D-4/D-6/D-18）。

export function Arrow() {
  return (
    <svg className="ui-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
      <path d="M2 12h19m-8-8 8 8-8 8" />
    </svg>
  );
}
export function Chev() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
      <path d="M5 3l5 5-5 5" />
    </svg>
  );
}
export function SearchIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2" fill="none" aria-hidden="true">
      <circle cx="10" cy="10" r="7" />
      <path d="M15 15l7 7" />
    </svg>
  );
}

const STROKES = {
  calendar: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M7 3v5m10-5v5M3 11h18M8 15h2m4 0h2M8 18h2" /></>,
  papers: <path d="M6 3h9l4 4v14H6zM14 3v5h5M9 12h7m-7 4h6" />,
  people: <><circle cx="9" cy="8" r="4" /><path d="M2 21v-2q0-5 7-5t7 5v2M16 5a3 3 0 0 1 0 6m2 4q4 1 4 6" /></>,
  store: <path d="M4 11v10h16V11M2 10l3-7h14l3 7q-2 5-5 0-2 5-5 0-3 5-5 0-3 5-5 0ZM9 21v-6h6v6" />,
  cross: <path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z" />,
  school: <path d="M2 10l10-6 10 6-10 6zM6 13v5q6 4 12 0v-5M22 10v8" />,
  bridge: <path d="M2 8v12M22 8v12M2 9q10 9 20 0M1 17h22M8 14v3m8-3v3" />,
  home: <path d="M2 11l10-9 10 9M5 9v12h14V9M10 20v-6h4v6" />,
  tool: <path d="M3 8l6-6 7 4-4 4 9 9-2 2-9-9-4 4-4-4 5-5z" />,
  baby: <><circle cx="12" cy="13" r="8.5" /><path d="M12 4.5q3.5-.5 2.5-3M9 12v.8m6-.8v.8M8.8 16q3.2 2.6 6.4 0" /></>,
  down: <path d="M5 9l7 7 7-7" />,
  book: <path d="M2 4q5-2 10 1 5-3 10-1v15q-5-2-10 1-5-3-10-1zM12 5v15" />,
} as const;
export type MarkId = keyof typeof STROKES;
export function Mark({ k, className = "ui-mark" }: { k: MarkId; className?: string }) {
  return (
    <svg className={className} aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round">
      {STROKES[k]}
    </svg>
  );
}

const FIGURES = [
  "M23 36V17m0 9c-7-1-11-5-12-11 7 0 11 4 12 11Zm1-5c1-7 5-11 13-12-1 8-5 12-13 12ZM8 37c5-6 27-6 32 0H8Z",
  "M6 37V18l11 6v-7l11 7v-9h12v22H6Zm26-26h5V4h-5v7ZM11 29h5v4h-5v-4Zm9 0h5v4h-5v-4Zm9 0h5v4h-5v-4Z",
  "M5 37V18h13v19H5Zm15 0V8h13v29H20Zm15 0V15h9v22h-9ZM9 22h3v3H9v-3Zm0 7h3v3H9v-3Zm15-16h4v4h-4v-4Zm0 7h4v4h-4v-4Zm0 7h4v4h-4v-4Zm14-8h3v3h-3v-3Zm0 6h3v3h-3v-3Z",
];
/** 産業の絵：0＝第1次（苗）、1＝第2次（工場）、2＝第3次（街） */
export function Sector({ i }: { i: 0 | 1 | 2 }) {
  return (
    <svg className="ui-sector" aria-hidden="true" viewBox="0 0 48 40">
      <path fill="currentColor" fillRule="evenodd" d={FIGURES[i]} />
    </svg>
  );
}

/** 議事堂の絵（議案と議決結果のページ） */
export function Hall() {
  return (
    <svg className="ui-hall" viewBox="0 0 180 110" aria-hidden="true" stroke="#245c52" strokeWidth="2.7" fill="#fcfcf2" strokeLinejoin="round" strokeLinecap="round">
      <circle cx="134" cy="22" r="12" fill="#edb85d" stroke="none" />
      <path d="M9 95h162M32 95V48h114v47" fill="#deeadf" />
      <path d="M23 48L89 15l66 33z" fill="#a8cec0" />
      <path d="M40 57h98M40 84h98M48 58v26m10-26v26m20-26v26m20-26v26m20-26v26m10-26v26M31 90h114" />
      <circle cx="89" cy="35" r="6" />
      <path d="M89 32v4h3" strokeWidth="1.5" />
      <ellipse cx="21" cy="69" rx="10" ry="16" fill="#8fc8ad" />
      <ellipse cx="157" cy="69" rx="10" ry="16" fill="#8fc8ad" />
      <path d="M21 73v22m136-22v22" />
    </svg>
  );
}

/** くらしの絵：hospital＝子ども医療費、home＝介護保険料 */
export function LifeArt({ k }: { k: "hospital" | "home" }) {
  return (
    <svg className="ui-art" viewBox="0 0 120 100" stroke="#1a5047" strokeWidth="2.5" fill="none" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {k === "hospital" ? (
        <>
          <path d="M13 88V34h34V15h35v73" fill="#a4d5c5" />
          <path d="M59 27h10v11h10v10H69v11H59V48H49V38h10z" fill="#fffdf2" />
          <path d="M23 45h13m-13 10h13m-13 10h13M51 88V70h18v18" />
          <circle cx="99" cy="60" r="13" fill="#e9ad56" />
          <path d="M99 88V62M5 88h108" />
        </>
      ) : (
        <>
          <path d="M21 88V32h50v56M70 50h24v38" fill="#b9d5e6" />
          <path d="M8 32l38-22 37 22z" fill="#edb867" />
          <path d="M34 44h8m9 0h8m-25 12h8m9 0h8M39 88V69h14v19M8 88h99" />
          <circle cx="88" cy="62" r="23" fill="#fffaf0" />
          <path d="M79 51l9 12 9-12m-18 12h18m-18 7h18m-9-7v13" />
        </>
      )}
    </svg>
  );
}

/**
 * 費目の色（2026-12-16 運営者指示「支出の棒の色を歳入・歳出の色と合わせる」）。円・棒・推移で、同じ費目は必ず同じ色にする。
 * 以前の費目色を淡くしたもの。費目を見分けるための色で、良し悪しの色ではない（D-4/D-6/D-18）。
 */
export const EXP_COLORS: Record<string, string> = {
  民生費: "#7fb069", 教育費: "#e3a45c", 土木費: "#68a3c9", 普通建設事業費: "#978bc9",
  総務費: "#58ab9f", 衛生費: "#d99391", 公債費: "#b09a80", 商工費: "#cdbf5e", 農林水産業費: "#a6b556", 消防費: "#cc8468",
  警察費: "#7d90b8", 議会費: "#9aa9c0", 災害復旧費: "#8ba3a8", 労働費: "#c3a6cc", 諸支出金: "#a8a8a0",
};

export const PALETTE = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)"];

/** 円グラフ。parts＝割合（合計100）。hot＝太く描く番号 */
export function Donut({ parts, colors = PALETTE, small, big, hot }: { parts: number[]; colors?: string[]; small: ReactNode; big: ReactNode; hot?: number }) {
  const arcs = parts.map((v, i) => ({ v, start: parts.slice(0, i).reduce((a, b) => a + b, 0) }));
  return (
    <div className="ui-ring">
      <svg viewBox="0 0 160 160" aria-hidden="true">
        {arcs.map(({ v, start }, i) => (
          <circle
            key={i}
            cx="80"
            cy="80"
            r="66"
            pathLength={100}
            fill="none"
            stroke={colors[i]}
            strokeWidth={i === hot ? 27 : 23}
            strokeDasharray={`${Math.max(0, v - 0.48).toFixed(2)} 100`}
            strokeDashoffset={(-start).toFixed(2)}
            transform="rotate(-90 80 80)"
          />
        ))}
      </svg>
      <div>
        <small>{small}</small>
        <b>{big}</b>
      </div>
    </div>
  );
}

export interface BarRow {
  key: string;
  label: ReactNode;
  value: number;
  text: string;
  /** peer＝比べる相手（青）、avg＝平均（灰色の斜線）、無し＝この団体（緑） */
  kind?: "peer" | "avg";
}
/** 横棒（名前・棒・値）。長さは max（無ければ並んだ値の最大）を100%にする */
export function Bars({ rows, max, ink }: { rows: BarRow[]; max?: number; /** この団体の棒の色（費目の色）。比べる相手は同じ色の淡いもの */ ink?: string }) {
  const top = max ?? (Math.max(...rows.map((r) => r.value)) || 1);
  return (
    <div className="ui-bars" style={ink ? ({ "--bar": ink, "--bar-peer": `color-mix(in srgb, ${ink} 48%, #fff)` } as CSSProperties) : undefined}>
      {rows.map((r) => (
        <div key={r.key} className={r.kind === "peer" ? "is-peer" : r.kind === "avg" ? "is-avg" : undefined}>
          <span>{r.label}</span>
          <div className="ui-track" aria-hidden="true"><i style={{ width: `${Math.max(0, Math.min(100, (r.value / top) * 100)).toFixed(1)}%` }} /></div>
          <b>{r.text}</b>
        </div>
      ))}
    </div>
  );
}

/** 「39万7,364」「1,999億5,316万円」の単位の字（兆・億・万・円）を小さく組む。英語の金額はそのまま */
export function ManText({ text }: { text: string }) {
  return (
    <>
      {text.split(/([兆億万円]+)/).filter(Boolean).map((s, i) => (/^[兆億万円]/.test(s) ? <span key={i} className="ui-man">{s}</span> : s))}
    </>
  );
}

const NICE = [1, 2, 4, 5, 10];
/** 縦軸：3つの間隔に収まる、切りのよい刻み（下端は0とは限らない。目盛りに数字を出す） */
function niceScale(min: number, max: number): { low: number; step: number } {
  if (max <= min) return { low: Math.max(0, min - 1), step: 1 };
  for (let p = Math.pow(10, Math.floor(Math.log10((max - min) / 3)) - 1); ; p *= 10) {
    for (const n of NICE) {
      const step = Math.max(1, n * p);
      const low = Math.floor(min / step) * step;
      if (low + 3 * step >= max) return { low, step };
    }
  }
}
/** 推移の折れ線（目盛り4本・年の目盛り・両端と中ほどの値）。実測点を直線で結ぶ */
export function TrendPlot({ points, ink, label, titles }: { points: { year: string; value: number }[]; ink: string; label: string; titles?: string[] }) {
  if (points.length < 2) return null;
  const fmt = (v: number) => v.toLocaleString("en-US");
  const vals = points.map((p) => p.value);
  const { low, step } = niceScale(Math.min(...vals), Math.max(...vals));
  const ticks = [0, 1, 2, 3].map((i) => low + i * step);
  const left = Math.max(67, fmt(ticks[3]).length * 8.2 + 10);
  const right = 439;
  const n = points.length;
  const x = (k: number) => left + (k * (right - left)) / (n - 1);
  const y = (v: number) => 152 - (114 * (v - low)) / (3 * step);
  const line = points.map((p, k) => `${x(k).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
  const marked = new Set([0, Math.floor((n - 1) / 2), n - 1]);
  // 値の文字が線に重ならないよう、文字の幅の中で線が上がる分だけ上へずらす
  const lift = (k: number) => {
    const at = (j: number) => (j < 0 || j >= n ? 0 : y(vals[k]) - y(vals[j]));
    const half = k === 0 ? 1 : 30 / (x(1) - x(0));
    return 14 + Math.max(0, at(k + 1) * half, k === 0 ? 0 : at(k - 1) * half);
  };
  return (
    <svg className="ui-plot" role="img" aria-label={label} viewBox="0 0 490 192">
      {ticks.map((v) => (
        <g key={v}>
          <path stroke="#d8ded5" strokeDasharray="3 3" d={`M${left - 2} ${y(v).toFixed(1)}H450`} />
          <text x={left - 11} textAnchor="end" y={(y(v) + 5).toFixed(1)}>{fmt(v)}</text>
        </g>
      ))}
      <polygon points={`${left},152 ${line} ${right},152`} fill={ink} opacity=".08" />
      <polyline points={line} fill="none" stroke={ink} strokeWidth="3.5" />
      {points.map((p, k) => (
        <g key={p.year}>
          <circle cx={x(k).toFixed(1)} cy={y(p.value).toFixed(1)} r={k === n - 1 ? 6 : 4.5} stroke={ink} strokeWidth="2.5" fill={k === n - 1 ? ink : "#fff"}>
            {titles && <title>{titles[k]}</title>}
          </circle>
          <text textAnchor="middle" x={x(k).toFixed(1)} y="177">{p.year}</text>
          {marked.has(k) && (
            <text className="ui-pt" textAnchor="middle" x={(x(k) + (k === 0 ? 37 : 0)).toFixed(1)} y={Math.max(13, y(p.value) - lift(k)).toFixed(1)} style={{ fill: ink } as CSSProperties}>{fmt(p.value)}</text>
          )}
        </g>
      ))}
    </svg>
  );
}
