import { formatManUnit } from "@/lib/format-count";
import { t, tf } from "@/lib/i18n";

/**
 * 都道府県版くらし（看護・消防と救急・警察と安全）の最新値。実数＋（あれば）人口10万人あたり・全国値・順位。罫線だけの表（UIプロトタイプ）。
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

export function PrefFactCard({ items, caption }: { items: PrefFactItem[]; caption: string }) {
  return (
    <table className="ui-table">
      <caption className="sr-only">{caption}</caption>
      <tbody>
        {items.map((x) => (
          <tr key={x.labelId}>
            <th scope="row">
              {t(x.labelId)}
              <small>{tf("fc-asof", { when: x.when })}</small>
            </th>
            <td>
              <span className="is-main">{formatManUnit(x.value)}{t(x.unitId)}</span>
              {x.per100k && (
                <small>
                  <span>{tf("pf-per100k", { n: fmt(x.per100k.value) })}</span>{" "}
                  {x.per100k.national !== null && <span>{tf("pf-national", { n: fmt(x.per100k.national) })}</span>}{" "}
                  {x.per100k.rank !== null && <span>{tf("p-rank-national-pref", { rank: String(x.per100k.rank), total: String(x.per100k.total) })}</span>}
                </small>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
