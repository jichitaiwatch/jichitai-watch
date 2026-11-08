import { formatManUnit } from "@/lib/format-count";
import { t } from "@/lib/i18n";

/**
 * 最新値の事実を小さなタイルで並べるカード（医療・保育所等・学校・園）。推移は「くらしの推移」ページ（trends/kurashi）。
 * 評価語・評価色なし（D-4/D-6/D-18）。各値に「いつ現在か」を添える（年が項目ごとに違うため）。
 * 文言は辞書から引く（サーバー側部品）。単位は辞書 id（suffix）を呼び出し側が渡す。
 */
export interface FactItem {
  /** 辞書 id（tl-…／tt-…） */
  labelId: string;
  value: number;
  /** 単位の辞書 id（tu-…） */
  unitId: string;
  /** 「2023年10月1日」のような時点の表示（呼び出し側が辞書の日付書式で組み立てて渡す） */
  when: string;
}

export function FactGridCard({ items }: { items: FactItem[] }) {
  return (
    <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
      {items.map((it) => (
        <div key={it.labelId} className="rounded-lg bg-[var(--identity-soft)] px-3 py-2">
          <dt className="fs-label text-[var(--muted)]">{t(it.labelId)}</dt>
          <dd className="mt-1 leading-none text-[var(--identity)]">
            <span className="text-[28px] font-extrabold tracking-[-0.02em]">{formatManUnit(it.value)}</span>
            <span className="ml-1 fs-sub font-semibold">{t(it.unitId)}</span>
          </dd>
          <dd className="mt-1 fs-note text-[var(--muted)]">{t("fc-asof").replace("{when}", it.when)}</dd>
        </div>
      ))}
    </dl>
  );
}
