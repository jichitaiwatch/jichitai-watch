// components/FieldIcon.tsx — 4分野（まち・行政・議会・くらし）の絵（2026-12-14 UI改修）。
// 原画は UIプロトタイプ（ChatGPT との相談の成果・2026-12-13）の places.js。トップの紹介と市町村の入口で同じ絵を使う。
// 分野を見分けるための絵であって、評価を表すものではない（D-4/D-6）。
// compare＝「まちを並べて見る」（2026-12-19）：同じ大きさの家を3つ横に並べた絵（大小・高低をつけない＝順位に見せない）。サーバーでもクライアントでも使える（状態を持たない）。

export type FieldId = "machi" | "gyosei" | "gikai" | "kurashi" | "compare";

const SHAPES: Record<FieldId, React.ReactNode> = {
  machi: (
    <>
      <path fill="#b1d7ca" d="M36 72V19h26v53" />
      <path d="M43 30h3m6 0h3M43 40h3m6 0h3M43 50h3m6 0h3M62 39h13v33M10 72h74" />
      <path fill="#fffdf5" d="M13 72V48l16-13 16 13v24z" />
      <path fill="#f3af63" d="M8 49l21-18 21 18z" />
      <path d="M24 72V58h10v14" />
      <ellipse fill="#8fc6a3" cx="72" cy="50" rx="10" ry="15" />
      <path d="M72 53v19" />
    </>
  ),
  gyosei: (
    <>
      <path fill="#f3af63" d="M46 8h19l-4 5 4 5H46" />
      <path d="M46 8v18" />
      <path fill="#b1d7ca" d="M10 42l36-19 36 19z" />
      <path d="M16 47h60M16 67h60M10 73h72M21 47v20m6-20v20m16-20v20m6-20v20m16-20v20m6-20v20" />
      <circle cx="46" cy="34" r="3" fill="#fff" />
    </>
  ),
  gikai: (
    <>
      <path fill="#b1d7ca" d="M10 61v-9q0-15 14-15t14 15v9M54 61v-9q0-15 14-15t14 15v9" />
      <circle cx="24" cy="27" r="9" fill="#fffaf1" />
      <circle cx="68" cy="27" r="9" fill="#fffaf1" />
      <path fill="#fffaf1" d="M29 65V53q0-14 17-14t17 14v12" />
      <circle cx="46" cy="33" r="10" fill="#fffaf1" />
      <path fill="#b1d7ca" d="M8 55h76v17H8z" />
      <path fill="#f3af63" d="M28 59h36v16H28z" />
      <path d="M48 55l7-9h4" />
    </>
  ),
  compare: (
    <>
      <path fill="#fffaf1" d="M6 72V44l12-10 12 10v28z" />
      <path fill="#b1d7ca" d="M34 72V44l12-10 12 10v28z" />
      <path fill="#fffaf1" d="M62 72V44l12-10 12 10v28z" />
      <path fill="#f3af63" d="M3 46l15-13 15 13zM31 46l15-13 15 13zM59 46l15-13 15 13z" />
      <path d="M14 72v-9h8v9M42 72v-9h8v9M70 72v-9h8v9M3 72h86" />
    </>
  ),
  kurashi: (
    <>
      <path fill="#b1d7ca" d="M17 39L46 15l29 24v33H17z" />
      <path fill="#fffaf1" d="M8 38L46 7l38 31-5 6-33-27-33 27z" />
      <path fill="#f3af63" d="M46 60C13 39 40 27 46 40 53 27 78 39 46 60Z" />
      <path d="M9 72h74" />
    </>
  ),
};

export function FieldIcon({ id, className = "h-14 w-16" }: { id: FieldId; className?: string }) {
  return (
    <svg
      viewBox="0 0 92 84"
      className={className}
      stroke="#145048"
      strokeWidth="2.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
      aria-hidden="true"
    >
      {SHAPES[id]}
    </svg>
  );
}
