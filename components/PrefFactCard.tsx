import { formatManUnit } from "@/lib/format-count";
import { t, tf } from "@/lib/i18n";

/**
 * 都道府県版くらし（看護・消防と救急・警察と安全）の最新値タイル。実数＋（あれば）人口10万人あたり・全国値・順位。
 * 評価語・評価色なし（D-4/D-6/D-18）。順位は単一指標の実測値の並びのみ（D-6 2026-09-30改訂）。
 */
export interface PrefFactItem {
  labelId: string;
  value: number;
  unitId: string;
  /** 「2023年」のような時点の表示 */
  when: string;
  per100k?: { value: number; national: number | null; rank: number | null; total: number };
}

const fmt = (v: number) => v.toLocaleString("ja-JP", { maximumFractionDigits: 2 });

export function PrefFactCard({ items }: { items: PrefFactItem[] }) {
  return (
    <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
      {items.map((it) => (
        <div key={it.labelId} className="rounded-lg bg-[var(--identity-soft)] px-3 py-2">
          <dt className="fs-label text-[var(--muted)]">{t(it.labelId)}</dt>
          <dd className="mt-1 leading-none text-[var(--identity)]">
            <span className="text-[28px] font-extrabold tracking-[-0.02em]">{formatManUnit(it.value)}</span>
            <span className="ml-1 fs-sub font-semibold">{t(it.unitId)}</span>
          </dd>
          <dd className="mt-1 fs-note text-[var(--muted)]">{tf("fc-asof", { when: it.when })}</dd>
          {it.per100k && (
            <dd className="mt-1 fs-sub text-[var(--body)]">
              <span className="font-semibold">{tf("pf-per100k", { n: fmt(it.per100k.value) })}</span>
              {it.per100k.national !== null && <span className="ml-2 text-[var(--muted)]">{tf("pf-national", { n: fmt(it.per100k.national) })}</span>}
              {it.per100k.rank !== null && (
                <span className="ml-2 text-[var(--muted)]">{tf("p-rank-national-pref", { rank: String(it.per100k.rank), total: String(it.per100k.total) })}</span>
              )}
            </dd>
          )}
        </div>
      ))}
    </dl>
  );
}
