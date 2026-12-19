import { prefLabel } from "@/lib/place-names";
import { LOCALE } from "@/lib/locale";
import { yenAmount } from "@/lib/format-units";
import type { KaigoAverageBlock } from "@/lib/metrics";
import { toFixedHalfUp } from "@/lib/format-decimal";
import { t, tf } from "@/lib/i18n";
import { LifeArt } from "@/components/ui/Parts";

export interface KaigoAverages {
  national: KaigoAverageBlock | null;
  prefecture: (KaigoAverageBlock & { prefecture: string }) | null;
}

const perMonth = (v: number) => tf("p-yen-month", { amount: yenAmount(v) });
const suffix = (source: "official" | "unweighted_mean") => (source === "official" ? "" : t("kp-simple-avg"));

/**
 * 介護保険料（UIプロトタイプ）：第9期の月額基準額を大きく、前期の額・県内平均・全国平均を表で。
 * 保険者が広域連合のときは、その名前と「同じ基準額」の旨を出す。単純平均はそう書く（出所規律）。評価の色は付けない（D-4/D-6/D-18）。
 */
export function KaigoPremiumSummary({ insurerName, current, previous, growthRate, averages }: { insurerName: string; current: number; previous: number; growthRate: number; averages: KaigoAverages }) {
  const wide = insurerName.includes("広域連合");
  const diff = current - previous;
  const change = diff === 0 ? "±0" : `${diff > 0 ? "+" : "−"}${yenAmount(Math.abs(diff))}${t("u-yen")}`;
  return (
    <div className="ui-inside-ill">
      <LifeArt k="home" />
      <p>{t("kp-lead")}</p>
      <p className="ui-value ui-self">
        {yenAmount(current)}
        <em>{t("u-yen-month")}</em>
      </p>
      <table className="ui-table">
        <caption className="sr-only">{t("card-care-premium")}</caption>
        <tbody>
          {wide && (
            <tr>
              <th scope="row">{t("kp-insurer")}</th>
              {/* 保険者（広域連合）の名前は団体の名前なので、英語版でも訳さず日本語のまま出す（2026-10-24 運営者承認） */}
              <td className="is-main">{LOCALE === "en" ? <span lang="ja">{insurerName}</span> : insurerName}</td>
            </tr>
          )}
          <tr>
            <th scope="row">{t("kp-prev-row")}</th>
            <td><span className="is-main">{perMonth(previous)}</span><small>{tf("p-kp-change", { d: change, pct: `${growthRate > 0 ? "+" : ""}${toFixedHalfUp(growthRate, 2)}%` })}</small></td>
          </tr>
          {averages.prefecture && (
            <tr>
              <th scope="row">{t("ex-row-pref-avg")}{suffix(averages.prefecture.premium_average_source)}</th>
              <td className="is-main">{perMonth(averages.prefecture.premium_9th_yen)}</td>
            </tr>
          )}
          {averages.national && (
            <tr>
              <th scope="row">{t("col-national-avg")}{suffix(averages.national.premium_average_source)}</th>
              <td className="is-main">{perMonth(averages.national.premium_9th_yen)}</td>
            </tr>
          )}
        </tbody>
      </table>
      {wide && <p className="ui-note" style={{ marginTop: 10 }}>{t("kp-shared")}</p>}
    </div>
  );
}

/** 「＋」の中：要介護認定率と、単純平均の説明 */
export function KaigoDetails({ certificationRate, averages: { national, prefecture } }: { certificationRate: number; averages: KaigoAverages }) {
  const unweighted = [national?.premium_average_source, national?.certification_rate_source, prefecture?.premium_average_source, prefecture?.certification_rate_source].includes("unweighted_mean");
  const parts = [
    tf("p-kp-cert", { rate: toFixedHalfUp(certificationRate, 2) }),
    ...(prefecture ? [`${tf("p-kp-cert-pref", { pref: prefLabel(prefecture.prefecture), rate: toFixedHalfUp(prefecture.certification_rate_pct, 2) })}${suffix(prefecture.certification_rate_source)}`] : []),
    ...(national ? [`${tf("p-kp-cert-nat", { rate: toFixedHalfUp(national.certification_rate_pct, 2) })}${suffix(national.certification_rate_source)}`] : []),
  ];
  return (
    <>
      <p className="ui-meta">{parts.map((x) => <span key={x}>{x}</span>)}</p>
      {unweighted && <p>{t("kp-unweighted-note")}</p>}
    </>
  );
}
