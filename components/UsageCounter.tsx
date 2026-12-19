"use client";

// components/UsageCounter.tsx — 操作の回数を拾う（docs/measurement-plan.md §3-2・§3-6）。全ページ共通（app/layout.tsx）。
// 入れ切り（lib/measure.ts）が on のときだけ置かれる。拾うのは次の2つだけで、送るのは lib/count.ts：
//   - data-count を持つリンクを押した（出典リンク＝source、推移を見る＝trend）
//   - data-count を持つ <details> を開いた（議決の詳細＝giketsu）
// 「比べる」の相手の変更・リンクのコピー・検索結果の選択は、その部品が count() を直接呼ぶ。

import { useEffect } from "react";
import { count, isCountAction, setCountMode, type CountMode } from "@/lib/count";

export function UsageCounter({ mode }: { mode: CountMode }) {
  useEffect(() => {
    setCountMode(mode);
    const onClick = (e: MouseEvent) => {
      if (e.type === "auxclick" && e.button !== 1) return; // 中ボタン（新しいタブで開く）だけ
      const el = e.target instanceof Element ? e.target.closest("a[data-count]") : null;
      const a = el?.getAttribute("data-count");
      if (isCountAction(a)) count(a);
    };
    const onToggle = (e: Event) => {
      const d = e.target;
      if (!(d instanceof HTMLDetailsElement) || !d.open) return;
      const a = d.getAttribute("data-count");
      if (isCountAction(a)) count(a);
    };
    document.addEventListener("click", onClick, true);
    document.addEventListener("auxclick", onClick, true);
    // toggle は泡立たないので、捕獲の段で拾う
    document.addEventListener("toggle", onToggle, true);
    return () => {
      document.removeEventListener("click", onClick, true);
      document.removeEventListener("auxclick", onClick, true);
      document.removeEventListener("toggle", onToggle, true);
      setCountMode(undefined);
    };
  }, [mode]);
  return null;
}
