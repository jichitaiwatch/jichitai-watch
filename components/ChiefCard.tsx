import { t, tf } from "@/lib/i18n";
import type { ChiefRow } from "@/lib/metrics";
import { nameLabelNode, personName } from "@/components/PersonName";
import { chiefPartyLabel } from "@/lib/party-labels";
import { dataTextString } from "@/lib/data-text";

/**
 * 首長のカード（UIプロトタイプの横1列）：氏名・党派・当選回数｜投票率｜得票数｜絶対得票率。事実の提示だけ。
 * - 「当選○回」は自治総研の定義の当選回数。期数（○期）とは書かない。任期満了日は推定しない（実在規律）
 * - 無投票は「無投票」と書き、投票率などは出さない。値が無いときは「確認できず」（無投票・0と混同しない。D-25）
 * - 団体間で優劣を比べず、評価色・順位・評価語を付けない（D-4/D-6/D-18）
 */
export function ChiefCard({ row }: { row: ChiefRow }) {
  const pct = (v: number | null) => (v === null ? t("val-not-confirmed") : `${v.toLocaleString("ja-JP")}%`);
  const notes = row._note ? (Array.isArray(row._note) ? row._note : [row._note]) : [];
  const facts: [string, string][] = [
    [t("election-turnout"), pct(row.投票率)],
    [t("ch-votes"), row.得票数 === null ? t("val-not-confirmed") : tf("p-votes", { n: row.得票数.toLocaleString("ja-JP") })],
    [t("ch-absolute-share"), pct(row.絶対得票率)],
  ];
  return (
    <>
      <div className={`ui-mayor${row.無投票.is_mutou ? " is-unopposed" : ""}`}>
        <div>
          <strong>{personName(row.area_code, row.氏名, { stack: true })}</strong>
          <p>
            {row.党派 ? nameLabelNode(chiefPartyLabel(row.党派)) : t("val-not-confirmed")}
            {t("ui-gap")}
            {tf("p-ch-times-elected", { n: `${row.回}` })}
          </p>
        </div>
        {row.無投票.is_mutou ? (
          <div><p>{t("ch-unopposed")}</p></div>
        ) : (
          facts.map(([label, value]) => (
            <div key={label}>
              <small>{label}</small>
              <b>{value}</b>
            </div>
          ))
        )}
      </div>
      {notes.map((line, i) => <p key={i} className="ui-note" style={{ marginTop: 12 }}>{dataTextString("chief_note", line)}</p>)}
    </>
  );
}
