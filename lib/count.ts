// lib/count.ts — 操作の回数を数える受け口（/api/count。worker/index.ts）へ送る（docs/measurement-plan.md §3-2・§3-6）。
//
// 送るのは「操作の種類・ページのパス（? と # より後ろは含まない）・検索の選択なら自治体コード」だけ。日付はサーバーが付ける。
// ブラウザに何も保存しない（Cookie・localStorage・sessionStorage を使わない）。
// 送るかどうかは components/UsageCounter.tsx が決める（入れ切り lib/measure.ts が on のページにだけ置く）。
// 置かれていないページ・開発サーバー（log）では、ここは何も送らない。

export const COUNT_ACTIONS = ["source", "compare", "share", "giketsu", "trend", "search"] as const;
export type CountAction = (typeof COUNT_ACTIONS)[number];
export type CountMode = "send" | "log";

declare global {
  interface Window {
    __jwCountMode?: CountMode;
  }
}

export function isCountAction(v: string | undefined | null): v is CountAction {
  return !!v && (COUNT_ACTIONS as readonly string[]).includes(v);
}

export function setCountMode(mode: CountMode | undefined): void {
  window.__jwCountMode = mode;
}

/** 操作を1回数える。code は検索結果から選んだ自治体のコード（search のときだけ） */
export function count(action: CountAction, code?: string): void {
  if (typeof window === "undefined") return;
  const mode = window.__jwCountMode;
  if (!mode) return;
  const p = window.location.pathname.replace(/\/+$/, "") || "/";
  const body = JSON.stringify(action === "search" && code ? { a: action, p, c: code } : { a: action, p });
  if (mode === "log") {
    console.debug("[count]", body);
    return;
  }
  try {
    // sendBeacon はページを移っても送り切る。文字列の本文は text/plain で送られる
    if (navigator.sendBeacon && navigator.sendBeacon("/api/count", body)) return;
  } catch {
    /* 送れなくても画面の動きは変えない */
  }
  fetch("/api/count", { method: "POST", body, keepalive: true, headers: { "Content-Type": "text/plain;charset=UTF-8" } }).catch(() => {});
}
