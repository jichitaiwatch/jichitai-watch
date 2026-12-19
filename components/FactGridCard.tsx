import { formatManUnit } from "@/lib/format-count";
import { t, tf } from "@/lib/i18n";

/**
 * 最新値の事実を罫線だけの表で並べるカード（医療・保育所等・学校・園。UIプロトタイプ）。推移は「くらしの推移」ページ（trends/kurashi）。
 * 評価語・評価色なし（D-4/D-6/D-18）。時点が項目ごとに違うときは、行ごとに時点を添える。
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

const amount = (x: FactItem) => `${formatManUnit(x.value)}${t(x.unitId)}`;

export function FactGridCard({ items, caption }: { items: FactItem[]; caption: string }) {
  return (
    <table className="ui-table">
      <caption className="sr-only">{caption}</caption>
      <tbody>
        {items.map((x) => (
          <tr key={x.labelId}>
            <th scope="row">{t(x.labelId)}</th>
            <td className="is-main">{amount(x)}</td>
            <td className="is-sub">{tf("fc-asof", { when: x.when })}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const SCHOOLS = [
  ["tl-kinder", "tl-kinder-children"],
  ["tl-elem", "tl-elem-pupils"],
  ["tl-junior", "tl-junior-pupils"],
];
/** 学校・園：施設の数と、園児・児童・生徒の数を1行に（UIプロトタイプ）。片方だけの値はもう片方を「—」にせず空ける */
export function SchoolTable({ items, caption }: { items: FactItem[]; caption: string }) {
  const at = (id: string) => items.find((x) => x.labelId === id);
  const whens = new Set(items.map((x) => x.when));
  return (
    <>
      <table className="ui-table">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            <th scope="col">{t("sc-kind")}</th>
            <th scope="col">{t("sc-sites")}</th>
            <th scope="col">{t("sc-children")}</th>
          </tr>
        </thead>
        <tbody>
          {SCHOOLS.map(([a, b]) => {
            const x = at(a);
            const y = at(b);
            if (!x && !y) return null;
            const cell = (v: FactItem | undefined) => v && <>{amount(v)}{whens.size > 1 && <small>{tf("fc-asof", { when: v.when })}</small>}</>;
            return (
              <tr key={a}>
                <th scope="row">{t(a)}</th>
                <td className="is-main">{cell(x)}</td>
                <td className="is-main">{cell(y)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </>
  );
}
/** 全項目の時点が同じなら、その時点（見出しの右に出す）。違えば undefined */
export function commonWhen(items: FactItem[]): string | undefined {
  const w = new Set(items.map((x) => x.when));
  return w.size === 1 ? tf("fc-asof", { when: [...w][0] }) : undefined;
}
