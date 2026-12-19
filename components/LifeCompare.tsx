"use client";

import { Bars, type BarRow } from "@/components/ui/Parts";
import { COL_KAIGO, COL_KODOMO, fillTpl, rowName, useCompare, type ComparePickMsgs, type ComparePref } from "@/components/ComparePicker";
import { yenAmount } from "@/lib/format-units";

// components/LifeCompare.tsx — 「助成の対象年齢と介護保険料」（UIプロトタイプ）。比べる相手の選択欄は1つで、
// 左に子ども医療費助成の表、右に介護保険料の棒を並べる。事実の記載だけ（評価の色は付けない。D-4/D-6/D-18）。

export interface LifeCompareMsgs extends ComparePickMsgs {
  kodomo: string;
  kaigo: string;
  gov: string;
  outpatient: string;
  inpatient: string;
  incomeLimit: string;
  copay: string;
  yes: string;
  no: string;
  /** 「{n}歳年度末」（英語版は Up to age {n}） */
  ageTpl: string;
  yen: string;
  periodDiffers: string;
  liveSummary: string;
  noValue: string;
}

/** [対象年齢 通院・入院, 所得制限 通院・入院, 一部自己負担 通院・入院] */
type Kodomo = (string | null)[];

export function LifeCompare({ selfLabel, selfCode, prefs, kodomo, kaigo, averages, kodomoPeriod, kaigoPeriod, msgs }: {
  selfLabel: string;
  selfCode: string;
  prefs: ComparePref[];
  kodomo: Kodomo | null;
  kaigo: number | null;
  averages: { key: string; label: string; value: number }[];
  kodomoPeriod: string;
  kaigoPeriod: string;
  msgs: LifeCompareMsgs;
}) {
  const { picker, target, file, selfFile } = useCompare({ selfCode, selfLabel, prefs, msgs });
  const age = (v: string | null | undefined) => {
    const m = v?.match(/^(\d+)歳年度末$/);
    return m ? fillTpl(msgs.ageTpl, { n: m[1] }) : (v ?? "-");
  };
  const word = (v: string | null | undefined) => (v === "有" ? msgs.yes : v === "無" ? msgs.no : "-");
  // 通院と入院で違うときだけ「通院 あり／入院 なし」と分けて書く
  const pair = (a: string | null | undefined, b: string | null | undefined) => (a === b ? word(a) : `${msgs.outpatient} ${word(a)} ${msgs.inpatient} ${word(b)}`);
  const peerKodomo = target ? (target[COL_KODOMO] as Kodomo | null) : null;
  const peerKaigo = target ? (target[COL_KAIGO] as number | null) : null;
  const rows: { name: string; k: Kodomo | null }[] = [{ name: selfLabel, k: kodomo }, ...(target ? [{ name: rowName(target), k: peerKodomo }] : [])];
  const yen = (v: number) => fillTpl(msgs.yen, { amount: yenAmount(v) });
  const bars: BarRow[] = [
    ...(kaigo !== null ? [{ key: "self", label: selfLabel, value: kaigo, text: yen(kaigo) }] : []),
    ...(target ? [{ key: "peer", label: rowName(target), value: peerKaigo ?? 0, text: peerKaigo === null ? msgs.noValue : yen(peerKaigo), kind: "peer" as const }] : []),
    ...averages.map((a) => ({ key: a.key, label: a.label, value: a.value, text: yen(a.value), kind: "avg" as const })),
  ];
  const differs = (k: "kodomoPeriod" | "kaigoPeriod") => Boolean(target && file?.[k] && selfFile?.[k] && file[k] !== selfFile[k]);
  return (
    <>
      {picker}
      <div className="ui-pickbody ui-pair">
        <div>
          <h4>{msgs.kodomo}</h4>
          <span className="ui-small">{kodomoPeriod}</span>
          <table className="ui-table ui-table-cmp">
            <thead>
              <tr>
                <th scope="col">{msgs.gov}</th>
                <th scope="col">{msgs.outpatient}</th>
                <th scope="col">{msgs.inpatient}</th>
                <th scope="col">{msgs.incomeLimit}</th>
                <th scope="col">{msgs.copay}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.name}>
                  <th scope="row">{r.name}</th>
                  {r.k ? (
                    <>
                      <td>{age(r.k[0])}</td>
                      <td>{age(r.k[1])}</td>
                      <td>{pair(r.k[2], r.k[3])}</td>
                      <td>{pair(r.k[4], r.k[5])}</td>
                    </>
                  ) : (
                    <td colSpan={4}>{msgs.noValue}</td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          {differs("kodomoPeriod") && <p className="ui-note">{fillTpl(msgs.periodDiffers, { year: file?.kodomoPeriod ?? "" })}</p>}
        </div>
        <div>
          <h4>{msgs.kaigo}</h4>
          <span className="ui-small">{kaigoPeriod}</span>
          <Bars rows={bars} />
          {differs("kaigoPeriod") && <p className="ui-note">{fillTpl(msgs.periodDiffers, { year: file?.kaigoPeriod ?? "" })}</p>}
        </div>
      </div>
      <p className="sr-only" aria-live="polite">
        {target ? fillTpl(msgs.liveSummary, { name: rowName(target), values: `${msgs.kodomo} ${peerKodomo ? `${msgs.outpatient} ${age(peerKodomo[0])} ${msgs.inpatient} ${age(peerKodomo[1])}` : msgs.noValue}、${msgs.kaigo} ${peerKaigo === null ? msgs.noValue : yen(peerKaigo)}` }) : ""}
      </p>
    </>
  );
}
