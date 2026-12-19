import { ymd } from "@/lib/ymd";
import { t, tf } from "@/lib/i18n";
import type { GikaiChoFukuchoPrevious } from "@/lib/metrics";
import { personName } from "@/components/PersonName";
import { personNameLabel } from "@/lib/person-names";
import { dataTextString } from "@/lib/data-text";

interface GikaiChoFukuchoCardProps {
  /** 団体コード（市区町村は6桁、都道府県は2桁の pref_code）。英語版の氏名を引くのに使う */
  areaCode: string;
  chairName: string | null;
  viceChairName: string | null;
  /** 就任日（YYYY-MM-DD）。null＝確認できず。undefined＝この地域は未収集（行を出さない） */
  chairSince?: string | null;
  viceChairSince?: string | null;
  /** 就任日を確認した日（YYYY-MM-DD）。あるときだけ就任日の行と「○年○月○日現在」を出す */
  sinceAsOf?: string;
  /** 改選後の正副議長が未公表の間の、直前の正副議長（任期つき） */
  previous?: GikaiChoFukuchoPrevious;
}

/**
 * 議長・副議長（UIプロトタイプの表）：役職・氏名・就任日。氏名・就任日が無ければ「確認できず」（推定で埋めない＝D-25）。
 * 任期は出さない（任期は議会ごとの申合せで、公式の文言を確認できた団体が少ない）。
 * 改選後の正副議長が未公表の間は、直前の正副議長を就任日・退任日・退任の理由つきで出す（誤認を避ける）。
 */
export function GikaiChoFukuchoCard({ areaCode, chairName, viceChairName, chairSince, viceChairSince, sinceAsOf, previous }: GikaiChoFukuchoCardProps) {
  // [識別子（React の key）, 画面に出す役職名, 氏名, 就任日]
  const rows: [string, string, string | null, string | null | undefined][] = [
    ["議長", t("gov-chair"), chairName, chairSince],
    ["副議長", t("gov-vice-chair"), viceChairName, viceChairSince],
  ];
  return (
    <>
      <table className="ui-table">
        <caption className="sr-only">{t("card-chair-vice")}</caption>
        <tbody>
          {rows.map(([key, role, name, since]) => (
            <tr key={key}>
              <th scope="row">{role}</th>
              <td className="is-main">{name ? personName(areaCode, name, { stack: true }) : t("val-not-confirmed")}</td>
              {sinceAsOf !== undefined && <td className="is-sub">{name ? (since ? tf("p-took-office", { d: ymd(since) }) : `${t("gc-took-office")}${t("val-not-confirmed")}`) : ""}</td>}
            </tr>
          ))}
        </tbody>
      </table>
      {previous && (
        <div className="ui-notice">
          <p><b>{t("gc-previous")}</b></p>
          <p>{tf("p-gc-prev-chair", { name: personNameLabel(areaCode, previous.議長氏名), start: ymd(previous.就任日), end: ymd(previous.退任日), reason: dataTextString("leaving_reason", previous.退任の理由) })}</p>
          <p>{tf("p-gc-prev-vice", { name: personNameLabel(areaCode, previous.副議長氏名), start: ymd(previous.就任日), end: ymd(previous.退任日), reason: dataTextString("leaving_reason", previous.退任の理由) })}</p>
          <p>{tf("p-gc-note", { note: dataTextString("chair_note", previous.注記), date: ymd(previous.基準日) })}</p>
        </div>
      )}
    </>
  );
}

/** 「＋」の中：就任日を確かめた日 */
export function ChairAsOf({ sinceAsOf }: { sinceAsOf?: string }) {
  return sinceAsOf ? <p>{tf("p-gc-asof", { date: ymd(sinceAsOf) })}</p> : null;
}
