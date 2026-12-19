// lib/multi-max.ts — 「まちを並べて見る」で並べられるまちの数の上限（画面の部品とページの案内文で共通。2026-12-19 運営者了承）。
// "use client" の部品から値を export するとサーバー側では値として読めないため、ここに分けて置く。
export const MULTI_MAX = 20;

// 公開の切り替え（2026-12-20 運営者：計測の第2段だけを先に公開し、「まちを並べて見る」はまだ公開しない）。
// false の間、本番のビルドでは入口（トップ・県のページ・市町村のページ）とサイトマップに出さない。開発サーバーと試験環境（JICHITAI_STAGING=1）では出す。
// ページ本体 app/compare/ は publish/allowlist.txt で公開用リポジトリから外してある。公開するときは、ここを true にし、許可リストの除外を外す。
export const COMPARE_LIVE = false;

export function compareOn(): boolean {
  const prod = process.env.NODE_ENV === "production" && process.env.JICHITAI_STAGING !== "1";
  return COMPARE_LIVE || !prod;
}
