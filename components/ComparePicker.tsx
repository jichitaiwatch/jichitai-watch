"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { LOCALE } from "@/lib/locale";
import { count } from "@/lib/count";

// components/ComparePicker.tsx — 「{団体}と比べる」の選択欄。比べるカードで共通に使う部品。
// 2026-12-15 運営者指示：都道府県と市町村の2つの欄を最初から並べて出す。名前での絞り込みはやめた。
// ・市町村のページ：都道府県の欄は自分の県を入れておき、市町村の欄は選ばれていない（比べる相手の初期値は置かない＝運営者裁定④。D-4/D-6）
// ・県のページ（mode="pref"）：県は県とだけ比べる。都道府県の欄1つ
// ・値は選んだ県のファイル（public/compare/{県コード}.json。scripts/compare/gen-compare.mjs）だけを読む。同じページのカードどうしで読み直さない
// ・カードごとに独立して選ぶ（あるカードで選んだ相手を、ほかのカードに持ち込まない）

/** 1団体の行（gen-compare.mjs の v3）：[コード, 名前, 英語名, 支出4費目…, 介護保険料, 子ども医療費6項目, 高齢化率, 単身世帯割合] */
export type CompareRow = [string, string, string, number | null, number | null, number | null, number | null, number | null, (string | null)[] | null, number | null, number | null];
export type CompareFile = {
  v: number;
  year: string | null;
  kaigoPeriod: string | null;
  kodomoPeriod: string | null;
  keys: string[];
  munis: CompareRow[];
  areas: { ja: string; en: string; codes: string[] }[] | null;
};
export const COL_EXP = 3;
export const COL_KAIGO = 7;
export const COL_KODOMO = 8;
export const COL_AGING = 9;
export const COL_SINGLE = 10;

export interface ComparePref {
  code: string;
  name: string;
  heading: string;
}
export interface ComparePickMsgs {
  compareWith: string; // 「{self}と比べる」
  choosePref: string;
  chooseMuni: string;
  loading: string;
  failed: string;
}

const BASE = LOCALE === "en" ? "/en" : "";
export const fillTpl = (pattern: string, vars: Record<string, string>) => pattern.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");
export const rowName = (m: CompareRow) => (LOCALE === "en" ? m[2] : m[1]);

const cache = new Map<string, Promise<CompareFile>>();
function load(code: string): Promise<CompareFile> {
  const hit = cache.get(code);
  if (hit) return hit;
  const p = fetch(`${BASE}/compare/${code}.json`).then((r) => (r.ok ? (r.json() as Promise<CompareFile>) : Promise.reject(new Error(String(r.status)))));
  cache.set(code, p);
  p.catch(() => cache.delete(code));
  return p;
}

/** 比べる相手の選択欄（.ui-pick）と、選んだ相手の行・その県のファイル・この団体の県のファイル（時点の違いの注記用） */
export function useCompare({ selfCode, selfLabel, prefs, msgs, mode = "muni" }: { selfCode?: string; selfLabel: string; prefs?: ComparePref[]; msgs: ComparePickMsgs; mode?: "muni" | "pref" }): {
  picker: ReactNode;
  target: CompareRow | null;
  file: CompareFile | null;
  selfFile: CompareFile | null;
} {
  const own = mode === "pref" ? "" : (selfCode ?? "").slice(0, 2);
  const [prefCode, setPrefCode] = useState(own);
  const [muniCode, setMuniCode] = useState("");
  const [files, setFiles] = useState<Record<string, CompareFile>>({});
  const [failed, setFailed] = useState("");
  const want = mode === "pref" ? "pref" : prefCode;
  const active = Boolean(selfCode && prefs && prefs.length > 0);

  useEffect(() => {
    if (!active || !want || files[want]) return;
    let alive = true;
    load(want)
      .then((j) => { if (alive) { setFiles((f) => ({ ...f, [want]: j })); setFailed(""); } })
      .catch(() => { if (alive) setFailed(want); });
    return () => { alive = false; };
  }, [active, want, files]);

  const file = files[want] ?? null;
  const selfFile = mode === "pref" ? file : (files[own] ?? null);

  const groups = useMemo(() => {
    if (!file || mode === "pref") return [];
    const munis = file.munis.filter((m) => m[0] !== selfCode);
    if (!file.areas) return [{ label: "", items: munis }];
    return file.areas.map((a) => ({ label: LOCALE === "en" ? a.en : a.ja, items: munis.filter((m) => a.codes.includes(m[0])) })).filter((g) => g.items.length > 0);
  }, [file, selfCode, mode]);
  const target = (mode === "pref" ? (prefCode ? file?.munis.find((m) => m[0] === prefCode) : undefined) : file?.munis.find((m) => m[0] === muniCode)) ?? null;

  const prefGroups = useMemo(() => {
    const out: { heading: string; items: ComparePref[] }[] = [];
    for (const p of prefs ?? []) {
      if (mode === "pref" && p.code === selfCode) continue; // 県と県：自分の県は選べない
      const g = out.find((x) => x.heading === p.heading);
      if (g) g.items.push(p);
      else out.push({ heading: p.heading, items: [p] });
    }
    return out;
  }, [prefs, mode, selfCode]);

  const picker = active ? (
    <div className="ui-pick">
      <span>{fillTpl(msgs.compareWith, { self: selfLabel })}</span>
      <select aria-label={msgs.choosePref} className="ui-select" value={prefCode} onChange={(e) => { setMuniCode(""); setPrefCode(e.target.value); if (mode === "pref" && e.target.value) count("compare"); }}>
        {mode === "pref" && <option value="">{msgs.choosePref}</option>}
        {prefGroups.map((g) => (
          <optgroup key={g.heading} label={g.heading}>
            {g.items.map((p) => <option key={p.code} value={p.code}>{p.name}</option>)}
          </optgroup>
        ))}
      </select>
      {mode === "muni" && (
        <select aria-label={msgs.chooseMuni} className="ui-select" value={muniCode} onChange={(e) => { setMuniCode(e.target.value); if (e.target.value) count("compare"); }}>
          <option value="">{file || failed === want ? msgs.chooseMuni : msgs.loading}</option>
          {groups.map((g) => {
            const items = g.items.map((m) => <option key={m[0]} value={m[0]}>{rowName(m)}</option>);
            return g.label ? <optgroup key={g.label} label={g.label}>{items}</optgroup> : items;
          })}
        </select>
      )}
      {failed === want && want !== "" && <span role="status">{msgs.failed}</span>}
    </div>
  ) : null;

  return { picker, target, file, selfFile };
}
