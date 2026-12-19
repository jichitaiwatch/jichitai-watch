"use client";

import { useEffect, useState, type RefObject } from "react";

/** グラフを入れる箱の幅。カードの幅いっぱいに描くために使う（はみ出す分だけ横に送る）。はみ出すときは、はじめに右端（最新年）を見せる */
export function useBoxWidth(ref: RefObject<HTMLDivElement | null>, initial = 480): number {
  const [box, setBox] = useState(initial);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setBox(el.clientWidth));
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  useEffect(() => {
    const el = ref.current;
    if (el) el.scrollLeft = el.scrollWidth;
  }, [ref, box]);
  return box;
}
