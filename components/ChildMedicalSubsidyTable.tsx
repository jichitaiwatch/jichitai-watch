import { LOCALE } from "@/lib/locale";
import type { KodomoDistribution } from "@/lib/metrics";
import { t, tf } from "@/lib/i18n";
import { LifeArt } from "@/components/ui/Parts";

export interface ChildMedicalProps {
  ageOutpatient: string;
  ageInpatient: string;
  incomeLimitOutpatient: "有" | "無";
  incomeLimitInpatient: "有" | "無";
  copayOutpatient: "有" | "無";
  copayInpatient: "有" | "無";
  /** 原表の「※」の団体＝18歳年度末以降は学生医療として実施（事実の注記） */
  studentMedical?: boolean;
}

/**
 * 年齢ごとの団体数の一覧の年齢（データの「18歳年度末」「上記以外」）。日本語版はそのまま、英語版は辞書で引く。
 * 知らない形はビルドを止める（訳し漏れを出さない）
 */
export function ageListLabel(label: string): string {
  if (LOCALE === "ja") return label;
  const m = label.match(/^(\d+)歳年度末$/);
  if (m) return tf("p-cm-age-list", { n: m[1] });
  if (label === "上記以外") return t("cm-age-other");
  throw new Error(`[i18n] 子ども医療費の年齢の区分に英語が無い：${label}`);
}

/** 「18歳年度末」を「18 歳の年度末まで」の大きな数字に（英語は Up to age 18） */
function Age({ age }: { age: string }) {
  const m = age.match(/^(\d+)歳年度末$/);
  if (!m) return <p className="ui-value ui-self"><em>{age}</em></p>;
  if (LOCALE === "en") return <p className="ui-value ui-self is-long">{m[1]}<em>{t("cm-age-unit")}</em></p>;
  return <p className="ui-value ui-self">{m[1]}<em>{t("cm-age-unit")}</em></p>;
}

const yn = (v: "有" | "無") => t(v === "有" ? "cm-has" : "cm-hasnt");
/** 通院と入院で同じなら1語、違えば「通院 あり・入院 なし」 */
export const bothLabel = (o: "有" | "無", i: "有" | "無") => (o === i ? yn(o) : `${t("cm-outpatient")} ${yn(o)}${t("ui-list-sep")}${t("cm-inpatient")} ${yn(i)}`);

/** 子ども医療費助成（UIプロトタイプ）：対象年齢を大きく、所得制限と一部自己負担の有無。評価の色は付けない（D-4/D-6/D-18） */
export function ChildMedicalSubsidyTable(p: ChildMedicalProps) {
  const same = p.ageOutpatient === p.ageInpatient;
  return (
    <div className="ui-inside-ill">
      <LifeArt k="hospital" />
      {same ? (
        <>
          <p>{t("cm-both")}</p>
          <Age age={p.ageOutpatient} />
        </>
      ) : (
        <div className="ui-two">
          <div><p>{t("cm-outpatient")}</p><Age age={p.ageOutpatient} /></div>
          <div><p>{t("cm-inpatient")}</p><Age age={p.ageInpatient} /></div>
        </div>
      )}
      <table className="ui-table">
        <caption className="sr-only">{t("card-child-medical")}</caption>
        <tbody>
          <tr><th scope="row">{t("cm-income-limit")}</th><td className="is-main">{bothLabel(p.incomeLimitOutpatient, p.incomeLimitInpatient)}</td></tr>
          <tr><th scope="row">{t("cm-copay")}</th><td className="is-main">{bothLabel(p.copayOutpatient, p.copayInpatient)}</td></tr>
        </tbody>
      </table>
      {p.studentMedical && <p className="ui-note" style={{ marginTop: 10 }}>{t("cm-student-note")}</p>}
    </div>
  );
}

/** 「＋」の中：県内と全国の団体数（事実の件数。順位・評価なし） */
export function ChildMedicalDetails({ distribution: d }: { distribution: KodomoDistribution }) {
  const n = (v: number) => v.toLocaleString("ja-JP");
  const pair = (pref: number, national: number) => tf("p-cm-pair", { pref: n(pref), national: n(national) });
  return (
    <>
      <p>{tf("p-cm-dist", { pref: `${d.prefTotal}`, national: n(d.nationalTotal) })}</p>
      <table className="ui-table">
        <thead>
          <tr>
            <th scope="col">{t("cm-age")}</th>
            <th scope="col">{t("cm-outpatient")}</th>
            <th scope="col">{t("cm-inpatient")}</th>
          </tr>
        </thead>
        <tbody>
          {[...new Set([...d.age.通院, ...d.age.入院].map((a) => a.label))].sort((a, b) => (a === "上記以外" ? 1 : b === "上記以外" ? -1 : parseInt(b) - parseInt(a))).map((label) => {
            const o = d.age.通院.find((a) => a.label === label);
            const i = d.age.入院.find((a) => a.label === label);
            return (
              <tr key={label}>
                <th scope="row">{ageListLabel(label)}</th>
                <td>{o ? pair(o.pref, o.national) : pair(0, 0)}</td>
                <td>{i ? pair(i.pref, i.national) : pair(0, 0)}</td>
              </tr>
            );
          })}
          <tr>
            <th scope="row">{t("cm-income-limit-yes")}</th>
            <td>{pair(d.incomeYes.通院.pref, d.incomeYes.通院.national)}</td>
            <td>{pair(d.incomeYes.入院.pref, d.incomeYes.入院.national)}</td>
          </tr>
          <tr>
            <th scope="row">{t("cm-copay-yes")}</th>
            <td>{pair(d.copayYes.通院.pref, d.copayYes.通院.national)}</td>
            <td>{pair(d.copayYes.入院.pref, d.copayYes.入院.national)}</td>
          </tr>
        </tbody>
      </table>
      <p>{t("cm-unit-line")}</p>
    </>
  );
}
