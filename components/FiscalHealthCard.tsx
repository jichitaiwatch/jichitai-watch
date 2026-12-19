import { t } from "@/lib/i18n";

export type FiscalHealthIndicatorKind = "deficit" | "ratio";

/**
 * 1指標（比率）の描画データ。値・原表記トークン・法定基準（早期健全化／財政再生）を持つ。
 * value は格納値（％。null は「赤字なし／該当なし('-')」か「確認できず」）。
 * token は原表記（"-"＝赤字なし/該当なし＝事実／null＝確認できず）。
 * regenThreshold が null の指標（将来負担比率）は財政再生基準が無い（ui-vi §3.1/§3.8）。
 */
export interface FiscalHealthIndicator {
  id: string;
  plainLabel: string;
  formalLabel: string;
  kind: FiscalHealthIndicatorKind;
  value: number | null;
  token: string | null;
  earlyThreshold: number;
  regenThreshold: number | null;
}

const n = (v: number) => v.toLocaleString("ja-JP");
function valueText(x: FiscalHealthIndicator): string {
  if (x.token === "-") return t(x.kind === "deficit" ? "fh-none-deficit" : "fh-none-burden");
  return x.value === null ? t("val-not-confirmed") : `${n(x.value)}%`;
}

/**
 * 財政の健全性（UIプロトタイプの4列）：指標・値・早期健全化基準まで。棒の右端がその指標の早期健全化基準（運営者裁定⑬）。
 * 並びは法定の列挙順。指標の間で棒の長さを比べない。基準以上のときは、その事実を文で書く（赤などの信号の色は使わない。D-4/D-6/D-18）。
 * 「赤字なし」「負担なし」（原表記 "-"）と「確認できず」を分ける（D-25）。
 */
export function FiscalHealthCard({ indicators }: { indicators: FiscalHealthIndicator[] }) {
  return (
    <div className="ui-health">
      {indicators.map((x) => {
        const v = x.token === "-" ? null : x.value;
        const status =
          v !== null && x.regenThreshold !== null && v >= x.regenThreshold ? t("fh-status-regen") : v !== null && v >= x.earlyThreshold ? t("fh-status-early") : null;
        return (
          <div key={x.id}>
            <span>{x.formalLabel}</span>
            <small>{x.plainLabel}</small>
            <b>{valueText(x)}</b>
            <div className="ui-gauge" aria-hidden="true">
              {v !== null && <i style={{ width: `${Math.max(0, Math.min(100, (v / x.earlyThreshold) * 100)).toFixed(1)}%` }} />}
            </div>
            <small>{t("col-early-standard")} {n(x.earlyThreshold)}%</small>
            {status && <small><strong>{status}</strong></small>}
          </div>
        );
      })}
    </div>
  );
}

/** 「＋」の中：棒の見方と、2つの法定基準の表 */
export function FiscalHealthDetails({ indicators }: { indicators: FiscalHealthIndicator[] }) {
  return (
    <>
      <p>{t("fh-read")}</p>
      <table className="ui-table">
        <caption className="sr-only">{t("card-fiscal-soundness")}</caption>
        <thead>
          <tr>
            <th scope="col">{t("col-indicator")}</th>
            <th scope="col">{t("col-value")}</th>
            <th scope="col">{t("col-early-standard")}</th>
            <th scope="col">{t("col-regen-standard")}</th>
          </tr>
        </thead>
        <tbody>
          {indicators.map((x) => (
            <tr key={x.id}>
              <th scope="row">{x.formalLabel}</th>
              <td>{valueText(x)}</td>
              <td>{n(x.earlyThreshold)}%</td>
              <td>{x.regenThreshold !== null ? `${n(x.regenThreshold)}%` : t("val-not-set")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
