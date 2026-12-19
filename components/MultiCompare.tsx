"use client";

import { useEffect, useMemo, useState, type CSSProperties, type ReactNode } from "react";
import { Bars, type BarRow } from "@/components/ui/Parts";
import { fillTpl, type ComparePref } from "@/components/ComparePicker";
import { LOCALE } from "@/lib/locale";
import { MULTI_MAX } from "@/lib/multi-max";
import type { MultiBarCell, MultiFile, MultiItemMeta, MultiSection, MultiTableCells } from "@/lib/multi-compare";
import { count } from "@/lib/count";

// components/MultiCompare.tsx — 「まちを並べて見る」（app/compare。2026-12-19 L-20 の4・運営者了承、同日の運営者の修正意見で作り直し）。
// ・選んだまちを「#県のスラッグ/まちのスラッグ,…」としてアドレスに入れる（そのまま投稿のリンクにできる。#の後ろはサーバーへ送られない）。
//   団体コードは URL に入れない（frontend-architecture.md §5.0）。ページ内の移動もアドレスの # を使わない（選んだまちが消えるため。ボタンで移る）。
// ・最初はどのまちも選ばない（12-14 運営者裁定④：比べる相手の初期値を置かない）。上限は MULTI_MAX。
// ・値は県ごとのファイル（/compare/data/{県コード}.json。lib/multi-compare.ts）だけを読む。値と書き方は各ページのカードと同じ。
// ・並びは各ページの4つの区分とカードの順。棒の色は項目ごとの色（各カードの色）で、まちを色分けしない。
// ・中立性（D-4/D-6）：並べ方は「選んだ順」が最初で、1つの項目の値の大きい順・小さい順にもできる（単一指標の実測値の順）。
//   順位の数字・強調・評価の言葉は出さない。値の無いまちは「データ未整備」で、どの並べ方でも最後（D-25：推定で埋めない）。
// ・同じ名前の市町村が別の県にあるときの区別は未対応（2026-12-19 時点の岐阜・愛知・三重には同じ名前が無い）。県を足すときに確かめる。


export interface MultiPref extends ComparePref {
  /** 地域ページのスラッグ（gifu-pref など） */
  slug: string;
}
export interface MultiMsgs {
  choosePref: string;
  add: string;
  loading: string;
  failed: string;
  addArea: string; // 「{area}をまとめて加える」
  remove: string;
  reset: string;
  order: string;
  orderChosen: string;
  orderDesc: string;
  orderAsc: string;
  copy: string;
  copied: string;
  copyNote: string;
  limit: string; // 「並べられるのは{n}までです。」
  notFound: string; // 「…見つからないものがありました：{names}」
  empty: string;
  noValue: string;
  labelSep: string;
  listSep: string;
  /** 名前を並べるときの区切り（日本語「・」・英語「, 」） */
  join: string;
  gov: string;
  sections: string; // ページ内の移動の読み上げ名
  source: string;
  neutral: string;
}

type Order = "chosen" | "desc" | "asc";
const BASE = LOCALE === "en" ? "/en" : "";

const cache = new Map<string, Promise<MultiFile>>();
/** 県のファイル（/compare/data/{県コード}.json）を読む。同じページの中では1回だけ取りに行く */
function loadMultiFile(code: string): Promise<MultiFile> {
  const hit = cache.get(code);
  if (hit) return hit;
  const p = fetch(`${BASE}/compare/data/${code}.json`).then((r) => (r.ok ? (r.json() as Promise<MultiFile>) : Promise.reject(new Error(String(r.status)))));
  cache.set(code, p);
  p.catch(() => cache.delete(code));
  return p;
}

/** アドレスの # の後ろ → [県のスラッグ/まちのスラッグ] の並び */
function readHash(): string[] {
  let raw = window.location.hash.replace(/^#/, "");
  try {
    raw = decodeURIComponent(raw);
  } catch {
    // 壊れた % の並びはそのまま扱う
  }
  return raw.split(",").map((s) => s.trim()).filter(Boolean);
}

export function MultiCompare({ prefs, sections, items, msgs }: { prefs: MultiPref[]; sections: MultiSection[]; items: MultiItemMeta[]; msgs: MultiMsgs }) {
  const [files, setFiles] = useState<Record<string, MultiFile>>({});
  const [picked, setPicked] = useState<string[]>([]);
  const [ready, setReady] = useState(false);
  const [notFound, setNotFound] = useState<string[]>([]);
  const [limitHit, setLimitHit] = useState(false);
  const [prefCode, setPrefCode] = useState("");
  const [failed, setFailed] = useState("");
  const [copied, setCopied] = useState(false);
  const [orders, setOrders] = useState<Record<string, Order>>({});

  // アドレスの # から選んだまちを戻す（開いたとき・アドレスを書き換えたとき）
  useEffect(() => {
    let alive = true;
    const apply = async () => {
      const codes: string[] = [];
      const missing: string[] = [];
      const loaded: Record<string, MultiFile> = {};
      for (const entry of readHash()) {
        const [ps, gs] = entry.split("/");
        const pref = prefs.find((p) => p.slug === ps);
        if (!pref || !gs) {
          missing.push(entry);
          continue;
        }
        try {
          loaded[pref.code] ??= await loadMultiFile(pref.code);
        } catch {
          missing.push(entry);
          continue;
        }
        const row = loaded[pref.code].munis.find((m) => m[2] === gs);
        if (!row) missing.push(entry);
        else if (!codes.includes(row[0])) codes.push(row[0]);
      }
      if (!alive) return;
      setFiles((f) => ({ ...f, ...loaded }));
      setPicked(codes.slice(0, MULTI_MAX));
      setLimitHit(codes.length > MULTI_MAX);
      setNotFound(missing);
      if (codes.length > 0) setPrefCode((p) => p || codes[0].slice(0, 2));
      setReady(true);
    };
    void apply();
    const onHash = () => void apply();
    window.addEventListener("hashchange", onHash);
    return () => {
      alive = false;
      window.removeEventListener("hashchange", onHash);
    };
  }, [prefs]);

  // 選んだ県のファイルを読む
  useEffect(() => {
    if (!prefCode || files[prefCode]) return;
    let alive = true;
    loadMultiFile(prefCode)
      .then((j) => {
        if (alive) {
          setFiles((f) => ({ ...f, [prefCode]: j }));
          setFailed("");
        }
      })
      .catch(() => {
        if (alive) setFailed(prefCode);
      });
    return () => {
      alive = false;
    };
  }, [prefCode, files]);

  const prefOf = (code: string) => prefs.find((p) => p.code === code.slice(0, 2));
  /** 選んだまち：[コード, 名前, そのまちの県のファイル, ファイルの中の位置] */
  const rows = picked.flatMap((code) => {
    const f = files[code.slice(0, 2)];
    const i = f ? f.munis.findIndex((m) => m[0] === code) : -1;
    return f && i >= 0 ? [{ code, name: f.munis[i][1], file: f, i }] : [];
  });

  // 選んだまちをアドレスの # に書く（履歴は増やさない）
  useEffect(() => {
    if (!ready) return;
    const parts = picked.flatMap((code) => {
      const p = prefOf(code);
      const slug = files[code.slice(0, 2)]?.munis.find((m) => m[0] === code)?.[2];
      return p && slug ? [`${p.slug}/${slug}`] : [];
    });
    const base = `${window.location.pathname}${window.location.search}`;
    window.history.replaceState(window.history.state, "", parts.length ? `${base}#${parts.join(",")}` : base);
    // prefOf は prefs だけに依る
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, picked, files, prefs]);

  const add = (codes: string[]) => {
    const next = [...picked];
    let over = false;
    for (const c of codes) {
      if (next.includes(c)) continue;
      if (next.length >= MULTI_MAX) {
        over = true;
        break;
      }
      next.push(c);
    }
    setPicked(next);
    setLimitHit(over);
    setNotFound([]);
    setCopied(false);
  };
  const remove = (code: string) => {
    setPicked(picked.filter((c) => c !== code));
    setLimitHit(false);
    setNotFound([]);
    setCopied(false);
  };
  const reset = () => {
    setPicked([]);
    setLimitHit(false);
    setNotFound([]);
    setCopied(false);
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      count("share");
    } catch {
      setCopied(false);
    }
  };

  const file = prefCode ? files[prefCode] : undefined;
  const groups = useMemo(() => {
    if (!file) return [];
    const munis = file.munis.filter((m) => !picked.includes(m[0]));
    if (!file.areas) return [{ label: "", items: munis }];
    return file.areas.map((a) => ({ label: a.name, items: munis.filter((m) => a.codes.includes(m[0])) })).filter((g) => g.items.length > 0);
  }, [file, picked]);
  const areaButtons = (file?.areas ?? []).filter((a) => a.codes.length >= 2);

  /** その項目の時点（選んだまちの県で違えば、県ごとに書き分ける） */
  const periodText = (id: string) => {
    const byPeriod = new Map<string, string[]>();
    for (const r of rows) {
      const raw = r.file.items[id]?.period;
      if (!raw) continue;
      const prefName = prefOf(r.code)?.name ?? "";
      const list = byPeriod.get(raw) ?? [];
      if (!list.includes(prefName)) list.push(prefName);
      byPeriod.set(raw, list);
    }
    const entries = [...byPeriod.entries()];
    if (entries.length <= 1) return entries[0]?.[0] ?? "";
    return entries.map(([label, names]) => `${names.join(msgs.join)}${msgs.labelSep}${label}`).join(msgs.listSep);
  };

  const orderSelect = (id: string) => (
    <label className="ui-mc-order">
      <span>{msgs.order}</span>
      <select className="ui-select" value={orders[id] ?? "chosen"} onChange={(e) => setOrders((o) => ({ ...o, [id]: e.target.value as Order }))}>
        <option value="chosen">{msgs.orderChosen}</option>
        <option value="desc">{msgs.orderDesc}</option>
        <option value="asc">{msgs.orderAsc}</option>
      </select>
    </label>
  );

  const head = (it: MultiItemMeta, H: "h3" | "h4", tools?: ReactNode) => (
    <div className="ui-cap">
      <H>
        {it.label}
        {it.sub && <small>{it.sub}</small>}
      </H>
      {tools}
    </div>
  );

  const barBlock = (it: MultiItemMeta, H: "h3" | "h4") => {
    const order = orders[it.id] ?? "chosen";
    const valued = rows.map((r) => ({ r, c: (r.file.items[it.id]?.vals[r.i] ?? null) as MultiBarCell | null }));
    // 選んだ順はそのまま。大きい順・小さい順では、数の無いまち（データ未整備・赤字なし等）を最後に（その中は選んだ順）
    const has = order === "chosen" ? valued : valued.filter((x) => x.c !== null && x.c[0] !== null);
    const none = order === "chosen" ? [] : valued.filter((x) => x.c === null || x.c[0] === null);
    if (order !== "chosen") has.sort((a, b) => (order === "desc" ? (b.c![0] as number) - (a.c![0] as number) : (a.c![0] as number) - (b.c![0] as number)));
    const bars: BarRow[] = [...has, ...none].map(({ r, c }) => ({
      key: r.code,
      label: r.name,
      value: c?.[0] ?? 0,
      text: c ? c[1] : msgs.noValue,
    }));
    // 添える文字（基準・一人あたり等）：全部のまちで同じなら1回だけ、違えばまちごとに
    const subs = [...has, ...none].filter((x) => x.c?.[2]);
    const sameSub = subs.length === rows.length && subs.every((x) => x.c![2] === subs[0].c![2]) ? subs[0].c![2] : null;
    return (
      <section key={it.id} className="ui-card ui-mc-block" style={it.ink ? ({ "--mark": it.ink } as CSSProperties) : undefined}>
        {head(it, H, orderSelect(it.id))}
        <span className="ui-small">{periodText(it.id)}</span>
        <Bars rows={bars} ink={it.ink} />
        {sameSub ? (
          <p className="ui-mc-subs">{sameSub}</p>
        ) : subs.length > 0 && (
          <ul className="ui-mc-subs">
            {subs.map(({ r, c }) => (
              <li key={r.code}>
                {r.name}
                {msgs.labelSep}
                {c![2]}
              </li>
            ))}
          </ul>
        )}
      </section>
    );
  };

  const tableBlock = (it: MultiItemMeta, H: "h3" | "h4") => (
    <section key={it.id} className="ui-card ui-mc-block ui-mc-wide">
      {head(it, H)}
      <span className="ui-small">{periodText(it.id)}</span>
      {(it.tables ?? []).map((tb, ti) => (
        <div key={ti} className={`ui-mc-scroll${ti > 0 ? " ui-mc-second" : ""}`}>
          <table className="ui-table ui-table-cmp">
            {tb.caption && <caption className="ui-mc-caption">{tb.caption}</caption>}
            <thead>
              <tr>
                <th scope="col">{msgs.gov}</th>
                {tb.cols.map((c) => (
                  <th key={c} scope="col">
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const v = (r.file.items[it.id]?.vals[r.i] ?? null) as MultiTableCells[] | null;
                const cells = v?.[ti];
                return (
                  <tr key={r.code}>
                    <th scope="row">{r.name}</th>
                    {cells ? cells.map((s, k) => <td key={k}>{s || msgs.noValue}</td>) : <td colSpan={tb.cols.length}>{msgs.noValue}</td>}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ))}
    </section>
  );

  /** 区分の中身：まとめ見出し（group）のある項目は、その見出しの下に並べる */
  const sectionBody = (sec: MultiSection) => {
    const list = items.filter((i) => i.section === sec.id);
    const out: ReactNode[] = [];
    let bars: ReactNode[] = [];
    const flush = () => {
      if (bars.length) out.push(<div key={`g${out.length}`} className="ui-mc-grid">{bars}</div>);
      bars = [];
    };
    for (let k = 0; k < list.length; k++) {
      const it = list[k];
      if (it.group) {
        if (k > 0 && list[k - 1].group === it.group) continue;
        flush();
        const members = list.filter((x) => x.group === it.group);
        out.push(
          <div key={it.group} className="ui-mc-groupbox">
            <h3 className="ui-mc-group">{it.group}</h3>
            <div className="ui-mc-grid">{members.map((m) => (m.kind === "bar" ? barBlock(m, "h4") : tableBlock(m, "h4")))}</div>
          </div>,
        );
        continue;
      }
      // 列の多い表（学校・園・医療）は横幅いっぱい。列の少ない表（子ども医療費助成・保育所等）は棒と同じく2列に並べる
      const wideTable = it.kind === "table" && (it.tables ?? []).some((tb) => tb.cols.length > 2);
      if (wideTable) {
        flush();
        out.push(tableBlock(it, "h3"));
      } else bars.push(it.kind === "table" ? tableBlock(it, "h3") : barBlock(it, "h3"));
    }
    flush();
    return out;
  };

  /** 出典：選んだまちの出典だけを、項目ごとに名前とリンクで集める。出典が同じ項目が続けば1行にまとめる（同じまとめ見出しの全部ならその見出しで） */
  const sources = useMemo(() => {
    const out: { key: string; labels: string[]; group?: string; groups: Set<string | undefined>; links: { label: string; url?: string }[] }[] = [];
    for (const it of items) {
      const seen = new Map<string, { label: string; url?: string }>();
      for (const r of rows) {
        const e = r.file.items[it.id];
        for (const k of e?.srcOf?.[r.i] ?? []) {
          const s = e.src[k];
          if (s?.label) seen.set(`${s.label}|${s.url ?? ""}`, s);
        }
      }
      if (!seen.size) continue;
      const key = [...seen.keys()].sort().join("\n");
      const last = out[out.length - 1];
      if (last && last.key === key) {
        last.labels.push(it.label);
        last.groups.add(it.group);
      } else out.push({ key, labels: [it.label], groups: new Set([it.group]), links: [...seen.values()] });
    }
    return out.map((e) => {
      const g = e.groups.size === 1 ? [...e.groups][0] : undefined;
      const whole = g !== undefined && items.filter((i) => i.group === g).length === e.labels.length;
      const label = whole ? g! : g ? `${g}${msgs.labelSep}${e.labels.join(msgs.join)}` : e.labels.join(msgs.join);
      return { id: e.key + label, label, links: e.links };
    });
    // rows は picked と files から作る
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [items, picked, files]);

  const goSection = (id: string) => document.getElementById(`mc-sec-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });

  return (
    <div className="ui-mc">
      <div className="ui-card ui-mc-block ui-mc-chooser">
        <div className="ui-pick">
          <select aria-label={msgs.choosePref} className="ui-select" value={prefCode} onChange={(e) => setPrefCode(e.target.value)}>
            <option value="">{msgs.choosePref}</option>
            {prefs.map((p) => (
              <option key={p.code} value={p.code}>
                {p.name}
              </option>
            ))}
          </select>
          {prefCode && (
            <select aria-label={msgs.add} className="ui-select" value="" onChange={(e) => { if (e.target.value) { add([e.target.value]); count("compare"); } }}>
              <option value="">{file || failed === prefCode ? msgs.add : msgs.loading}</option>
              {groups.map((g) => {
                const opts = g.items.map((m) => (
                  <option key={m[0]} value={m[0]}>
                    {m[1]}
                  </option>
                ));
                return g.label ? (
                  <optgroup key={g.label} label={g.label}>
                    {opts}
                  </optgroup>
                ) : (
                  opts
                );
              })}
            </select>
          )}
          {failed !== "" && failed === prefCode && <span role="status">{msgs.failed}</span>}
        </div>
        {file && areaButtons.length > 0 && (
          <div className="ui-mc-tools">
            {areaButtons.map((a) => {
              const rest = a.codes.filter((c) => !picked.includes(c) && file.munis.some((m) => m[0] === c));
              return (
                <button key={a.name} type="button" className="ui-mc-btn" disabled={rest.length === 0} onClick={() => add(file.munis.map((m) => m[0]).filter((c) => a.codes.includes(c)))}>
                  {fillTpl(msgs.addArea, { area: a.name })}
                </button>
              );
            })}
          </div>
        )}
        {rows.length > 0 && (
          <>
            <ul className="ui-mc-picked">
              {rows.map((r) => (
                <li key={r.code} className="ui-mc-chip">
                  <span>{r.name}</span>
                  <button type="button" aria-label={`${msgs.remove}${msgs.labelSep}${r.name}`} onClick={() => remove(r.code)}>
                    <span aria-hidden="true">×</span>
                  </button>
                </li>
              ))}
            </ul>
            <div className="ui-mc-tools">
              <button type="button" className="ui-mc-btn" onClick={reset}>
                {msgs.reset}
              </button>
              <button type="button" className="ui-mc-btn" onClick={copy}>
                {msgs.copy}
              </button>
              <span role="status" className="ui-note">
                {copied ? msgs.copied : ""}
              </span>
            </div>
            <p className="ui-note ui-mc-copynote">{msgs.copyNote}</p>
          </>
        )}
        {limitHit && <p className="ui-note" role="status">{fillTpl(msgs.limit, { n: `${MULTI_MAX}` })}</p>}
        {notFound.length > 0 && <p className="ui-note" role="status">{fillTpl(msgs.notFound, { names: notFound.join(msgs.listSep) })}</p>}
      </div>

      {rows.length === 0 ? (
        ready && <p className="ui-empty">{msgs.empty}</p>
      ) : (
        <>
          <nav className="ui-mc-jump" aria-label={msgs.sections}>
            {sections.map((s) => (
              <button key={s.id} type="button" onClick={() => goSection(s.id)}>
                {s.label} ↓
              </button>
            ))}
          </nav>
          {sections.map((s) => (
            <section key={s.id} id={`mc-sec-${s.id}`} className="ui-mc-section" aria-labelledby={`mc-h-${s.id}`}>
              <h2 id={`mc-h-${s.id}`} className="ui-mc-sechead">
                {s.label}
              </h2>
              {sectionBody(s)}
            </section>
          ))}
          <section className="ui-mc-sources">
            <p className="ui-note">{msgs.neutral}</p>
            <h2>{msgs.source}</h2>
            <ul>
              {sources.map((s) => (
                <li key={s.id}>
                  <span>{s.label}</span>
                  {msgs.labelSep}
                  {s.links.map((l, i) => (
                    <span key={`${l.label}|${l.url ?? ""}`}>
                      {i > 0 && msgs.listSep}
                      {l.url ? (
                        <a href={l.url} data-count="source" target="_blank" rel="noreferrer" className="ui-src">
                          {l.label}
                        </a>
                      ) : (
                        l.label
                      )}
                    </span>
                  ))}
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}
