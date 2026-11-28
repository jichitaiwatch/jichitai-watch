"use client";
// 1年分の議案と議決結果（2026-11-28 運営者指示）。
// 議案ごと：関心の順＝①どんな議案か → ②可否 → ③誰が賛成・反対したか、に合わせ、行には番号・件名・議決結果・賛否の人数だけを出し、
//   行を開くと議員ごとの賛否（名簿の順。資料に会派の記載がある会期は会派ごと）を出す。最初から全部は出さない。
// 議員ごと：1人を選ぶと、その年の議案ごとのその議員の賛否を並べる（選挙のときに使える形）。回数・率などの集計は出さない（D-4/D-6）。
// どちらも同じデータ（会期ごとの名簿と、議案ごとの1人1字の印）から画面側で作る。ページの重さもファイルも増やさない。
// 賛否の区分の色は運営者裁定（2026-11-28：色を付けてよい）。区分の順・書式は全議案で同じ。
import { useState, type ReactNode } from "react";

export type GiketsuRowData = {
  no: string;
  /** 件名（日本語版）。英語版は titleEn に英訳、title に原文 */
  title: string;
  titleEn: string | null;
  result: string;
  /** 行に出す賛否の人数（「賛成 36、反対 1、議長 1」など）または「議員別の記載なし」 */
  summary: string;
  note: string | null;
  /** 名簿の順に1人1字（区分の番号・"-"＝記載なし）。空＝議員別の記載なし */
  marks: string;
  /** 反対・欠席などがあった議案（絞り込み用） */
  split: boolean;
};
export type NameParts = { romaji: string | null; kanji: string; /** 会派ごとのデータ：会派名の表示（英語版で政党名などは英語、それ以外は日本語のまま）。ja＝日本語のまま出す名前 */ label?: GroupLabel };
/** 会派の表示名。ja＝日本語のまま出す名前（英語版でも訳さない） */
export type GroupLabel = { text: string; ja: boolean };
export type GiketsuSessionData = {
  label: string; anchor: string; source: string; sourceUrl: string | null;
  roster: NameParts[]; groups: (GroupLabel | null)[] | null; rows: GiketsuRowData[];
  /** 会派ごとのデータ：名簿の行（会派等）の人数と、会派・所属議員の表（資料の「会派等所属議員」） */
  sizes: (number | null)[] | null;
  groupMembers: { group: GroupLabel; count: number | null; names: string[] }[] | null;
};
export type GiketsuLabels = {
  kinds: string[];
  titleOrig: string;
  unreadableTitle: string;
  noRecord: string;
  /** 意味の説明が無い記号の文型「記号「{s}」」の前後 */
  otherSymbol: [string, string];
  sourcePrefix: string;
  cols: [string, string, string, string];
  filterBills: string;
  tabBills: string;
  tabMembers: string;
  memberSelect: string;
  memberFilter: string;
  memberVoteCol: string;
  memberGroup: [string, string];
  memberNote: string;
  memberEmpty: string;
  /** 会派等の人数の文型「（{n}人）」の前後と、会派・所属議員の表の見出し */
  groupSize: [string, string];
  groupMembersTitle: string;
  /** 英語版の氏名の文型「{romaji} ({kanji})」を {kanji} の位置で分けたもの。日本語版は null */
  nameTpl: [string, string] | null;
};

// 区分（lib/giketsu.ts の VOTE_ORDER の順）ごとの色：賛成・反対・それ以外（欠席など）・議長・読み取れず
const TONE = ["gk-t-yes", "gk-t-no", "gk-t-other", "gk-t-other", "gk-t-other", "gk-t-other", "gk-t-other", "gk-t-chair", "gk-t-unread", "gk-t-unread"];
const YES = 0, CHAIR = 7;
// 表の列の幅（見出しと全行で同じ。列をそろえる）
const COLS = "sm:grid-cols-[7rem_minmax(0,1fr)_6.5rem_15rem]";

const CJK = /([々぀-ヿ㐀-鿿豈-﫿＀-￯]+)/;
function enText(s: string): ReactNode {
  return s.split(CJK).map((part, i) => (i % 2 === 1 ? <span key={i} lang="ja">{part}</span> : part));
}
function Name({ n, tpl }: { n: NameParts; tpl: GiketsuLabels["nameTpl"] }) {
  if (n.label) return n.label.ja ? <span lang="ja">{n.label.text}</span> : <>{n.label.text}</>;
  if (!tpl || !n.romaji) return <span lang="ja">{n.kanji}</span>;
  return (<>{n.romaji}{tpl[0]}<span lang="ja">{n.kanji}</span>{tpl[1]}</>);
}
const nameText = (n: NameParts, tpl: GiketsuLabels["nameTpl"]) => (tpl && n.romaji ? `${n.romaji}${tpl[0]}${n.kanji}${tpl[1]}` : n.kanji);
// 印：数字＝区分の番号、"-"＝記載なし、それ以外＝意味の説明が無い記号そのもの（-2 として扱う）
const kindOf = (c: string | undefined) => (c === undefined || c === "-" ? -1 : /^[0-9]$/.test(c) ? Number(c) : -2);
function Mark({ c, labels }: { c: string | undefined; labels: GiketsuLabels }) {
  const k = kindOf(c);
  if (k === -2) return <span className="font-bold gk-t-unread">{labels.otherSymbol[0]}<span lang="ja">{c}</span>{labels.otherSymbol[1]}</span>;
  return <span className={`font-bold ${k >= 0 ? TONE[k] : "text-[var(--muted)]"}`}>{k >= 0 ? labels.kinds[k] : labels.noRecord}</span>;
}
function Group({ g }: { g: GroupLabel }) {
  return g.ja ? <span lang="ja">{g.text}</span> : <>{g.text}</>;
}
function Title({ r, labels }: { r: GiketsuRowData; labels: GiketsuLabels }) {
  if (r.titleEn === null) return <span lang="ja">{r.title}</span>;
  return (
    <>
      <span>{r.titleEn === "!UNREADABLE" ? labels.unreadableTitle : enText(r.titleEn)}</span>
      <span className="block fs-sub text-[var(--muted)]">{labels.titleOrig}<span lang="ja">{r.title}</span></span>
    </>
  );
}

function Chips({ s, r, labels }: { s: GiketsuSessionData; r: GiketsuRowData; labels: GiketsuLabels }) {
  const chip = (i: number) => (
    <li key={i} className="inline-flex items-center gap-1 rounded-md border border-[var(--line)] bg-white px-2 py-0.5 fs-sub">
      <Mark c={r.marks[i]} labels={labels} />
      <Name n={s.roster[i]} tpl={labels.nameTpl} />
      {s.sizes && s.sizes[i] !== null && <span className="text-[var(--muted)]">{labels.groupSize[0]}{s.sizes[i]}{labels.groupSize[1]}</span>}
    </li>
  );
  if (!s.groups) return <ul className="flex flex-wrap gap-1.5">{s.roster.map((_, i) => chip(i))}</ul>;
  // 会派ごと（資料に記載のある会期だけ）。会派の並びは名簿に初めて出てくる順（資料の並び）
  const order: string[] = [];
  const by = new Map<string, { g: GroupLabel; idx: number[] }>();
  s.groups.forEach((g, i) => {
    const key = g?.text ?? "";
    if (!by.has(key)) { by.set(key, { g: g ?? { text: "", ja: false }, idx: [] }); order.push(key); }
    by.get(key)!.idx.push(i);
  });
  return (
    <div className="flex flex-col gap-2.5">
      {order.map((key) => (
        <div key={key}>
          {key && <p className="mb-1 fs-note font-medium text-[var(--muted)]"><Group g={by.get(key)!.g} /></p>}
          <ul className="flex flex-wrap gap-1.5">{by.get(key)!.idx.map(chip)}</ul>
        </div>
      ))}
    </div>
  );
}

function Head({ r, labels }: { r: GiketsuRowData; labels: GiketsuLabels }) {
  return (
    <div className={`grid grid-cols-[minmax(4.5rem,auto)_minmax(0,1fr)] gap-x-3 gap-y-1 ${COLS}`}>
      <span className="fs-sub text-[var(--muted)]"><span lang="ja">{r.no}</span></span>
      <span className="fs-label [overflow-wrap:anywhere]"><Title r={r} labels={labels} /></span>
      <span className="fs-sub col-start-2 sm:col-start-auto"><span lang="ja">{r.result}</span></span>
      <span className="fs-sub col-start-2 text-[var(--muted)] sm:col-start-auto">{r.summary}</span>
    </div>
  );
}

function Row({ s, r, labels }: { s: GiketsuSessionData; r: GiketsuRowData; labels: GiketsuLabels }) {
  const [open, setOpen] = useState(false);
  const cls = `border-t border-[var(--line)] ${r.split ? "" : "gk-plain"}`;
  if (!(r.marks.length > 0 || r.note)) {
    return (
      <li className={`${cls} px-2 py-2.5`}>
        <div className="flex items-start gap-2"><span aria-hidden className="inline-block w-3 shrink-0" /><div className="min-w-0 flex-1"><Head r={r} labels={labels} /></div></div>
      </li>
    );
  }
  return (
    <li className={cls}>
      <details onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}>
        <summary className="cursor-pointer list-none px-2 py-2.5 hover:bg-[var(--identity-soft)] [&::-webkit-details-marker]:hidden">
          <div className="flex items-start gap-2">
            <span aria-hidden className={`mt-0.5 inline-block w-3 shrink-0 text-[var(--muted)] transition-transform ${open ? "rotate-90" : ""}`}>›</span>
            <div className="min-w-0 flex-1"><Head r={r} labels={labels} /></div>
          </div>
        </summary>
        {open && (
          <div className="bg-[var(--page)] px-3 pb-3 pt-2 sm:pl-8">
            {r.marks.length > 0 && <Chips s={s} r={r} labels={labels} />}
            {r.note && <p className="mt-2 fs-sub text-[var(--muted)]" lang="ja">（{r.note}）</p>}
          </div>
        )}
      </details>
    </li>
  );
}

function GroupMembers({ s, labels }: { s: GiketsuSessionData; labels: GiketsuLabels }) {
  if (!s.groupMembers) return null;
  return (
    <details className="mt-2 fs-sub">
      <summary className="cursor-pointer text-[var(--identity)] underline decoration-dotted underline-offset-2">{labels.groupMembersTitle}</summary>
      <dl className="mt-2 flex flex-col gap-2 rounded-lg bg-[var(--page)] p-3">
        {s.groupMembers.map((g) => (
          <div key={g.group.text}>
            <dt className="font-medium"><Group g={g.group} />{g.count !== null && <span className="text-[var(--muted)]">{labels.groupSize[0]}{g.count}{labels.groupSize[1]}</span>}</dt>
            <dd className="fs-note text-[var(--muted)]" lang="ja">{g.names.join("、")}</dd>
          </div>
        ))}
      </dl>
    </details>
  );
}

function SessionHead({ s, labels }: { s: GiketsuSessionData; labels: GiketsuLabels }) {
  return (
    <>
      <h2 className="fs-key font-bold text-[var(--identity)]"><span lang="ja">{s.label}</span></h2>
      <p className="mt-1 fs-note text-[var(--muted)]">
        {labels.sourcePrefix}
        {s.sourceUrl ? (
          <a href={s.sourceUrl} target="_blank" rel="noreferrer" className="underline decoration-dotted underline-offset-2"><span lang="ja">{s.source}</span></a>
        ) : (<span lang="ja">{s.source}</span>)}
      </p>
      <GroupMembers s={s} labels={labels} />
    </>
  );
}

function ByBill({ sessions, labels }: { sessions: GiketsuSessionData[]; labels: GiketsuLabels }) {
  return (
    <div className="has-[#gk-f:checked]:[&_.gk-plain]:hidden">
      <label className="mt-4 flex w-fit items-center gap-2 fs-sub">
        <input id="gk-f" type="checkbox" className="h-4 w-4" />
        {labels.filterBills}
      </label>
      {sessions.map((s) => (
        <section key={s.anchor} id={s.anchor} className="mt-6 rounded-xl border border-[var(--line)] bg-white p-3 sm:p-5">
          <SessionHead s={s} labels={labels} />
          <div className={`mt-3 hidden gap-x-3 pl-7 pr-2 fs-note text-[var(--muted)] sm:grid ${COLS}`} aria-hidden>
            {labels.cols.map((c) => <span key={c}>{c}</span>)}
          </div>
          <ul className="mt-1 border-b border-[var(--line)] sm:mt-1.5">
            {s.rows.map((r, i) => (<Row key={`${i}-${r.no}`} s={s} r={r} labels={labels} />))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function ByMember({ sessions, labels }: { sessions: GiketsuSessionData[]; labels: GiketsuLabels }) {
  // その年の議員（名簿に出てくる順。最も新しい会期の名簿を先に）。同じ議会・同じ年の名簿で氏名が同じ人を同じ議員とする
  const members: NameParts[] = [];
  const seen = new Set<string>();
  for (const s of [...sessions].reverse()) {
    if (!s.rows.some((r) => r.marks)) continue;
    for (const n of s.roster) if (!seen.has(n.kanji)) { seen.add(n.kanji); members.push(n); }
  }
  const [who, setWho] = useState(members[0]?.kanji ?? "");
  const [only, setOnly] = useState(false);
  return (
    <div>
      <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-6">
        <label className="flex items-center gap-2 fs-sub">
          {labels.memberSelect}
          <select value={who} onChange={(e) => setWho(e.target.value)} className="max-w-full rounded-md border border-[var(--line)] bg-white px-2 py-1 fs-sub">
            {members.map((n) => <option key={n.kanji} value={n.kanji}>{nameText(n, labels.nameTpl)}</option>)}
          </select>
        </label>
        <label className="flex w-fit items-center gap-2 fs-sub">
          <input type="checkbox" className="h-4 w-4" checked={only} onChange={(e) => setOnly(e.target.checked)} />
          {labels.memberFilter}
        </label>
      </div>
      <p className="mt-2 fs-note text-[var(--muted)]">{labels.memberNote}</p>
      {sessions.map((s) => {
        const i = s.roster.findIndex((n) => n.kanji === who);
        if (i < 0 || !s.rows.some((r) => r.marks)) return null;
        const rows = s.rows.filter((r) => r.marks).filter((r) => !only || ![YES, CHAIR].includes(kindOf(r.marks[i])));
        const g = s.groups?.[i];
        return (
          <section key={s.anchor} className="mt-6 rounded-xl border border-[var(--line)] bg-white p-3 sm:p-5">
            <SessionHead s={s} labels={labels} />
            {g && <p className="mt-1 fs-sub">{labels.memberGroup[0]}<Group g={g} />{labels.memberGroup[1]}</p>}
            <div className={`mt-3 hidden grid-cols-[7rem_minmax(0,1fr)_6.5rem_9rem] gap-x-3 px-2 fs-note text-[var(--muted)] ${rows.length ? "sm:grid" : ""}`} aria-hidden>
              <span>{labels.cols[0]}</span><span>{labels.cols[1]}</span><span>{labels.cols[2]}</span><span>{labels.memberVoteCol}</span>
            </div>
            {rows.length === 0 && <p className="mt-3 fs-sub text-[var(--muted)]">{labels.memberEmpty}</p>}
            <ul className={`mt-1 ${rows.length ? "border-b border-[var(--line)]" : ""}`}>
              {rows.map((r, k) => (
                <li key={`${k}-${r.no}`} className="grid grid-cols-[minmax(4.5rem,auto)_minmax(0,1fr)] gap-x-3 gap-y-1 border-t border-[var(--line)] px-2 py-2.5 sm:grid-cols-[7rem_minmax(0,1fr)_6.5rem_9rem]">
                  <span className="fs-sub text-[var(--muted)]"><span lang="ja">{r.no}</span></span>
                  <span className="fs-label [overflow-wrap:anywhere]"><Title r={r} labels={labels} /></span>
                  <span className="fs-sub col-start-2 sm:col-start-auto"><span lang="ja">{r.result}</span></span>
                  <span className="fs-sub col-start-2 sm:col-start-auto"><Mark c={r.marks[i]} labels={labels} /></span>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

export function GiketsuYear({ sessions, labels, groupLevel = false }: { sessions: GiketsuSessionData[]; labels: GiketsuLabels; groupLevel?: boolean }) {
  const [tab, setTab] = useState<"bills" | "members">("bills");
  // 会派ごとのデータ（県議会）は、議員ごとの切り替えを出さない（議員ごとの記録が無い）
  const hasMembers = !groupLevel && sessions.some((s) => s.rows.some((r) => r.marks));
  const tabCls = (on: boolean) =>
    `rounded-full border px-4 py-1.5 fs-sub font-semibold ${on ? "border-[var(--identity)] bg-[var(--identity)] text-white" : "border-[var(--line)] bg-white text-[var(--identity)] hover:bg-[var(--identity-soft)]"}`;
  return (
    <div>
      {hasMembers && (
        <div role="tablist" className="mt-5 flex gap-2">
          <button type="button" role="tab" aria-selected={tab === "bills"} className={tabCls(tab === "bills")} onClick={() => setTab("bills")}>{labels.tabBills}</button>
          <button type="button" role="tab" aria-selected={tab === "members"} className={tabCls(tab === "members")} onClick={() => setTab("members")}>{labels.tabMembers}</button>
        </div>
      )}
      {tab === "bills" ? <ByBill sessions={sessions} labels={labels} /> : <ByMember sessions={sessions} labels={labels} />}
    </div>
  );
}
