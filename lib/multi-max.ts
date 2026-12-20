// lib/multi-max.ts — 「まちを並べて見る」で並べられるまちの数の上限（画面の部品とページの案内文で共通。2026-12-19 運営者了承）。
// "use client" の部品から値を export するとサーバー側では値として読めないため、ここに分けて置く。
export const MULTI_MAX = 20;

// 公開の切り替え（2026-12-20 運営者：公開する。それまでは計測の第2段だけを先に公開し、ここを false にして止めていた）。
// false にすると、本番のビルドでは入口（トップ・県のページ・市町村のページ）とサイトマップに出さない。開発サーバーと試験環境（JICHITAI_STAGING=1）では出す。
// 止めるときは、ここを false にし、publish/allowlist.txt に !app/compare/ を足してページ本体も公開用リポジトリから外す。
export const COMPARE_LIVE = true;

export function compareOn(): boolean {
  const prod = process.env.NODE_ENV === "production" && process.env.JICHITAI_STAGING !== "1";
  return COMPARE_LIVE || !prod;
}
