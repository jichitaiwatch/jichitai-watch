// lib/site-updates.ts — サイトの公開日と更新履歴（2026-12-17 運営者承認）。
//
// - トップ画面の最下段に「公開日」「最終更新日」を出し、「データについて」の更新履歴へリンクする。
// - 更新履歴には、地域やページを増やした・大きく変えたときだけ1行足す。誤りの訂正はここに書かず、app/corrections の訂正履歴に書く。
// - 日付は本番サイトに出た日。文言は用語辞書（up-*）。新しい行は配列の先頭に足す。
import { PREFECTURES } from "@/lib/prefectures";

/** 誰でも見られるようになった日（launch-backlog.md H-1。2026-10-15 運営者裁定） */
export const PUBLISHED_ON = "2026-10-14";

/** 愛知県・三重県を加えた日（2026-12-17 運営者が 12月19日公開と決めた。公開日を動かすときはここも直す）。null なら公開の切り替え（publish/add_tokai.py --write）が実行した日を入れる */
const TOKAI_PUBLISHED_ON: string | null = "2026-12-19";

const tokaiDate =
  TOKAI_PUBLISHED_ON ??
  (PREFECTURES.length > 1 ? new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10) : null);

export const SITE_UPDATES: { date: string; textId: string }[] = [
  { date: "2026-12-20", textId: "up-compare" },
  ...(tokaiDate ? [{ date: tokaiDate, textId: "up-tokai" }] : []),
  { date: "2026-11-29", textId: "up-giketsu" },
  { date: "2026-11-08", textId: "up-trends" },
  { date: "2026-10-24", textId: "up-english" },
  { date: PUBLISHED_ON, textId: "up-first" },
];

export const LAST_UPDATED_ON = SITE_UPDATES[0].date;
