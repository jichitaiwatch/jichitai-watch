// lib/measure.ts — 計測の第2段（操作の回数・投稿のリンク・任意アンケート）の入れ切り（docs/measurement-plan.md §3-6）。
//
// MEASUREMENT_LIVE が false の間、本番用のビルドには何も出ない（数える部品・アンケートの枠・/about の回B の文面）。
// 開発サーバーと試験環境（JICHITAI_STAGING=1）では常に出す（確かめるため）。
// 公開の手順（同 §6 の5）：MEASUREMENT_LIVE を true にし、TURNSTILE_SITEKEY を入れ、wrangler.jsonc に Worker と D1 を足し、
// MEASUREMENT_START を公開日にする。/about の回B（線6）と計測の開始は同じ公開で出す。
// サーバー側の部品からだけ使う（process.env.JICHITAI_STAGING はブラウザでは読めない）。

export const MEASUREMENT_LIVE = true; // 2026-12-20 公開（運営者の指示。本番の Worker に TURNSTILE_SECRET を入れたことを確かめてから on）

/** 計測の第2段を始めた日（/about の「適用の開始」に出す。公開の日に書き換える） */
export const MEASUREMENT_START = "2026-12-20";

/** Turnstile の本番のサイトキー（公開値。秘密ではない）。公式アカウントのウィジェット「jichitai-watch survey」（ホスト名 jichitaiwatch.jp・管理モード・事前クリアランスなし。2026-12-20 作成） */
export const TURNSTILE_SITEKEY = "0x4AAAAAAG3q9Lf3DchAlMt9";

/** Cloudflare が公開している試験用のサイトキー（必ず通る）。開発サーバーと試験環境で使う */
export const TURNSTILE_TEST_SITEKEY = "1x00000000000000000000AA";

const isProdBuild = () => process.env.NODE_ENV === "production" && process.env.JICHITAI_STAGING !== "1";

/** このビルドで計測の第2段（部品・アンケート・/about の回B）を出すか */
export function measurementOn(): boolean {
  return MEASUREMENT_LIVE || !isProdBuild();
}

/** 送るか、コンソールに出すだけか（開発サーバーには受け口が無い） */
export function countMode(): "send" | "log" {
  return process.env.NODE_ENV === "production" ? "send" : "log";
}

/** アンケートの枠に使うサイトキー。空なら枠を出さない */
export function surveySitekey(): string {
  return isProdBuild() ? TURNSTILE_SITEKEY : TURNSTILE_TEST_SITEKEY;
}
