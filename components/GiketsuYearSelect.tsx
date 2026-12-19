"use client";
// 議案と議決結果の年ごとのページ：見出しの横の「年を選ぶ」（2026-12-14 UI改修・試作の形）。選ぶとその年のページへ移る。
// 行き先は next/navigation の router で（英語版の /en も付く）。先読みはしない（SiteLink と同じ理由＝D-26）。
import { useRouter } from "next/navigation";

export function GiketsuYearSelect({ years, current, base, label, yearLabels }: { years: number[]; current: number; base: string; label: string; yearLabels: string[] }) {
  const router = useRouter();
  return (
    <label>
      <span className="sr-only">{label}</span>
      <select
        value={String(current)}
        onChange={(e) => router.push(`${base}/${e.target.value}`)}
        className="ui-select"
      >
        {years.map((y, i) => <option key={y} value={String(y)}>{yearLabels[i]}</option>)}
      </select>
    </label>
  );
}
