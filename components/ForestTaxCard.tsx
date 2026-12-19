import { yenAmount } from "@/lib/format-units";
import { EnMoneyText } from "@/components/MoneyText";
import { MoneyBig } from "@/components/FinanceOverviewCard";
import { LOCALE } from "@/lib/locale";
import { formatManOku } from "@/lib/format-yen";
import type { ForestTaxUse } from "@/lib/forest-tax";
import { t, tf } from "@/lib/i18n";

interface ForestTaxCardProps {
  /** 受け取った額（譲与額・円） */
  jouyoYen: number;
  /** 使った額（基金積立を除く事業への充当額・円）。無ければ null */
  katsuyoYen: number | null;
  /** 使った額に付ける注記（資料の表記。「譲与税充当額」のときは付けない） */
  katsuyoNote?: string;
  /** 基金への積立額（円）。資料に無ければ null */
  tsumitateYen: number | null;
  /** 主な使途（金額の大きい順・最大3件。基金への積立を含む） */
  uses: ForestTaxUse[];
}

const yenText = (yen: number) =>
  yen === 0 ? tf("p-yen", { amount: yenAmount(0) }) : LOCALE === "en" ? <EnMoneyText thousandYen={Math.floor(yen / 1000)} /> : formatManOku(Math.floor(yen / 1000));

/**
 * 森林環境譲与税（UIプロトタイプ）：使った額を大きく、受け取った額・基金への積立額、主な使い道の表。
 * 公表資料の数字のまま。差引・割合・順位・良し悪しは出さない（D-4/D-6/D-18）。資料に無い額は「資料に記載なし」（D-25）。
 * 基金への積立は「使った額」に含めない（2026-10-17 運営者裁定）。
 */
export function ForestTaxCard({ jouyoYen, katsuyoYen, katsuyoNote, tsumitateYen, uses }: ForestTaxCardProps) {
  return (
    <>
      <p>{t("ft-used")}</p>
      <p className="ui-value">
        {katsuyoYen === null ? <em style={{ margin: 0 }}>{t("ft-not-stated")}</em> : katsuyoYen < 10000 ? yenText(katsuyoYen) : <MoneyBig thousandYen={Math.floor(katsuyoYen / 1000)} />}
      </p>
      {katsuyoNote && <p className="ui-note">{katsuyoNote}</p>}
      <p className="ui-cmp">
        <span>{t("ft-received")}{t("ui-label-sep")}{yenText(jouyoYen)}</span>{" "}
        <span>{t("ft-fund")}{t("ui-label-sep")}{tsumitateYen === null ? t("ft-not-stated") : yenText(tsumitateYen)}</span>
      </p>
      {uses.length > 0 && (
        <table className="ui-table">
          <thead>
            <tr>
              <th scope="col">{t("ft-uses-heading")}</th>
              <th scope="col">{t("col-amount")}</th>
            </tr>
          </thead>
          <tbody>
            {uses.map((u) => (
              <tr key={u.name}>
                {/* 事業名は市町村が付けた名前なので、英語版でも訳さず日本語のまま出す（2026-10-24 運営者承認） */}
                <th scope="row">{LOCALE === "en" ? <span lang="ja">{u.name}</span> : u.name}</th>
                <td className="is-main">{yenText(u.yen)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

/** 「＋」の中：正確な金額 */
export function ForestTaxDetails({ jouyoYen, katsuyoYen, tsumitateYen }: Pick<ForestTaxCardProps, "jouyoYen" | "katsuyoYen" | "tsumitateYen">) {
  const rows: [string, number | null][] = [["ft-received", jouyoYen], ["ft-used", katsuyoYen], ["ft-fund", tsumitateYen]];
  return (
    <>
      <p className="ui-meta">
        {rows.flatMap(([id, v]) => (v === null ? [] : [<span key={id}>{tf("p-ft-exact", { heading: t(id), amount: v.toLocaleString("ja-JP") })}</span>]))}
      </p>
      <p>{t("ft-note")}</p>
    </>
  );
}
